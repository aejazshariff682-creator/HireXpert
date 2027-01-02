# Epic 07: Search & Filter
import re
from typing import Literal

from bson import ObjectId
from fastapi import APIRouter, Depends

from ..database import db
from ..security import current_user, require_roles
from .dashboard import my_applications, my_jobs
from .screening import parse_resume

router = APIRouter(prefix="/search", tags=["Search & Filter"])
staff = require_roles("recruiter", "admin")


@router.get("/jobs")
def search_jobs(keyword: str = "", skill: str = "", location: str = "",
                _: dict = Depends(current_user)):
    result = []
    for job in db.jobs.find({"status": "open"}):
        if keyword.lower() not in f"{job['title']} {job['description']}".lower():
            continue
        if skill and skill.strip().lower() not in [s.strip().lower() for s in job["skills"]]:
            continue
        if location.lower() not in job.get("location", "").lower():
            continue
        job["id"] = str(job.pop("_id"))
        result.append(job)
    return result


@router.get("/candidates")
def search_candidates(name: str = "", skill: str = "", min_experience: float = 0,
                      status: Literal["applied", "shortlisted", "rejected"] | None = None,
                      sort_by: Literal["score", "date"] = "score",
                      user: dict = Depends(staff)):
    jobs = my_jobs(user)
    result = []
    for a in my_applications(jobs):
        person = db.users.find_one({"_id": ObjectId(a["candidate_id"])})
        resume = db.resumes.find_one({"candidate_id": a["candidate_id"]})
        parsed = parse_resume(resume["text"], [skill] if skill else [])
        if name and not re.search(re.escape(name), person["name"], re.IGNORECASE):
            continue
        if skill and skill.strip().lower() not in parsed["skills"]:
            continue
        if parsed["experience_years"] < min_experience or (status and a["status"] != status):
            continue
        result.append({"application_id": str(a["_id"]), "name": person["name"],
                       "email": person["email"], "job": jobs[a["job_id"]]["title"],
                       "score": a.get("score"), "status": a["status"],
                       "applied_on": a["_id"].generation_time.isoformat(), **parsed})
    key = "score" if sort_by == "score" else "applied_on"
    # highest score or newest first; unscreened applications go last
    result.sort(key=lambda r: r[key] if r[key] is not None else -1, reverse=True)
    return result
