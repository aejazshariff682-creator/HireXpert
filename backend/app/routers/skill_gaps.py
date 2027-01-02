# Epic 09: Skill Gap Recommendations
from urllib.parse import quote_plus

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException

from ..database import db
from ..security import require_roles
from .jobs import find_job
from .screening import parse_resume

router = APIRouter(prefix="/recommendations", tags=["Skill Gap Recommendations"])


@router.get("/{application_id}")
def recommendations(application_id: str, user: dict = Depends(require_roles("candidate"))):
    item = (db.applications.find_one({"_id": ObjectId(application_id)})
            if ObjectId.is_valid(application_id) else None)
    if not item or item["candidate_id"] != str(user["_id"]):
        raise HTTPException(404, "Application not found")
    job = find_job(item["job_id"])
    resume = db.resumes.find_one({"candidate_id": item["candidate_id"]})
    found = parse_resume(resume["text"], job["skills"])["skills"]
    missing = [s for s in job["skills"] if s.strip().lower() not in found]
    courses = [{"skill": s,
                "course_search": f"https://www.coursera.org/search?query={quote_plus(s)}",
                "suggestion": f"Learn {s}, build a small project and add it to your resume."}
               for s in missing]
    return {"job": job["title"], "missing_skills": missing, "recommendations": courses}
