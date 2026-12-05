import os
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import audit
from ..config import DATA_DIR, LOCKOUT_MINUTES, MAX_FAILED_LOGINS
from ..database import get_db
from ..deps import current_user
from ..models import User, iso, utcnow
from ..schemas import (AdminSetup, DoctorRegister, LoginIn, PasswordChange, PatientRegister, ProfileUpdate,
                       StaffRegister)
from ..security import create_token, hash_password, new_public_id, password_problem, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])
ROLES = ("patient", "doctor", "staff", "admin")
SETUP_FILE = DATA_DIR / "admin_setup_code.txt"
_DUMMY_HASH = hash_password("timing-equaliser-1")


def user_out(u: User) -> dict:
    return {
        "id": u.id, "public_id": u.public_id, "role": u.role, "name": u.name, "email": u.email, "phone": u.phone,
        "status": u.status, "status_note": u.status_note, "reg_id": u.reg_id, "specialty": u.specialty,
        "hospital": u.hospital, "profile": u.profile or {}, "availability": u.availability or {},
        "created_at": iso(u.created_at), "verified_at": iso(u.verified_at),
    }


def _unique_public_id(db, role):
    for _ in range(10):
        pid = new_public_id(role)
        if not db.query(User.id).filter(User.public_id == pid).first():
            return pid
    raise HTTPException(500, "Could not allocate an ID.")


def _create(db, request, role, body, *, status="active", reg_id=None, specialty="", hospital="", profile=None):
    problem = password_problem(body.password)
    if problem:
        raise HTTPException(422, problem)
    user = User(role=role, public_id=_unique_public_id(db, role), name=body.name, email=body.email.lower(),
                phone=body.phone, password_hash=hash_password(body.password), status=status,
                reg_id=reg_id, specialty=specialty, hospital=hospital, profile=profile or {})
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email or professional ID already exists.")
    audit.log(db, request, user, f"register.{role}", target=user.public_id)
    return user


def admin_exists(db) -> bool:
    return db.query(User.id).filter(User.role == "admin").first() is not None


def ensure_setup_code(db) -> str | None:
    """Called at start-up. If no admin exists yet, create (or read) the one-time setup code."""
    if admin_exists(db):
        SETUP_FILE.unlink(missing_ok=True)
        return None
    env = os.getenv("MEDSHIELD_SETUP_CODE")
    if env:
        return env
    if SETUP_FILE.exists():
        return SETUP_FILE.read_text().strip()
    code = secrets.token_urlsafe(9)
    SETUP_FILE.write_text(code)
    try:
        os.chmod(SETUP_FILE, 0o600)
    except OSError:
        pass
    return code


@router.get("/setup-status")
def setup_status(db: Session = Depends(get_db)):
    return {"needs_admin_setup": not admin_exists(db)}


@router.post("/admin/setup")
def admin_setup(body: AdminSetup, request: Request, db: Session = Depends(get_db)):
    """One-time creation of the first administrator. Requires the setup code shown in the server console."""
    if admin_exists(db):
        raise HTTPException(409, "An administrator already exists.")
    expected = ensure_setup_code(db)
    if not expected or not secrets.compare_digest(body.setup_code.strip(), expected):
        audit.log(db, request, None, "admin.setup_failed", outcome="denied", detail="wrong setup code")
        raise HTTPException(403, "Setup code is incorrect. It is printed in the server console and saved in data/admin_setup_code.txt.")
    user = _create(db, request, "admin", body, profile={})
    SETUP_FILE.unlink(missing_ok=True)
    return {"token": create_token(user), "user": user_out(user)}


@router.post("/register/patient")
def register_patient(body: PatientRegister, request: Request, db: Session = Depends(get_db)):
    user = _create(db, request, "patient", body, profile={
        "dob": body.dob, "gender": body.gender, "blood_group": body.blood_group,
        "address": body.address, "emergency_contact": body.emergency_contact})
    return {"token": create_token(user), "user": user_out(user)}


@router.post("/register/doctor")
def register_doctor(body: DoctorRegister, request: Request, db: Session = Depends(get_db)):
    # Doctors start as 'pending'. Only an administrator can verify them.
    user = _create(db, request, "doctor", body, status="pending", reg_id=body.license_id,
                   specialty=body.specialty.strip(), hospital=body.hospital,
                   profile={"experience_years": body.experience_years, "languages": body.languages,
                            "bio": body.bio, "fee": body.fee})
    return {"token": create_token(user), "user": user_out(user)}


@router.post("/register/staff")
def register_staff(body: StaffRegister, request: Request, db: Session = Depends(get_db)):
    user = _create(db, request, "staff", body, status="pending", reg_id=body.staff_id, hospital=body.org_name,
                   profile={"org_type": body.org_type, "designation": body.designation})
    return {"token": create_token(user), "user": user_out(user)}


@router.post("/login/{role}")
def login(role: str, body: LoginIn, request: Request, db: Session = Depends(get_db)):
    if role not in ROLES:
        raise HTTPException(404, "Unknown portal.")
    user = db.query(User).filter(User.email == body.email.lower()).first()
    now = utcnow()
    if user and user.locked_until and user.locked_until > now:
        mins = int((user.locked_until - now).total_seconds() // 60) + 1
        audit.log(db, request, user, "login.locked", outcome="denied")
        raise HTTPException(423, f"Too many failed attempts. Try again in {mins} minute(s).")
    if not user or not verify_password(body.password, user.password_hash if user else _DUMMY_HASH):
        if user:
            user.failed_logins += 1
            if user.failed_logins >= MAX_FAILED_LOGINS:
                user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
                user.failed_logins = 0
            db.commit()
            audit.log(db, request, user, "login.failed", outcome="denied", detail=f"{role} portal")
        raise HTTPException(401, "Invalid email or password.")
    if user.role != role:
        # Correct password, wrong door: each portal only accepts its own role.
        audit.log(db, request, user, "login.wrong_portal", outcome="denied", detail=f"{user.role} tried {role} portal")
        raise HTTPException(403, f"This account cannot sign in on the {role} portal.")
    if user.status in ("suspended", "rejected"):
        audit.log(db, request, user, "login.blocked", outcome="denied", detail=user.status)
        msg = "This account has been suspended by an administrator." if user.status == "suspended" else \
            "Your verification was rejected." + (f" Reason: {user.status_note}" if user.status_note else "")
        raise HTTPException(403, msg)
    user.failed_logins = 0
    user.locked_until = None
    user.last_login = now
    db.commit()
    audit.log(db, request, user, "login.success", detail=f"{role} portal")
    return {"token": create_token(user), "user": user_out(user)}


@router.post("/logout")
def logout(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.token_version += 1  # invalidates every token issued so far
    db.commit()
    audit.log(db, request, user, "logout")
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


@router.put("/me")
def update_me(body: ProfileUpdate, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    data = body.model_dump(exclude_none=True)
    if "name" in data:
        user.name = " ".join(data.pop("name").split())
    if "phone" in data:
        user.phone = data.pop("phone")
    if "hospital" in data and user.role in ("doctor",):
        user.hospital = data.pop("hospital")
    data.pop("hospital", None)
    allowed = {"patient": {"dob", "gender", "blood_group", "address", "emergency_contact"},
               "doctor": {"experience_years", "languages", "bio", "fee"},
               "staff": {"designation"}, "admin": set()}[user.role]
    prof = dict(user.profile or {})
    prof.update({k: v for k, v in data.items() if k in allowed})
    user.profile = prof
    db.commit()
    audit.log(db, request, user, "profile.update")
    return user_out(user)


@router.post("/password")
def change_password(body: PasswordChange, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        audit.log(db, request, user, "password.change_failed", outcome="denied")
        raise HTTPException(403, "Current password is incorrect.")
    problem = password_problem(body.new_password)
    if problem:
        raise HTTPException(422, problem)
    user.password_hash = hash_password(body.new_password)
    user.token_version += 1
    db.commit()
    audit.log(db, request, user, "password.change")
    return {"ok": True, "token": create_token(user)}
