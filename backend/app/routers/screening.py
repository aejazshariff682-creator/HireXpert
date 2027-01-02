# Epic 04: AI Screening
import re

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ..database import db
from ..security import require_roles
from .jobs import find_job

router = APIRouter(prefix="/screening", tags=["AI Screening"])
staff = require_roles("recruiter", "admin")

SKILLS = ["python", "java", "javascript", "react", "node.js", "fastapi", "django",
          "mongodb", "sql", "mysql", "html", "css", "git", "docker", "aws", "excel",
          "machine learning", "nlp", "c++", "spring boot"]
DEGREES = ["b.e", "b.tech", "bca", "mca", "m.tech", "b.sc", "m.sc", "mba", "diploma",
           "bachelor", "master"]


def has_term(term: str, text: str) -> bool:
    return re.search(rf"(?<![a-z0-9]){re.escape(term.lower())}(?![a-z0-9+#])",
                     text.lower()) is not None


def parse_resume(text: str, extra_skills: list[str]) -> dict:
    known = set(SKILLS) | {s.strip().lower() for s in extra_skills}
    years = [float(y) for y in re.findall(r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)",
                                          text.lower())]
    return {"skills": sorted(s for s in known if has_term(s, text)),
            "education": [d for d in DEGREES if has_term(d, text)],
            "experience_years": max([y for y in years if y <= 40], default=0)}


def score_resume(text: str, job: dict) -> dict:
    parsed = parse_resume(text, job["skills"])
    wanted = {s.strip().lower() for s in job["skills"]}
    skill_match = len(wanted & set(parsed["skills"])) / len(wanted)
    job_text = " ".join([job["title"], job["description"], job.get("requirements", ""),
                         *job["skills"]])
    vectors = TfidfVectorizer(stop_words="english").fit_transform([job_text, text])
    similarity = float(cosine_similarity(vectors[0], vectors[1])[0][0])
    return {"score": round(70 * skill_match + 30 * similarity, 1), "parsed": parsed}


def owned_job(job_id: str, user: dict) -> dict:
    job = find_job(job_id)
    if user["role"] != "admin" and job["created_by"] != str(user["_id"]):
        raise HTTPException(403, "You can only manage your own jobs")
    return job


@router.post("/{job_id}/run")
def run_screening(job_id: str, user: dict = Depends(staff)):
    job = owned_job(job_id, user)
    count = 0
    for item in db.applications.find({"job_id": job_id}):
        resume = db.resumes.find_one({"candidate_id": item["candidate_id"]})
        db.applications.update_one({"_id": item["_id"]},
                                   {"$set": score_resume(resume["text"], job)})
        count += 1
    return {"screened": count}


@router.get("/{job_id}/ranking")
def ranking(job_id: str, user: dict = Depends(staff)):
    owned_job(job_id, user)
    result = []
    for a in db.applications.find({"job_id": job_id, "score": {"$exists": True}}).sort("score", -1):
        person = db.users.find_one({"_id": ObjectId(a["candidate_id"])})
        result.append({"rank": len(result) + 1, "application_id": str(a["_id"]),
                       "name": person["name"], "email": person["email"],
                       "score": a["score"], "status": a["status"], **a["parsed"]})
    return result
