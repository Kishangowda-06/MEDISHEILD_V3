"""Doctor search, availability and appointments."""
from datetime import date as date_cls, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import audit
from ..config import TZ_OFFSET_MIN
from ..database import get_db
from ..deps import require
from ..models import Appointment, User, iso, utcnow
from ..schemas import AppointmentStatus, AvailabilityIn, BookIn

router = APIRouter(prefix="/api", tags=["care"])
ACTIVE = ("booked", "confirmed")


def doctor_card(d: User) -> dict:
    p = d.profile or {}
    return {"id": d.public_id, "name": d.name, "license_id": d.reg_id, "specialty": d.specialty,
            "hospital": d.hospital, "experience_years": p.get("experience_years", 0),
            "languages": p.get("languages", ""), "bio": p.get("bio", ""), "fee": p.get("fee", 0),
            "has_availability": bool((d.availability or {}).get("windows"))}


def _verified_doctor(db, public_id: str) -> User:
    d = db.query(User).filter(User.public_id == public_id.upper(), User.role == "doctor", User.status == "active").first()
    if not d:
        raise HTTPException(404, "Doctor not found or not verified.")
    return d


def local_now() -> datetime:
    return utcnow() + timedelta(minutes=TZ_OFFSET_MIN)


def _to_min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _slots(doctor: User, day: date_cls) -> list[str]:
    av = doctor.availability or {}
    step = int(av.get("slot_minutes", 20))
    out = []
    for w in av.get("windows", []):
        if w["day"] != day.weekday():
            continue
        t, end = _to_min(w["start"]), _to_min(w["end"])
        while t + step <= end:
            out.append(f"{t // 60:02d}:{t % 60:02d}")
            t += step
    return sorted(set(out))


def _parse_day(s: str) -> date_cls:
    try:
        return date_cls.fromisoformat(s)
    except ValueError:
        raise HTTPException(422, "Invalid date.")


@router.get("/doctors")
def search_doctors(q: str = Query("", max_length=80), specialty: str = Query("", max_length=80),
                   user: User = Depends(require("patient")), db: Session = Depends(get_db)):
    """Only admin-verified doctors are ever listed. Search by name, MedShield doctor ID or licence ID."""
    query = db.query(User).filter(User.role == "doctor", User.status == "active")
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(or_(User.name.ilike(like), User.public_id.ilike(like), User.reg_id.ilike(like)))
    if specialty.strip():
        query = query.filter(User.specialty.ilike(f"%{specialty.strip()}%"))
    return [doctor_card(d) for d in query.order_by(User.name).limit(60).all()]


@router.get("/doctors/specialties")
def specialties(user: User = Depends(require("patient")), db: Session = Depends(get_db)):
    rows = db.query(User.specialty).filter(User.role == "doctor", User.status == "active").distinct().all()
    return sorted({r[0] for r in rows if r[0]})


@router.get("/doctors/{public_id}")
def doctor_detail(public_id: str, user: User = Depends(require("patient")), db: Session = Depends(get_db)):
    return doctor_card(_verified_doctor(db, public_id))


@router.get("/doctors/{public_id}/slots")
def doctor_slots(public_id: str, date: str, user: User = Depends(require("patient")), db: Session = Depends(get_db)):
    doc = _verified_doctor(db, public_id)
    day = _parse_day(date)
    now = local_now()
    taken = {a.time for a in db.query(Appointment).filter(Appointment.doctor_id == doc.id, Appointment.date == date,
                                                         Appointment.status.in_(ACTIVE)).all()}
    result = []
    for t in _slots(doc, day):
        past = day < now.date() or (day == now.date() and _to_min(t) <= now.hour * 60 + now.minute)
        result.append({"time": t, "available": t not in taken and not past})
    return result


@router.put("/me/availability")
def set_availability(body: AvailabilityIn, request: Request, user: User = Depends(require("doctor")),
                     db: Session = Depends(get_db)):
    for w in body.windows:
        if _to_min(w.end) <= _to_min(w.start):
            raise HTTPException(422, "Each window must end after it starts.")
    by_day = {}
    for w in body.windows:
        by_day.setdefault(w.day, []).append((_to_min(w.start), _to_min(w.end)))
    for spans in by_day.values():
        spans.sort()
        for a, b in zip(spans, spans[1:]):
            if b[0] < a[1]:
                raise HTTPException(422, "Availability windows on the same day must not overlap.")
    user.availability = {"slot_minutes": body.slot_minutes, "windows": [w.model_dump() for w in body.windows]}
    db.commit()
    audit.log(db, request, user, "availability.update")
    return user.availability


def appt_out(a: Appointment, patient: User, doctor: User, viewer_role: str) -> dict:
    out = {"id": a.id, "date": a.date, "time": a.time, "reason": a.reason, "status": a.status, "note": a.note,
           "created_at": iso(a.created_at),
           "doctor": {"id": doctor.public_id, "name": doctor.name, "specialty": doctor.specialty, "hospital": doctor.hospital}}
    if viewer_role == "doctor":
        out["patient"] = {"id": patient.public_id, "name": patient.name}
    return out


@router.post("/appointments")
def book(body: BookIn, request: Request, user: User = Depends(require("patient")), db: Session = Depends(get_db)):
    doc = _verified_doctor(db, body.doctor_id)
    day = _parse_day(body.date)
    now = local_now()
    if day < now.date() or (day == now.date() and _to_min(body.time) <= now.hour * 60 + now.minute):
        raise HTTPException(422, "That time has already passed.")
    if day > now.date() + timedelta(days=90):
        raise HTTPException(422, "You can book up to 90 days ahead.")
    if body.time not in _slots(doc, day):
        raise HTTPException(422, "The doctor does not offer that slot.")
    clash_doc = db.query(Appointment).filter(Appointment.doctor_id == doc.id, Appointment.date == body.date,
                                             Appointment.time == body.time, Appointment.status.in_(ACTIVE)).first()
    if clash_doc:
        raise HTTPException(409, "That slot was just taken. Please choose another time.")
    clash_me = db.query(Appointment).filter(Appointment.patient_id == user.id, Appointment.date == body.date,
                                            Appointment.time == body.time, Appointment.status.in_(ACTIVE)).first()
    if clash_me:
        raise HTTPException(409, "You already have an appointment at that time.")
    a = Appointment(patient_id=user.id, doctor_id=doc.id, date=body.date, time=body.time, reason=body.reason.strip())
    db.add(a)
    db.commit()
    audit.log(db, request, user, "appointment.book", target=f"appt:{a.id}", detail=f"{doc.public_id} {a.date} {a.time}")
    return appt_out(a, user, doc, "patient")


@router.get("/appointments")
def my_appointments(user: User = Depends(require("patient", "doctor")), db: Session = Depends(get_db)):
    col = Appointment.patient_id if user.role == "patient" else Appointment.doctor_id
    rows = db.query(Appointment).filter(col == user.id).order_by(Appointment.date.desc(), Appointment.time.desc()).limit(300).all()
    ids = {r.patient_id for r in rows} | {r.doctor_id for r in rows}
    users = {u.id: u for u in db.query(User).filter(User.id.in_(ids)).all()} if ids else {}
    return [appt_out(a, users[a.patient_id], users[a.doctor_id], user.role) for a in rows]


def _own_appt(db, user, appt_id) -> Appointment:
    a = db.get(Appointment, appt_id)
    mine = a and ((user.role == "patient" and a.patient_id == user.id) or (user.role == "doctor" and a.doctor_id == user.id))
    if not mine:
        raise HTTPException(404, "Appointment not found.")
    return a


@router.post("/appointments/{appt_id}/cancel")
def cancel(appt_id: int, request: Request, user: User = Depends(require("patient", "doctor")), db: Session = Depends(get_db)):
    a = _own_appt(db, user, appt_id)
    if a.status not in ACTIVE:
        raise HTTPException(409, f"A {a.status} appointment cannot be cancelled.")
    a.status = "cancelled"
    a.note = "Cancelled by " + user.role
    db.commit()
    audit.log(db, request, user, "appointment.cancel", target=f"appt:{a.id}")
    return {"ok": True, "status": a.status}


@router.post("/appointments/{appt_id}/status")
def set_status(appt_id: int, body: AppointmentStatus, request: Request, user: User = Depends(require("doctor")),
               db: Session = Depends(get_db)):
    a = _own_appt(db, user, appt_id)
    allowed = {"booked": {"confirmed", "declined", "completed"}, "confirmed": {"completed", "declined"}}
    if body.status not in allowed.get(a.status, set()):
        raise HTTPException(409, f"Cannot change a {a.status} appointment to {body.status}.")
    a.status = body.status
    a.note = body.note.strip()
    db.commit()
    audit.log(db, request, user, f"appointment.{body.status}", target=f"appt:{a.id}")
    return {"ok": True, "status": a.status}
