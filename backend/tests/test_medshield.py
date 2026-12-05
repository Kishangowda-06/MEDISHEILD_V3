import datetime as dt
import uuid

import pytest

from app import config
from app.database import SessionLocal
from app.models import Appointment, AuditLog, Consent, Document, SecurityAlert, User, utcnow

PW = "Str0ngPassw0rd"


def _real_pdf(text: str) -> bytes:
    """Minimal valid one-page PDF with a text layer, so pypdf can really extract it."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    x = len(out)
    out += f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
    return out + f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF".encode()


PDF = _real_pdf("HbA1c 7.2 and cholesterol reported")


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


def uid():
    return uuid.uuid4().hex[:8]


@pytest.fixture(scope="module")
def admin(client):
    r = client.post("/api/auth/admin/setup", json={"name": "Root Admin", "email": "admin@mailbox-test.com", "password": PW,
                                                   "setup_code": "wrong-code"})
    assert r.status_code == 403
    r = client.post("/api/auth/admin/setup", json={"name": "Root Admin", "email": "admin@mailbox-test.com", "password": PW,
                                                   "setup_code": "test-setup-code"})
    assert r.status_code == 200, r.text
    # setup is one-time only
    assert client.post("/api/auth/admin/setup", json={"name": "Evil", "email": "evil@mailbox-test.com", "password": PW,
                                                      "setup_code": "test-setup-code"}).status_code == 409
    return r.json()["token"]


def patient(client, name="Asha Rao"):
    r = client.post("/api/auth/register/patient", json={"name": name, "email": f"p{uid()}@mailbox-test.com", "password": PW})
    assert r.status_code == 200, r.text
    d = r.json()
    return d["token"], d["user"]


def doctor(client, name="Dr Meera Iyer", spec="Cardiology"):
    lic = "KMC" + uid().upper()
    r = client.post("/api/auth/register/doctor", json={"name": name, "email": f"d{uid()}@mailbox-test.com", "password": PW,
                                                       "license_id": lic, "specialty": spec, "hospital": "City Hospital"})
    assert r.status_code == 200, r.text
    d = r.json()
    return d["token"], d["user"]


def verify(client, admin, user_id, decision="approve", note=""):
    return client.post(f"/api/admin/users/{user_id}/verify", headers=H(admin), json={"decision": decision, "note": note})


def verified_doctor(client, admin, **kw):
    tok, u = doctor(client, **kw)
    assert verify(client, admin, u["id"]).status_code == 200
    r = client.post(f"/api/auth/login/doctor", json={"email": u["email"], "password": PW})
    assert r.status_code == 200
    return r.json()["token"], r.json()["user"]


def upload(client, tok, title="Blood test"):
    r = client.post("/api/documents", headers=H(tok), data={"title": title, "category": "Lab report"},
                    files={"file": ("report.pdf", PDF, "application/pdf")})
    assert r.status_code == 200, r.text
    return r.json()


# ---------------- separate portals ----------------
def test_each_portal_accepts_only_its_own_role(client, admin):
    _, p = patient(client)
    for portal in ("doctor", "staff", "admin"):
        r = client.post(f"/api/auth/login/{portal}", json={"email": p["email"], "password": PW})
        assert r.status_code == 403, portal
    assert client.post("/api/auth/login/patient", json={"email": p["email"], "password": PW}).status_code == 200
    assert client.post("/api/auth/login/patient", json={"email": "admin@mailbox-test.com", "password": PW}).status_code == 403
    assert client.post("/api/auth/login/admin", json={"email": "admin@mailbox-test.com", "password": PW}).status_code == 200


def test_role_endpoints_are_enforced(client, admin):
    ptok, _ = patient(client)
    assert client.get("/api/admin/stats", headers=H(ptok)).status_code == 403
    assert client.get("/api/shared", headers=H(ptok)).status_code == 403
    assert client.get("/api/documents").status_code == 401


def test_lockout_after_failed_attempts(client):
    _, p = patient(client)
    for _ in range(5):
        assert client.post("/api/auth/login/patient", json={"email": p["email"], "password": "bad-password-1"}).status_code == 401
    assert client.post("/api/auth/login/patient", json={"email": p["email"], "password": PW}).status_code == 423


def test_weak_password_and_duplicate_email(client):
    r = client.post("/api/auth/register/patient", json={"name": "Weak One", "email": f"w{uid()}@mailbox-test.com", "password": "alllettersonly"})
    assert r.status_code == 422
    _, p = patient(client)
    r = client.post("/api/auth/register/patient", json={"name": "Dup", "email": p["email"], "password": PW})
    assert r.status_code == 409


def test_logout_revokes_token(client):
    tok, _ = patient(client)
    assert client.get("/api/auth/me", headers=H(tok)).status_code == 200
    client.post("/api/auth/logout", headers=H(tok))
    assert client.get("/api/auth/me", headers=H(tok)).status_code == 401


# ---------------- doctor verification ----------------
def test_unverified_doctor_is_locked_out_and_hidden(client, admin):
    dtok, d = doctor(client, name="Dr Pending Person")
    ptok, _ = patient(client)
    assert d["status"] == "pending"
    # cannot use protected doctor functions
    assert client.get("/api/appointments", headers=H(dtok)).status_code == 403
    assert client.post("/api/consents/access", headers=H(dtok), json={
        "patient_id": "MS-P-XXXXXXXX", "patient_name": "Someone", "purpose": "checking", "duration_hours": 2}).status_code == 403
    # invisible to patients, by name, doctor id and licence id
    for q in ("Pending Person", d["public_id"], d["reg_id"]):
        assert client.get("/api/doctors", params={"q": q}, headers=H(ptok)).json() == []
    # admin approval makes them visible by name, id and licence
    assert verify(client, admin, d["id"]).status_code == 200
    for q in ("Pending Person", d["public_id"], d["reg_id"].lower()):
        res = client.get("/api/doctors", params={"q": q}, headers=H(ptok)).json()
        assert [x["id"] for x in res] == [d["public_id"]]
    # old token no longer valid after verification change, fresh login works
    assert client.get("/api/appointments", headers=H(dtok)).status_code == 401


def test_rejected_doctor_cannot_login_and_reason_required(client, admin):
    _, d = doctor(client, name="Dr Fake Person")
    assert verify(client, admin, d["id"], "reject", "").status_code == 422
    assert verify(client, admin, d["id"], "reject", "Licence not found").status_code == 200
    r = client.post("/api/auth/login/doctor", json={"email": d["email"], "password": PW})
    assert r.status_code == 403 and "Licence not found" in r.text


def test_duplicate_licence_rejected(client):
    _, d = doctor(client)
    r = client.post("/api/auth/register/doctor", json={"name": "Dr Clone", "email": f"c{uid()}@mailbox-test.com", "password": PW,
                                                       "license_id": d["reg_id"], "specialty": "ENT"})
    assert r.status_code == 409


def test_only_admin_can_verify(client, admin):
    dtok, d = doctor(client)
    ptok, _ = patient(client)
    r = client.post(f"/api/admin/users/{d['id']}/verify", headers=H(ptok), json={"decision": "approve"})
    assert r.status_code == 403
    r = client.post(f"/api/admin/users/{d['id']}/verify", headers=H(dtok), json={"decision": "approve"})
    assert r.status_code == 403   # a doctor cannot verify themselves


# ---------------- consent & vault ----------------
def test_consent_lifecycle_controls_document_access(client, admin):
    ptok, p = patient(client, "Ravi Kumar")
    dtok, d = verified_doctor(client, admin)
    doc = upload(client, ptok)
    other = upload(client, ptok, "Second report")

    # no consent yet -> denied
    assert client.get(f"/api/documents/{doc['id']}/download", headers=H(dtok)).status_code == 403
    # wrong name with right ID is refused
    bad = client.post("/api/consents/access", headers=H(dtok), json={"patient_id": p["public_id"], "patient_name": "Wrong Name",
                                                                      "purpose": "follow up", "duration_hours": 4})
    assert bad.status_code == 404
    r = client.post("/api/consents/access", headers=H(dtok), json={"patient_id": p["public_id"], "patient_name": "ravi  kumar",
                                                                    "categories": ["Lab report"], "purpose": "follow up visit", "duration_hours": 4})
    assert r.status_code == 200, r.text
    cid = r.json()["id"]
    # still no access while pending
    assert client.get(f"/api/documents/{doc['id']}/download", headers=H(dtok)).status_code == 403
    # patient approves ONE document only
    assert client.post(f"/api/consents/{cid}/approve", headers=H(ptok), json={"document_ids": [doc["id"]], "duration_hours": 2}).status_code == 200
    assert client.get(f"/api/documents/{doc['id']}/download", headers=H(dtok)).content == PDF
    assert client.get(f"/api/documents/{other['id']}/download", headers=H(dtok)).status_code == 403
    shared = client.get("/api/shared", headers=H(dtok)).json()
    assert len(shared) == 1 and [x["id"] for x in shared[0]["documents"]] == [doc["id"]]
    # doctor cannot list patient's vault directly
    assert client.get("/api/documents", headers=H(dtok)).status_code == 403
    # patient sees who accessed
    hist = client.get("/api/me/history", headers=H(ptok)).json()
    assert any(h["action"] == "document.download" and h["actor"] == d["name"] for h in hist)
    # revoke -> immediately blocked
    assert client.post(f"/api/consents/{cid}/revoke", headers=H(ptok)).status_code == 200
    assert client.get(f"/api/documents/{doc['id']}/download", headers=H(dtok)).status_code == 403
    assert client.get("/api/shared", headers=H(dtok)).json() == []


def test_consent_expiry(client, admin):
    ptok, p = patient(client, "Expiry Test")
    dtok, d = verified_doctor(client, admin)
    doc = upload(client, ptok)
    cid = client.post("/api/consents/access", headers=H(dtok), json={"patient_id": p["public_id"], "patient_name": p["name"],
                                                                      "purpose": "expiry check", "duration_hours": 1}).json()["id"]
    client.post(f"/api/consents/{cid}/approve", headers=H(ptok), json={"document_ids": [doc["id"]], "duration_hours": 1})
    assert client.get(f"/api/documents/{doc['id']}/download", headers=H(dtok)).status_code == 200
    with SessionLocal() as db:
        c = db.get(Consent, cid)
        c.expires_at = utcnow() - dt.timedelta(minutes=1)
        db.commit()
    assert client.get(f"/api/documents/{doc['id']}/download", headers=H(dtok)).status_code == 403
    assert client.get("/api/consents/incoming", headers=H(ptok)).json()[0]["status"] == "expired"


def test_patient_cannot_touch_another_patients_document(client):
    atok, _ = patient(client, "Alice Owner")
    btok, _ = patient(client, "Bob Other")
    doc = upload(client, atok)
    for method, path in (("get", f"/api/documents/{doc['id']}/download"), ("post", f"/api/documents/{doc['id']}/verify"),
                         ("delete", f"/api/documents/{doc['id']}"), ("get", f"/api/documents/{doc['id']}/explain")):
        assert getattr(client, method)(path, headers=H(btok)).status_code == 404, path


def test_admin_and_staff_cannot_read_documents(client, admin):
    ptok, _ = patient(client)
    doc = upload(client, ptok)
    assert client.get(f"/api/documents/{doc['id']}/download", headers=H(admin)).status_code == 403


def test_pdf_explain_finds_terms_in_requested_language(client):
    ptok, _ = patient(client)
    doc = upload(client, ptok)
    r = client.get(f"/api/documents/{doc['id']}/explain", params={"lang": "hi"}, headers=H(ptok)).json()
    assert {t["term"] for t in r["terms"]} >= {"hba1c", "cholesterol"}


def test_upload_validation(client):
    ptok, _ = patient(client)
    r = client.post("/api/documents", headers=H(ptok), data={"title": "x1", "category": "Lab report"},
                    files={"file": ("evil.exe", b"MZ....", "application/octet-stream")})
    assert r.status_code == 415
    r = client.post("/api/documents", headers=H(ptok), data={"title": "x1", "category": "Lab report"},
                    files={"file": ("fake.pdf", b"not a pdf", "application/pdf")})
    assert r.status_code == 415


def test_tampering_is_detected_and_alerted(client, admin):
    ptok, p = patient(client)
    doc = upload(client, ptok)
    assert client.post(f"/api/documents/{doc['id']}/verify", headers=H(ptok)).json()["ok"] is True
    with SessionLocal() as db:
        stored = db.get(Document, doc["id"]).stored_name
    # attacker replaces the encrypted blob with a validly-encrypted but different file
    from app.security import _fernet
    (config.VAULT_DIR / stored).write_bytes(_fernet.encrypt(b"%PDF-1.4 forged"))
    r = client.get(f"/api/documents/{doc['id']}/download", headers=H(ptok))
    assert r.status_code == 409
    assert client.post(f"/api/documents/{doc['id']}/verify", headers=H(ptok)).json()["ok"] is False
    alerts = client.get("/api/admin/alerts", headers=H(admin)).json()
    assert any(a["source"] == "integrity" for a in alerts)
    # raw corruption of the blob is caught too
    doc2 = upload(client, ptok)
    with SessionLocal() as db:
        s2 = db.get(Document, doc2["id"]).stored_name
    (config.VAULT_DIR / s2).write_bytes(b"garbage")
    assert client.get(f"/api/documents/{doc2['id']}/download", headers=H(ptok)).status_code == 409


def test_staff_upload_requires_patient_approval_and_is_single_use(client, admin):
    ptok, p = patient(client, "Report Patient")
    r = client.post("/api/auth/register/staff", json={"name": "Lab Tech", "email": f"s{uid()}@mailbox-test.com", "password": PW,
                                                     "staff_id": "LAB" + uid().upper(), "org_name": "City Labs", "org_type": "laboratory"})
    stok, s = r.json()["token"], r.json()["user"]
    assert client.post("/api/consents/upload", headers=H(stok), json={}).status_code == 403  # pending staff blocked
    verify(client, admin, s["id"])
    stok = client.post("/api/auth/login/staff", json={"email": s["email"], "password": PW}).json()["token"]
    cid = client.post("/api/consents/upload", headers=H(stok), json={
        "patient_id": p["public_id"], "patient_name": p["name"], "title": "CBC report", "category": "Lab report",
        "purpose": "Lab result delivery"}).json()["id"]
    files = {"file": ("cbc.pdf", PDF, "application/pdf")}
    assert client.post(f"/api/consents/{cid}/upload", headers=H(stok), files=files).status_code == 403  # not approved yet
    assert client.post(f"/api/consents/{cid}/approve", headers=H(ptok), json={"document_ids": [], "duration_hours": 24}).status_code == 200
    r = client.post(f"/api/consents/{cid}/upload", headers=H(stok), files={"file": ("cbc.pdf", PDF, "application/pdf")})
    assert r.status_code == 200, r.text
    assert client.post(f"/api/consents/{cid}/upload", headers=H(stok), files={"file": ("cbc.pdf", PDF, "application/pdf")}).status_code == 403
    docs = client.get("/api/documents", headers=H(ptok)).json()
    assert docs[0]["title"] == "CBC report" and "City Labs" in docs[0]["uploaded_by"]
    # staff cannot read it back
    assert client.get(f"/api/documents/{docs[0]['id']}/download", headers=H(stok)).status_code == 403


# ---------------- appointments ----------------
def _next_weekday(days_ahead=2):
    d = dt.date.today() + dt.timedelta(days=days_ahead)
    return d


def test_appointment_booking_conflicts_and_cancel(client, admin):
    dtok, d = verified_doctor(client, admin, name="Dr Slot Keeper", spec="Dermatology")
    day = _next_weekday(3)
    r = client.put("/api/me/availability", headers=H(dtok), json={"slot_minutes": 30, "windows": [
        {"day": day.weekday(), "start": "09:00", "end": "11:00"}]})
    assert r.status_code == 200
    assert client.put("/api/me/availability", headers=H(dtok), json={"slot_minutes": 30, "windows": [
        {"day": 1, "start": "09:00", "end": "11:00"}, {"day": 1, "start": "10:00", "end": "12:00"}]}).status_code == 422
    client.put("/api/me/availability", headers=H(dtok), json={"slot_minutes": 30, "windows": [{"day": day.weekday(), "start": "09:00", "end": "11:00"}]})
    ptok, _ = patient(client)
    p2tok, _ = patient(client)
    slots = client.get(f"/api/doctors/{d['public_id']}/slots", params={"date": day.isoformat()}, headers=H(ptok)).json()
    assert [s["time"] for s in slots] == ["09:00", "09:30", "10:00", "10:30"]
    body = {"doctor_id": d["public_id"], "date": day.isoformat(), "time": "09:30", "reason": "rash"}
    r = client.post("/api/appointments", headers=H(ptok), json=body)
    assert r.status_code == 200, r.text
    aid = r.json()["id"]
    assert client.post("/api/appointments", headers=H(p2tok), json=body).status_code == 409          # same slot
    assert client.post("/api/appointments", headers=H(p2tok), json={**body, "time": "09:45"}).status_code == 422  # not a slot
    assert client.post("/api/appointments", headers=H(p2tok), json={**body, "date": "2020-01-01"}).status_code == 422
    assert [s for s in client.get(f"/api/doctors/{d['public_id']}/slots", params={"date": day.isoformat()}, headers=H(ptok)).json()
            if s["time"] == "09:30"][0]["available"] is False
    # another patient cannot cancel it; the doctor can confirm
    assert client.post(f"/api/appointments/{aid}/cancel", headers=H(p2tok)).status_code == 404
    assert client.post(f"/api/appointments/{aid}/status", headers=H(dtok), json={"status": "confirmed"}).status_code == 200
    mine = client.get("/api/appointments", headers=H(dtok)).json()
    assert mine[0]["patient"]["name"] and mine[0]["status"] == "confirmed"
    assert client.post(f"/api/appointments/{aid}/cancel", headers=H(ptok)).status_code == 200
    assert client.post("/api/appointments", headers=H(p2tok), json=body).status_code == 200            # slot freed


# ---------------- audit & AI ----------------
def test_audit_chain_detects_edits(client, admin):
    assert client.get("/api/admin/audit/verify", headers=H(admin)).json()["ok"] is True
    with SessionLocal() as db:
        row = db.query(AuditLog).filter(AuditLog.action == "login.success").first()
        old = row.detail
        row.detail = "edited by attacker"
        db.commit()
    res = client.get("/api/admin/audit/verify", headers=H(admin)).json()
    assert res["ok"] is False and res["broken_at"]
    with SessionLocal() as db:
        db.get(AuditLog, res["broken_at"]).detail = old
        db.commit()
    assert client.get("/api/admin/audit/verify", headers=H(admin)).json()["ok"] is True


def test_probing_triggers_alert_but_never_blocks_anyone(client, admin):
    dtok, d = verified_doctor(client, admin)
    for i in range(12):   # guess patient IDs
        assert client.post("/api/consents/access", headers=H(dtok), json={
            "patient_id": f"MS-P-GUESS{i:03d}", "patient_name": "Nobody Here", "purpose": "probing ids", "duration_hours": 1}).status_code == 404
    alerts = client.get("/api/admin/alerts", headers=H(admin)).json()
    mine = [a for a in alerts if d["public_id"] in a["user"]]
    assert len(mine) == 1 and any("blocked access attempts" in r for r in mine[0]["reasons"])
    assert mine[0]["features"]["denied_1h"] >= 5
    assert client.get("/api/appointments", headers=H(dtok)).status_code == 200  # AI never blocks


def test_ai_evaluation_and_simulation_admin_only(client, admin):
    ptok, _ = patient(client)
    assert client.get("/api/admin/ai/evaluation", headers=H(ptok)).status_code == 403
    ev = client.get("/api/admin/ai/evaluation", headers=H(admin)).json()
    assert ev["recall"] > 0.7 and ev["precision"] > 0.9
    assert len(client.post("/api/admin/ai/simulate", headers=H(admin)).json()) == 4


def test_suspension_kills_session(client, admin):
    tok, p = patient(client)
    assert client.post(f"/api/admin/users/{p['id']}/suspend", headers=H(admin)).status_code == 200
    assert client.get("/api/auth/me", headers=H(tok)).status_code == 401
    assert client.post("/api/auth/login/patient", json={"email": p["email"], "password": PW}).status_code == 403
    assert client.post(f"/api/admin/users/{p['id']}/reinstate", headers=H(admin)).status_code == 200
    assert client.post("/api/auth/login/patient", json={"email": p["email"], "password": PW}).status_code == 200


def test_companion_languages_and_advice_guard(client):
    for lang in ("en", "hi", "kn"):
        r = client.post("/api/companion/chat", json={"message": "hba1c", "lang": lang}).json()
        assert r["reply"] and r["lang"] == lang
    r = client.post("/api/companion/chat", json={"message": "should I take more insulin", "lang": "en"}).json()
    assert r.get("disclaimer") is True
