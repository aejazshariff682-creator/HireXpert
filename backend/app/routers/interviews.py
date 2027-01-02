# Epic 12: Interview Scheduling
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pydantic import AwareDatetime, BaseModel
from pymongo.errors import DuplicateKeyError

from ..database import db
from ..security import require_roles
from .screening import owned_job
from .shortlisting import send_email

router = APIRouter(prefix="/interviews", tags=["Interview Scheduling"])
staff = require_roles("recruiter", "admin")
candidate = require_roles("candidate")


class Slot(BaseModel):
    start: AwareDatetime
    meeting_link: str = ""


def out(slot: dict) -> dict:
    slot["id"] = str(slot.pop("_id"))
    return slot


def is_future(start: str) -> bool:
    return datetime.fromisoformat(start) > datetime.now(timezone.utc)


def shortlisted(application_id: str, user: dict) -> dict:
    item = (db.applications.find_one({"_id": ObjectId(application_id)})
            if ObjectId.is_valid(application_id) else None)
    if not item or item["candidate_id"] != str(user["_id"]):
        raise HTTPException(404, "Application not found")
    if item["status"] != "shortlisted":
        raise HTTPException(403, "Only shortlisted candidates can book")
    return item


@router.post("/slots/{job_id}", status_code=201)
def create_slot(job_id: str, body: Slot, user: dict = Depends(staff)):
    owned_job(job_id, user)
    start = body.start.isoformat()
    if not is_future(start):
        raise HTTPException(400, "Choose a future time")
    if db.slots.find_one({"job_id": job_id, "start": start}):
        raise HTTPException(409, "This slot already exists")
    slot = {"job_id": job_id, "start": start, "meeting_link": body.meeting_link}
    db.slots.insert_one(slot)
    return out(slot)


@router.get("/slots/{job_id}")
def job_slots(job_id: str, user: dict = Depends(staff)):
    owned_job(job_id, user)
    return [out(s) for s in db.slots.find({"job_id": job_id})]


@router.get("/available/{application_id}")
def available(application_id: str, user: dict = Depends(candidate)):
    item = shortlisted(application_id, user)
    return [{"id": str(s["_id"]), "start": s["start"]}
            for s in db.slots.find({"job_id": item["job_id"], "application_id": None})
            if is_future(s["start"])]


@router.post("/book/{application_id}/{slot_id}")
def book(application_id: str, slot_id: str, user: dict = Depends(candidate)):
    item = shortlisted(application_id, user)
    slot = (db.slots.find_one({"_id": ObjectId(slot_id), "job_id": item["job_id"]})
            if ObjectId.is_valid(slot_id) else None)
    if not slot or not is_future(slot["start"]):
        raise HTTPException(404, "Slot not available")
    if db.slots.find_one({"application_id": application_id}):
        raise HTTPException(409, "You already have an interview")
    try:
        result = db.slots.update_one({"_id": slot["_id"], "application_id": None},
                                     {"$set": {"application_id": application_id}})
    except DuplicateKeyError:
        raise HTTPException(409, "You already have an interview")
    if not result.modified_count:
        raise HTTPException(409, "Slot already taken")
    sent = send_email(user["email"], "Interview confirmation",
                      f"Your interview is at {slot['start']}. {slot['meeting_link']}")
    return {"message": "Interview booked", "start": slot["start"],
            "meeting_link": slot["meeting_link"], "email_sent": sent}
