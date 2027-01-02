# Epic 08: Explainable Match Insights
from fastapi import APIRouter, Depends

from ..database import db
from ..security import require_roles
from .screening import score_resume
from .shortlisting import get_application

router = APIRouter(prefix="/insights", tags=["Explainable Match Insights"])
staff = require_roles("recruiter", "admin")


@router.get("/{application_id}")
def match_insights(application_id: str, user: dict = Depends(staff)):
    item, job = get_application(application_id, user)
    resume = db.resumes.find_one({"candidate_id": item["candidate_id"]})
    result = score_resume(resume["text"], job)
    required = sorted({s.strip().lower() for s in job["skills"]})
    found = result["parsed"]["skills"]
    matched = [s for s in required if s in found]
    missing = [s for s in required if s not in found]
    skill_points = round(70 * len(matched) / len(required), 1)
    text_points = round(result["score"] - skill_points, 1)
    reason = (f"{len(matched)} of {len(required)} required skills found "
              f"({skill_points} of 70 points). Resume wording similarity to the job "
              f"added {text_points} of 30 points.")
    return {"job": job["title"], "score": result["score"],
            "required_skills": required, "resume_skills": found,
            "matched_skills": matched, "missing_skills": missing,
            "breakdown": {"skill_points": skill_points, "text_points": text_points},
            "reason": reason}
