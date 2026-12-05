from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from .. import anomaly, audit
from ..database import get_db
from ..deps import require
from ..models import Appointment, AuditLog, Consent, Document, SecurityAlert, User, iso, utcnow
from ..schemas import RegisterBase, VerifyDecision
from ..security import hash_password, password_problem
from .auth import _unique_public_id, user_out

router = APIRouter(prefix="/api/admin", tags=["admin"])
Admin = Depends(require("admin"))


def admin_user(u: User) -> dict:
    o = user_out(u)
    o.pop("availability", None)
    o["last_login"] = iso(u.last_login)
    return o


@router.get("/stats")
def stats(user: User = Admin, db: Session = Depends(get_db)):
    by_role = dict(db.query(User.role, func.count()).group_by(User.role).all())
    return {
        "users": by_role,
        "pending_verifications": db.query(User).filter(User.status == "pending").count(),
        "open_alerts": db.query(SecurityAlert).filter(SecurityAlert.status == "open").count(),
        "documents": db.query(Document).count(),
        "pending_consents": db.query(Consent).filter(Consent.status == "pending").count(),
        "appointments_upcoming": db.query(Appointment).filter(Appointment.status.in_(("booked", "confirmed"))).count(),
        "denied_24h": db.query(AuditLog).filter(AuditLog.outcome == "denied", AuditLog.ts >= utcnow() - timedelta(hours=24)).count(),
    }


@router.get("/verifications")
def verifications(status: str = Query("pending"), role: str = Query(""), user: User = Admin, db: Session = Depends(get_db)):
    q = db.query(User).filter(User.role.in_(("doctor", "staff")))
    if status != "all":
        q = q.filter(User.status == status)
    if role in ("doctor", "staff"):
        q = q.filter(User.role == role)
    return [admin_user(u) for u in q.order_by(User.created_at.desc()).limit(200).all()]


@router.post("/users/{uid}/verify")
def verify(uid: int, body: VerifyDecision, request: Request, user: User = Admin, db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u or u.role not in ("doctor", "staff"):
        raise HTTPException(404, "Doctor or staff account not found.")
    if body.decision == "reject" and not body.note.strip():
        raise HTTPException(422, "Please give a reason for rejecting.")
    if body.decision == "approve":
        u.status, u.status_note, u.verified_at, u.verified_by = "active", body.note.strip(), utcnow(), user.id
    else:
        u.status, u.status_note, u.verified_at, u.verified_by = "rejected", body.note.strip(), None, user.id
    u.token_version += 1  # force fresh sign-in under the new status
    db.commit()
    audit.log(db, request, user, f"verify.{body.decision}", target=u.public_id, detail=f"{u.role} {u.name} / {u.reg_id}")
    return admin_user(u)


@router.get("/users")
def users(q: str = Query("", max_length=80), role: str = Query(""), user: User = Admin, db: Session = Depends(get_db)):
    query = db.query(User)
    if role in ("patient", "doctor", "staff", "admin"):
        query = query.filter(User.role == role)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(or_(User.name.ilike(like), User.email.ilike(like), User.public_id.ilike(like), User.reg_id.ilike(like)))
    return [admin_user(u) for u in query.order_by(User.created_at.desc()).limit(200).all()]


@router.post("/users/{uid}/suspend")
def suspend(uid: int, request: Request, user: User = Admin, db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u or u.role == "admin":
        raise HTTPException(404, "User not found (administrators cannot be suspended here).")
    u.status, u.token_version = "suspended", u.token_version + 1
    db.commit()
    audit.log(db, request, user, "user.suspend", target=u.public_id)
    return admin_user(u)


@router.post("/users/{uid}/reinstate")
def reinstate(uid: int, request: Request, user: User = Admin, db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u or u.status != "suspended":
        raise HTTPException(404, "No suspended user with that id.")
    u.status = "active" if (u.role in ("patient", "admin") or u.verified_at) else "pending"
    db.commit()
    audit.log(db, request, user, "user.reinstate", target=u.public_id)
    return admin_user(u)


@router.post("/admins")
def add_admin(body: RegisterBase, request: Request, user: User = Admin, db: Session = Depends(get_db)):
    problem = password_problem(body.password)
    if problem:
        raise HTTPException(422, problem)
    if db.query(User.id).filter(User.email == body.email.lower()).first():
        raise HTTPException(409, "That email is already registered.")
    a = User(role="admin", public_id=_unique_public_id(db, "admin"), name=body.name, email=body.email.lower(),
             phone=body.phone, password_hash=hash_password(body.password), status="active", profile={})
    db.add(a)
    db.commit()
    audit.log(db, request, user, "admin.create", target=a.public_id)
    return admin_user(a)


@router.get("/audit")
def audit_log(limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0), action: str = "", outcome: str = "",
              user: User = Admin, db: Session = Depends(get_db)):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action.ilike(f"{action}%"))
    if outcome in ("success", "denied"):
        q = q.filter(AuditLog.outcome == outcome)
    rows = q.order_by(AuditLog.id.desc()).offset(offset).limit(limit).all()
    pids = {r.patient_id for r in rows if r.patient_id}
    pmap = {u.id: u.public_id for u in db.query(User).filter(User.id.in_(pids)).all()} if pids else {}
    return [{"id": r.id, "ts": iso(r.ts), "actor": r.actor_name or "-", "role": r.actor_role, "action": r.action,
             "outcome": r.outcome, "patient": pmap.get(r.patient_id, ""), "target": r.target, "detail": r.detail,
             "ip": r.ip, "hash": r.hash[:12]} for r in rows]


@router.get("/audit/verify")
def audit_verify(user: User = Admin, db: Session = Depends(get_db)):
    return audit.verify_chain(db)


@router.get("/alerts")
def alerts(status: str = "open", user: User = Admin, db: Session = Depends(get_db)):
    q = db.query(SecurityAlert)
    if status in ("open", "reviewed"):
        q = q.filter(SecurityAlert.status == status)
    return [{"id": a.id, "ts": iso(a.ts), "user": a.user_label, "user_id": a.user_id, "severity": a.severity,
             "score": a.score, "reasons": a.reasons, "features": a.features, "source": a.source, "status": a.status}
            for a in q.order_by(SecurityAlert.id.desc()).limit(200).all()]


@router.post("/alerts/{aid}/review")
def review(aid: int, request: Request, user: User = Admin, db: Session = Depends(get_db)):
    a = db.get(SecurityAlert, aid)
    if not a:
        raise HTTPException(404, "Alert not found.")
    a.status, a.reviewed_by, a.reviewed_at = "reviewed", user.id, utcnow()
    db.commit()
    audit.log(db, request, user, "alert.review", target=f"alert:{a.id}")
    return {"ok": True}


@router.get("/ai/evaluation")
def ai_eval(user: User = Admin):
    return anomaly.evaluate()


@router.post("/ai/simulate")
def ai_simulate(request: Request, user: User = Admin, db: Session = Depends(get_db)):
    res = anomaly.simulate(db)
    audit.log(db, request, user, "ai.simulate", detail="synthetic scenarios (no real data)")
    return res
