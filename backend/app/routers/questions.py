# Epic 10: AI Interview Question Generator (template based)
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..database import db
from ..security import require_roles
from .screening import parse_resume
from .shortlisting import get_application

router = APIRouter(prefix="/questions", tags=["Interview Questions"])
staff = require_roles("recruiter", "admin")


class QuestionSet(BaseModel):
    questions: list[str] = Field(min_length=1, max_length=30)


@router.post("/{application_id}/generate")
def generate(application_id: str, user: dict = Depends(staff)):
    item, job = get_application(application_id, user)
    resume = db.resumes.find_one({"candidate_id": item["candidate_id"]})
    found = parse_resume(resume["text"], job["skills"])["skills"]
    questions = [f"Tell us why you are interested in the {job['title']} role."]
    for skill in job["skills"]:
        if skill.strip().lower() in found:
            questions.append(f"Describe a project where you used {skill}. What was your part?")
            questions.append(f"What problem did you face with {skill}, and how did you solve it?")
        else:
            questions.append(f"This role needs {skill}. What do you know about it, "
                             "and how would you learn it?")
    return {"questions": questions, "saved": False}


@router.put("/{application_id}")
def save(application_id: str, body: QuestionSet, user: dict = Depends(staff)):
    item, _ = get_application(application_id, user)
    db.applications.update_one({"_id": item["_id"]}, {"$set": {"questions": body.questions}})
    return {"questions": body.questions, "saved": True}


@router.get("/{application_id}")
def view(application_id: str, user: dict = Depends(staff)):
    item, _ = get_application(application_id, user)
    if "questions" not in item:
        raise HTTPException(404, "No saved questions yet")
    return {"questions": item["questions"]}
