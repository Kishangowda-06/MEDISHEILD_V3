"""Medical document vault + consent workflow. Authorization is enforced here, never in the AI layer."""
from datetime import timedelta
from io import BytesIO
from pathlib import PurePath

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from .. import anomaly, audit, companion
from ..config import ALLOWED_EXTENSIONS, MAX_UPLOAD_MB
from ..database import get_db
from ..deps import require
from ..models import AuditLog, Consent, Document, SecurityAlert, User, iso, utcnow
from ..schemas import CATEGORIES, AccessRequestIn, ApproveIn, UploadRequestIn
from ..security import VaultError, delete_blob, load_decrypted, sha256_hex, store_encrypted

router = APIRouter(prefix="/api", tags=["vault"])

MIME = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".txt": "text/plain"}


# ---------------- helpers ----------------
def _validate_upload(name: str, data: bytes) -> tuple[str, str]:
    ext = PurePath(name or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(415, "Allowed file types: PDF, PNG, JPG, TXT.")
    if not data:
        raise HTTPException(422, "The file is empty.")
    if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {MAX_UPLOAD_MB} MB.")
    ok = ((ext == ".pdf" and data[:5] == b"%PDF-") or (ext == ".png" and data[:8] == b"\x89PNG\r\n\x1a\n") or
          (ext in (".jpg", ".jpeg") and data[:3] == b"\xff\xd8\xff") or (ext == ".txt" and b"\x00" not in data[:4096]))
    if not ok:
        raise HTTPException(415, "The file content does not match its extension.")
    return ext, MIME[ext]


async def _read(file: UploadFile) -> bytes:
    data = await file.read(MAX_UPLOAD_MB * 1024 * 1024 + 1)
    return data


def _safe_name(name: str) -> str:
    base = PurePath(name or "file").name
    return "".join(c for c in base if c.isprintable() and c not in '\\/:*?"<>|')[:200] or "file"


def doc_out(d: Document, uploader: User | None = None) -> dict:
    return {"id": d.id, "title": d.title, "category": d.category, "notes": d.notes, "filename": d.original_name,
            "mime": d.mime, "size": d.size, "sha256": d.sha256, "created_at": iso(d.created_at),
            "integrity_ok": d.integrity_ok, "last_verified_at": iso(d.last_verified_at),
            "uploaded_by": (uploader.name + (f" ({uploader.hospital})" if uploader.role == "staff" and uploader.hospital else ""))
            if uploader else ""}


def active_access(c: Consent) -> bool:
    return c.kind == "access" and c.status == "approved" and c.expires_at is not None and c.expires_at > utcnow()


def eff_status(c: Consent) -> str:
    if c.status == "approved":
        if c.kind == "upload" and c.uploaded_document_id:
            return "completed"
        if c.expires_at and c.expires_at <= utcnow():
            return "expired"
    return c.status


def authorize_document(db, request, user: User, doc: Document, action: str) -> str:
    """Server-side zero-trust check for every document operation. Returns how access was granted."""
    if user.role == "patient" and doc.owner_id == user.id:
        return "owner"
    if user.role == "doctor" and user.status == "active":
        for c in db.query(Consent).filter(Consent.kind == "access", Consent.requester_id == user.id,
                                          Consent.patient_id == doc.owner_id, Consent.status == "approved").all():
            if active_access(c) and doc.id in (c.document_ids or []):
                return f"consent:{c.id}"
    audit.log(db, request, user, "access.denied", outcome="denied", patient_id=doc.owner_id, target=f"doc:{doc.id}",
              detail=f"{action}: no ownership or active consent")
    anomaly.check_actor(db, user)
    if user.role == "patient":
        raise HTTPException(404, "Document not found.")
    raise HTTPException(403, "You do not have an active consent for this document.")


def _get_doc(db, doc_id: int) -> Document:
    d = db.get(Document, doc_id)
    if not d:
        raise HTTPException(404, "Document not found.")
    return d


def _plain(db, request, doc: Document) -> bytes:
    """Decrypt and verify SHA-256. A mismatch raises an integrity alert for the administrator."""
    try:
        data = load_decrypted(doc.stored_name)
        ok = sha256_hex(data) == doc.sha256
        reason = "hash mismatch"
    except VaultError as e:
        data, ok, reason = b"", False, str(e)
    doc.integrity_ok = ok
    doc.last_verified_at = utcnow()
    db.commit()
    if not ok:
        owner = db.get(User, doc.owner_id)
        db.add(SecurityAlert(user_id=doc.owner_id, user_label=f"Document #{doc.id} of {owner.public_id if owner else '?'}",
                             severity="high", score=-1.0, source="integrity",
                             reasons=[f"Integrity check failed for '{doc.title}': {reason}"], features={"document_id": doc.id}))
        db.commit()
        audit.log(db, request, None, "integrity.failed", outcome="denied", patient_id=doc.owner_id,
                  target=f"doc:{doc.id}", detail=reason)
        raise HTTPException(409, "Integrity check failed: this document no longer matches its original fingerprint. "
                                 "It has not been released and the administrator was alerted.")
    return data


def _find_patient(db, request, requester: User, patient_id: str, patient_name: str) -> User:
    p = db.query(User).filter(User.public_id == patient_id.strip().upper(), User.role == "patient",
                              User.status == "active").first()
    if not p or " ".join(p.name.lower().split()) != " ".join(patient_name.lower().split()):
        audit.log(db, request, requester, "access.denied", outcome="denied", target="patient lookup",
                  detail="patient ID and name did not match")
        anomaly.check_actor(db, requester)
        raise HTTPException(404, "No patient matches that ID and full name.")
    return p


# ---------------- patient: own documents ----------------
@router.get("/documents/categories")
def categories():
    return CATEGORIES


@router.post("/documents")
async def upload_document(request: Request, title: str = Form(..., min_length=2, max_length=200),
                          category: str = Form(...), notes: str = Form("", max_length=500),
                          file: UploadFile = File(...), user: User = Depends(require("patient")),
                          db: Session = Depends(get_db)):
    if category not in CATEGORIES:
        raise HTTPException(422, "Unknown category.")
    data = await _read(file)
    ext, mime = _validate_upload(file.filename, data)
    d = Document(owner_id=user.id, uploaded_by_id=user.id, category=category, title=title.strip(), notes=notes.strip(),
                 original_name=_safe_name(file.filename), mime=mime, size=len(data), sha256=sha256_hex(data),
                 stored_name=store_encrypted(data), integrity_ok=True, last_verified_at=utcnow())
    db.add(d)
    db.commit()
    audit.log(db, request, user, "document.upload", patient_id=user.id, target=f"doc:{d.id}", nbytes=len(data))
    return doc_out(d, user)


@router.get("/documents")
def list_documents(user: User = Depends(require("patient")), db: Session = Depends(get_db)):
    docs = db.query(Document).filter(Document.owner_id == user.id).order_by(Document.created_at.desc()).all()
    up = {u.id: u for u in db.query(User).filter(User.id.in_({d.uploaded_by_id for d in docs})).all()} if docs else {}
    return [doc_out(d, up.get(d.uploaded_by_id)) for d in docs]


@router.get("/documents/{doc_id}/download")
def download(doc_id: int, request: Request, user: User = Depends(require("patient", "doctor")),
             db: Session = Depends(get_db)):
    doc = _get_doc(db, doc_id)
    via = authorize_document(db, request, user, doc, "download")
    data = _plain(db, request, doc)
    audit.log(db, request, user, "document.download", patient_id=doc.owner_id, target=f"doc:{doc.id}",
              detail=via, nbytes=len(data))
    anomaly.check_actor(db, user)
    return Response(content=data, media_type=doc.mime, headers={
        "Content-Disposition": f'attachment; filename="{doc.original_name}"',
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
        "Content-Security-Policy": "sandbox; default-src 'none'"})


@router.post("/documents/{doc_id}/verify")
def verify_integrity(doc_id: int, request: Request, user: User = Depends(require("patient")), db: Session = Depends(get_db)):
    doc = _get_doc(db, doc_id)
    authorize_document(db, request, user, doc, "verify")
    try:
        actual = sha256_hex(load_decrypted(doc.stored_name))
        reason = ""
    except VaultError as e:
        actual, reason = "", str(e)
    ok = actual == doc.sha256
    doc.integrity_ok, doc.last_verified_at = ok, utcnow()
    db.commit()
    if not ok:
        db.add(SecurityAlert(user_id=doc.owner_id, user_label=f"Document #{doc.id} of {user.public_id}", severity="high",
                             score=-1.0, source="integrity", features={"document_id": doc.id},
                             reasons=[f"Integrity check failed for '{doc.title}': {reason or 'hash mismatch'}"]))
        db.commit()
    audit.log(db, request, user, "document.verify", outcome="success" if ok else "denied", patient_id=user.id,
              target=f"doc:{doc.id}", detail="intact" if ok else "TAMPERED")
    return {"ok": ok, "expected": doc.sha256, "actual": actual, "checked_at": iso(doc.last_verified_at), "reason": reason}


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: int, request: Request, user: User = Depends(require("patient")), db: Session = Depends(get_db)):
    doc = _get_doc(db, doc_id)
    authorize_document(db, request, user, doc, "delete")
    stored = doc.stored_name
    db.delete(doc)
    db.commit()
    delete_blob(stored)
    audit.log(db, request, user, "document.delete", patient_id=user.id, target=f"doc:{doc_id}")
    return {"ok": True}


@router.get("/documents/{doc_id}/explain")
def explain_document(doc_id: int, request: Request, lang: str = "en", user: User = Depends(require("patient", "doctor")),
                     db: Session = Depends(get_db)):
    """Find medical terms in a text/PDF document and explain them (general information, not advice)."""
    doc = _get_doc(db, doc_id)
    via = authorize_document(db, request, user, doc, "explain")
    data = _plain(db, request, doc)
    text = ""
    if doc.mime == "text/plain":
        text = data.decode("utf-8", errors="ignore")
    elif doc.mime == "application/pdf":
        try:
            from pypdf import PdfReader
            text = "\n".join((p.extract_text() or "") for p in PdfReader(BytesIO(data)).pages[:40])
        except Exception:
            text = ""
    audit.log(db, request, user, "document.explain", patient_id=doc.owner_id, target=f"doc:{doc.id}", detail=via, nbytes=len(data))
    anomaly.check_actor(db, user)
    if not text.strip():
        return {"terms": [], "message": "No readable text found (images and scanned PDFs are not read)."}
    return {"terms": companion.explain_terms(text[:300000], lang), "message": "", "disclaimer": companion.DISCLAIMER.get(lang, companion.DISCLAIMER["en"])}


# ---------------- consent: requests ----------------
def consent_out(c: Consent, users: dict, docs: dict, viewer: User) -> dict:
    r, p = users.get(c.requester_id), users.get(c.patient_id)
    out = {"id": c.id, "kind": c.kind, "status": eff_status(c), "purpose": c.purpose, "categories": c.categories or [],
           "duration_hours": c.duration_hours, "report_title": c.report_title, "created_at": iso(c.created_at),
           "decided_at": iso(c.decided_at), "expires_at": iso(c.expires_at),
           "requester": {"id": r.public_id, "name": r.name, "role": r.role, "specialty": r.specialty,
                         "hospital": r.hospital, "license_id": r.reg_id} if r else None,
           "patient": {"id": p.public_id, "name": p.name} if p and viewer.role != "patient" else None,
           "documents": [{"id": docs[i].id, "title": docs[i].title, "category": docs[i].category, "mime": docs[i].mime,
                          "size": docs[i].size} for i in (c.document_ids or []) if i in docs]}
    return out


def _bundle(db, consents: list[Consent]):
    uids = {c.requester_id for c in consents} | {c.patient_id for c in consents}
    dids = {i for c in consents for i in (c.document_ids or [])}
    users = {u.id: u for u in db.query(User).filter(User.id.in_(uids)).all()} if uids else {}
    docs = {d.id: d for d in db.query(Document).filter(Document.id.in_(dids)).all()} if dids else {}
    return users, docs


def _no_dupe(db, requester, patient, kind):
    if db.query(Consent.id).filter(Consent.requester_id == requester.id, Consent.patient_id == patient.id,
                                   Consent.kind == kind, Consent.status == "pending").first():
        raise HTTPException(409, "You already have a pending request for this patient.")


@router.post("/consents/access")
def request_access(body: AccessRequestIn, request: Request, user: User = Depends(require("doctor")), db: Session = Depends(get_db)):
    bad = [c for c in body.categories if c not in CATEGORIES]
    if bad:
        raise HTTPException(422, "Unknown category.")
    patient = _find_patient(db, request, user, body.patient_id, body.patient_name)
    _no_dupe(db, user, patient, "access")
    c = Consent(kind="access", patient_id=patient.id, requester_id=user.id, purpose=body.purpose.strip(),
                categories=body.categories, duration_hours=body.duration_hours)
    db.add(c)
    db.commit()
    audit.log(db, request, user, "consent.request", patient_id=patient.id, target=f"consent:{c.id}", detail="access")
    return {"id": c.id, "status": c.status}


@router.post("/consents/upload")
def request_upload(body: UploadRequestIn, request: Request, user: User = Depends(require("staff")), db: Session = Depends(get_db)):
    if body.category not in CATEGORIES:
        raise HTTPException(422, "Unknown category.")
    patient = _find_patient(db, request, user, body.patient_id, body.patient_name)
    _no_dupe(db, user, patient, "upload")
    c = Consent(kind="upload", patient_id=patient.id, requester_id=user.id, purpose=body.purpose.strip(),
                categories=[body.category], duration_hours=72, report_title=body.title.strip())
    db.add(c)
    db.commit()
    audit.log(db, request, user, "consent.request", patient_id=patient.id, target=f"consent:{c.id}", detail="upload")
    return {"id": c.id, "status": c.status}


@router.get("/consents/incoming")
def incoming(user: User = Depends(require("patient")), db: Session = Depends(get_db)):
    rows = db.query(Consent).filter(Consent.patient_id == user.id).order_by(Consent.created_at.desc()).limit(200).all()
    users, docs = _bundle(db, rows)
    return [consent_out(c, users, docs, user) for c in rows]


@router.get("/consents/mine")
def mine(user: User = Depends(require("doctor", "staff")), db: Session = Depends(get_db)):
    rows = db.query(Consent).filter(Consent.requester_id == user.id).order_by(Consent.created_at.desc()).limit(200).all()
    users, docs = _bundle(db, rows)
    return [consent_out(c, users, docs, user) for c in rows]


def _patient_consent(db, user, cid) -> Consent:
    c = db.get(Consent, cid)
    if not c or c.patient_id != user.id:
        raise HTTPException(404, "Request not found.")
    return c


@router.post("/consents/{cid}/approve")
def approve(cid: int, body: ApproveIn, request: Request, user: User = Depends(require("patient")), db: Session = Depends(get_db)):
    c = _patient_consent(db, user, cid)
    if c.status != "pending":
        raise HTTPException(409, f"This request is already {eff_status(c)}.")
    if c.kind == "access":
        ids = list(dict.fromkeys(body.document_ids))
        if not ids:
            raise HTTPException(422, "Choose at least one document to share.")
        owned = {d.id for d in db.query(Document.id).filter(Document.owner_id == user.id, Document.id.in_(ids)).all()}
        if set(ids) - owned:
            raise HTTPException(422, "One or more selected documents are not yours.")
        c.document_ids = ids
        c.expires_at = utcnow() + timedelta(hours=min(body.duration_hours, c.duration_hours))
    else:
        c.expires_at = utcnow() + timedelta(hours=min(body.duration_hours, 168))
    c.status, c.decided_at = "approved", utcnow()
    db.commit()
    audit.log(db, request, user, "consent.approve", patient_id=user.id, target=f"consent:{c.id}",
              detail=f"{c.kind}; docs={c.document_ids}; until {iso(c.expires_at)}")
    return {"ok": True, "expires_at": iso(c.expires_at)}


@router.post("/consents/{cid}/reject")
def reject(cid: int, request: Request, user: User = Depends(require("patient")), db: Session = Depends(get_db)):
    c = _patient_consent(db, user, cid)
    if c.status != "pending":
        raise HTTPException(409, f"This request is already {eff_status(c)}.")
    c.status, c.decided_at = "rejected", utcnow()
    db.commit()
    audit.log(db, request, user, "consent.reject", patient_id=user.id, target=f"consent:{c.id}")
    return {"ok": True}


@router.post("/consents/{cid}/revoke")
def revoke(cid: int, request: Request, user: User = Depends(require("patient")), db: Session = Depends(get_db)):
    c = _patient_consent(db, user, cid)
    if c.status != "approved":
        raise HTTPException(409, "Only approved requests can be revoked.")
    c.status, c.expires_at = "revoked", utcnow()
    db.commit()
    audit.log(db, request, user, "consent.revoke", patient_id=user.id, target=f"consent:{c.id}")
    return {"ok": True}


@router.post("/consents/{cid}/withdraw")
def withdraw(cid: int, request: Request, user: User = Depends(require("doctor", "staff")), db: Session = Depends(get_db)):
    c = db.get(Consent, cid)
    if not c or c.requester_id != user.id:
        raise HTTPException(404, "Request not found.")
    if c.status != "pending":
        raise HTTPException(409, "Only pending requests can be withdrawn.")
    c.status, c.decided_at = "rejected", utcnow()
    db.commit()
    audit.log(db, request, user, "consent.withdraw", patient_id=c.patient_id, target=f"consent:{c.id}")
    return {"ok": True}


# ---------------- doctor: shared records / staff: consented upload ----------------
@router.get("/shared")
def shared_with_me(request: Request, user: User = Depends(require("doctor")), db: Session = Depends(get_db)):
    rows = [c for c in db.query(Consent).filter(Consent.requester_id == user.id, Consent.kind == "access",
                                                Consent.status == "approved").all() if active_access(c)]
    users, docs = _bundle(db, rows)
    for c in rows:
        audit.log(db, request, user, "records.view", patient_id=c.patient_id, target=f"consent:{c.id}")
    anomaly.check_actor(db, user)
    return [consent_out(c, users, docs, user) for c in rows]


@router.post("/consents/{cid}/upload")
async def staff_upload(cid: int, request: Request, file: UploadFile = File(...), user: User = Depends(require("staff")),
                       db: Session = Depends(get_db)):
    c = db.get(Consent, cid)
    if not c or c.requester_id != user.id or c.kind != "upload":
        raise HTTPException(404, "Request not found.")
    if eff_status(c) != "approved":
        audit.log(db, request, user, "access.denied", outcome="denied", patient_id=c.patient_id, target=f"consent:{c.id}",
                  detail=f"upload while {eff_status(c)}")
        raise HTTPException(403, f"Upload not allowed: request is {eff_status(c)}.")
    data = await _read(file)
    ext, mime = _validate_upload(file.filename, data)
    d = Document(owner_id=c.patient_id, uploaded_by_id=user.id, category=(c.categories or ["Other"])[0],
                 title=c.report_title, notes=f"Submitted by {user.name}, {user.hospital}. Purpose: {c.purpose}"[:500],
                 original_name=_safe_name(file.filename), mime=mime, size=len(data), sha256=sha256_hex(data),
                 stored_name=store_encrypted(data), integrity_ok=True, last_verified_at=utcnow())
    db.add(d)
    db.flush()
    c.uploaded_document_id = d.id  # approval is single-use
    db.commit()
    audit.log(db, request, user, "document.upload", patient_id=c.patient_id, target=f"doc:{d.id}",
              detail=f"via consent:{c.id}", nbytes=len(data))
    return {"ok": True, "document_id": d.id}


# ---------------- patient: who touched my records ----------------
@router.get("/me/history")
def access_history(user: User = Depends(require("patient")), db: Session = Depends(get_db)):
    rows = (db.query(AuditLog).filter(AuditLog.patient_id == user.id)
            .filter((AuditLog.actor_id != user.id) | (AuditLog.actor_id.is_(None)))
            .order_by(AuditLog.id.desc()).limit(200).all())
    return [{"ts": iso(r.ts), "actor": r.actor_name or "System", "role": r.actor_role, "action": r.action,
             "outcome": r.outcome, "detail": r.detail if not r.detail.startswith("consent:") else "via your consent"}
            for r in rows]
