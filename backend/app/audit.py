"""Hash-chained audit log. Each entry's hash covers the previous entry's hash."""
from fastapi import Request

from .models import AuditLog, utcnow
from .security import sha256_hex

ZERO = "0" * 64


def _digest(prev: str, e: AuditLog) -> str:
    raw = "|".join(str(x) for x in (prev, e.ts.isoformat(), e.actor_id, e.actor_role, e.action, e.outcome,
                                     e.patient_id, e.target, e.detail, e.bytes))
    return sha256_hex(raw.encode())


def client_ip(request: Request | None) -> str:
    if request is None or request.client is None:
        return ""
    return request.client.host or ""


def log(db, request, actor, action, *, outcome="success", patient_id=None, target="", detail="", nbytes=0):
    """Write an audit entry and commit it immediately (denials must persist even if the request then fails)."""
    last = db.query(AuditLog).order_by(AuditLog.id.desc()).first()
    prev = last.hash if last else ZERO
    entry = AuditLog(
        ts=utcnow(),
        actor_id=getattr(actor, "id", None),
        actor_role=getattr(actor, "role", "") or "",
        actor_name=getattr(actor, "name", "") or "",
        action=action,
        outcome=outcome,
        patient_id=patient_id,
        target=str(target)[:80],
        detail=str(detail)[:400],
        bytes=nbytes,
        ip=client_ip(request),
        prev_hash=prev,
    )
    entry.hash = _digest(prev, entry)
    db.add(entry)
    db.commit()
    return entry


def verify_chain(db) -> dict:
    prev = ZERO
    count = 0
    for e in db.query(AuditLog).order_by(AuditLog.id.asc()).yield_per(500):
        if e.prev_hash != prev or e.hash != _digest(prev, e):
            return {"ok": False, "checked": count, "broken_at": e.id}
        prev = e.hash
        count += 1
    return {"ok": True, "checked": count, "broken_at": None}
