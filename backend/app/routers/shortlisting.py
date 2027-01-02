# Epic 05: Shortlisting
import os
import smtplib
from email.message import EmailMessage
from typing import Literal

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..database import db
from ..security import require_roles
from .screening import owned_job

router = APIRouter(prefix="/shortlisting", tags=["Shortlisting"])
staff = require_roles("recruiter", "admin")


class Note(BaseModel):
    note: str = Field(min_length=1, max_length=500)


class Decision(BaseModel):
    status: Literal["shortlisted", "rejected"]


def get_application(application_id: str, user: dict):
    item = (db.applications.find_one({"_id": ObjectId(application_id)})
            if ObjectId.is_valid(application_id) else None)
    if not item:
        raise HTTPException(404, "Application not found")
    return item, owned_job(item["job_id"], user)


def send_email(to: str, subject: str, body: str) -> bool:
    if not os.getenv("SMTP_HOST"):
        return False
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = os.getenv("SMTP_USER"), to, subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(os.getenv("SMTP_HOST"), int(os.getenv("SMTP_PORT", 587)), timeout=10) as s:
            s.starttls()
            s.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD"))
            s.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException):
        return False


@router.get("/{application_id}")
def review(application_id: str, user: dict = Depends(staff)):
    item, job = get_application(application_id, user)
    person = db.users.find_one({"_id": ObjectId(item["candidate_id"])})
    return {"job": job["title"], "name": person["name"], "email": person["email"],
            "profile": person.get("profile", {}), "score": item.get("score"),
            "status": item["status"], "notes": item["notes"]}


@router.post("/{application_id}/notes")
def add_note(application_id: str, body: Note, user: dict = Depends(staff)):
    item, _ = get_application(application_id, user)
    db.applications.update_one({"_id": item["_id"]}, {"$push": {"notes": body.note}})
    return {"message": "Note added"}


@router.patch("/{application_id}/decision")
def decide(application_id: str, body: Decision, user: dict = Depends(staff)):
    item, job = get_application(application_id, user)
    db.applications.update_one({"_id": item["_id"]}, {"$set": {"status": body.status}})
    person = db.users.find_one({"_id": ObjectId(item["candidate_id"])})
    sent = send_email(person["email"], f"Your application for {job['title']}",
                      f"Hello {person['name']},\n\nYour application status: {body.status}.")
    return {"status": body.status, "email_sent": sent}
