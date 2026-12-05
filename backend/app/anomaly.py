"""AI-assisted security monitoring using scikit-learn's Isolation Forest.

Design rule from the project report: monitoring NEVER grants or blocks access. It only raises alerts
for an administrator to review. Authorization and consent are enforced separately by the backend.

Baseline: there is no real access history on a fresh install, so the model is trained on a *synthetic*
description of normal behaviour (a handful of record accesses per hour, one or two patients, rare
denials, mostly daytime). It is a prototype - see the evaluation endpoint for how it scores labelled
synthetic scenarios, and re-train on authorised real data before any real deployment.
"""
from datetime import timedelta

import numpy as np
from sklearn.ensemble import IsolationForest

from .config import TZ_OFFSET_MIN
from .models import AuditLog, SecurityAlert, utcnow

ACCESS_ACTIONS = {"document.download", "document.explain", "records.view", "access.denied"}
FEATURES = ["accesses_1h", "distinct_patients_1h", "denied_1h", "off_hours", "mb_1h"]


def _synthetic_normal(rng, n=4000):
    acc = rng.poisson(2.5, n)
    pats = np.minimum(acc, 1 + rng.poisson(0.5, n))
    denied = rng.poisson(0.12, n)
    off = (rng.random(n) < 0.04).astype(int)
    mb = acc * rng.uniform(0.05, 1.2, n)
    return np.column_stack([acc, pats, denied, off, mb]).astype(float)


def _scenario(rng, kind, n):
    if kind == "bulk_download":
        acc = rng.integers(20, 70, n); pats = rng.integers(8, 30, n); denied = rng.integers(0, 3, n)
        off = rng.integers(0, 2, n); mb = rng.uniform(30, 200, n)
    elif kind == "probing":
        acc = rng.integers(0, 4, n); pats = rng.integers(0, 3, n); denied = rng.integers(7, 25, n)
        off = rng.integers(0, 2, n); mb = rng.uniform(0, 3, n)
    elif kind == "off_hours_sweep":
        acc = rng.integers(14, 40, n); pats = rng.integers(7, 20, n); denied = rng.integers(0, 3, n)
        off = np.ones(n); mb = rng.uniform(15, 90, n)
    else:  # normal
        return _synthetic_normal(rng, n)
    return np.column_stack([acc, pats, denied, off, mb]).astype(float)


_model = None


def model() -> IsolationForest:
    global _model
    if _model is None:
        rng = np.random.default_rng(42)
        _model = IsolationForest(n_estimators=200, contamination=0.01, random_state=42)
        _model.fit(_synthetic_normal(rng))
    return _model


def score(vec) -> tuple[bool, float]:
    m = model()
    x = np.array([vec], dtype=float)
    s = float(m.decision_function(x)[0])  # negative => outlier
    return bool(m.predict(x)[0] == -1), s


def reasons_for(f: dict, fallback: bool = True) -> list[str]:
    r = []
    if f["accesses_1h"] >= 15:
        r.append(f"{int(f['accesses_1h'])} record accesses in one hour (typical is under 8)")
    if f["distinct_patients_1h"] >= 6:
        r.append(f"records of {int(f['distinct_patients_1h'])} different patients accessed within an hour")
    if f["denied_1h"] >= 3:
        r.append(f"{int(f['denied_1h'])} blocked access attempts within an hour")
    if f["off_hours"] and f["accesses_1h"] >= 3:
        r.append("activity outside normal working hours")
    if f["mb_1h"] >= 25:
        r.append(f"{f['mb_1h']:.0f} MB of records downloaded within an hour")
    if not r and fallback:
        return ["access pattern differs from the learned baseline"]
    return r


def features_for(db, actor_id: int, now=None) -> dict:
    now = now or utcnow()
    rows = (db.query(AuditLog)
            .filter(AuditLog.actor_id == actor_id, AuditLog.ts >= now - timedelta(hours=1),
                    AuditLog.action.in_(ACCESS_ACTIONS)).all())
    ok = [r for r in rows if r.outcome == "success"]
    local_hour = (now + timedelta(minutes=TZ_OFFSET_MIN)).hour
    return {
        "accesses_1h": len(ok),
        "distinct_patients_1h": len({r.patient_id for r in ok if r.patient_id}),
        "denied_1h": len([r for r in rows if r.outcome == "denied"]),
        "off_hours": 1 if (local_hour < 6 or local_hour >= 22) else 0,
        "mb_1h": round(sum(r.bytes for r in ok) / 1e6, 3),
    }


def check_actor(db, user):
    """Called after sensitive actions. Creates an alert (never blocks) if the pattern looks unusual."""
    if user is None or user.role == "patient":
        return None  # patients reading their own data are not monitored for bulk access
    f = features_for(db, user.id)
    flagged, s = score([f[k] for k in FEATURES])
    reasons = reasons_for(f, fallback=False)
    # Alert only when the model flags the pattern AND a concrete indicator explains why (keeps one-off
    # typos from raising alerts), or when blocked attempts alone are clearly excessive.
    if not ((flagged and reasons) or f["denied_1h"] >= 5):
        return None
    reasons = reasons or reasons_for(f)
    severity = "high" if s < -0.12 or f["denied_1h"] >= 10 else "medium"
    recent = (db.query(SecurityAlert)
              .filter(SecurityAlert.user_id == user.id, SecurityAlert.source == "isolation_forest",
                      SecurityAlert.ts >= utcnow() - timedelta(minutes=30)).first())
    if recent:
        if recent.status == "open":  # keep the open alert current as the pattern escalates
            recent.reasons, recent.features, recent.score = reasons, f, round(min(s, recent.score), 4)
            if severity == "high":
                recent.severity = "high"
            db.commit()
        return None
    alert = SecurityAlert(
        user_id=user.id, user_label=f"{user.name} ({user.public_id}, {user.role})", severity=severity,
        score=round(s, 4), reasons=reasons, features=f, source="isolation_forest",
    )
    db.add(alert)
    db.commit()
    return alert


def evaluate() -> dict:
    """Score labelled synthetic scenarios (fresh random seed, separate from training data)."""
    rng = np.random.default_rng(7)
    normal = _scenario(rng, "normal", 500)
    out = {"model": "IsolationForest", "training": "synthetic baseline of normal behaviour (4000 rows)", "scenarios": {}}
    m = model()
    fp = int((m.predict(normal) == -1).sum())
    out["scenarios"]["normal"] = {"n": 500, "flagged": fp, "rate": round(fp / 500, 3)}
    tp = 0
    total = 0
    for kind in ("bulk_download", "probing", "off_hours_sweep"):
        x = _scenario(rng, kind, 100)
        flagged = int((m.predict(x) == -1).sum())
        out["scenarios"][kind] = {"n": 100, "flagged": flagged, "rate": round(flagged / 100, 3)}
        tp += flagged
        total += 100
    recall = tp / total
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    out["recall"] = round(recall, 3)
    out["precision"] = round(precision, 3)
    out["note"] = ("Synthetic evaluation only. A flag is a prompt for human review - it does not prove "
                   "malicious activity, and the model must be validated on authorised real data before deployment.")
    return out


def simulate(db) -> list:
    """Admin test tool: run labelled synthetic scenarios through the model and record flagged ones as
    SIMULATION alerts so the alert workflow can be exercised without touching real audit data."""
    rng = np.random.default_rng()
    created = []
    cases = [("normal", "Simulated normal clinician"), ("bulk_download", "Simulated bulk download"),
             ("probing", "Simulated blocked-access probing"), ("off_hours_sweep", "Simulated off-hours sweep")]
    for kind, label in cases:
        vec = _scenario(rng, kind, 1)[0]
        f = dict(zip(FEATURES, [float(v) for v in vec]))
        flagged, s = score(list(vec))
        row = {"scenario": kind, "features": f, "flagged": flagged, "score": round(s, 4)}
        if flagged:
            a = SecurityAlert(user_id=None, user_label=label, severity="high" if s < -0.12 else "medium",
                              score=round(s, 4), reasons=reasons_for(f), features=f, source="simulation")
            db.add(a)
            db.flush()
            row["alert_id"] = a.id
        created.append(row)
    db.commit()
    return created
