# Epic 06: Dashboard & Reports
import csv
import io
from collections import Counter

from bson import ObjectId
from fastapi import APIRouter, Depends, Response

from ..database import db
from ..security import require_roles

router = APIRouter(prefix="/dashboard", tags=["Dashboard & Reports"])
staff = require_roles("recruiter", "admin")


def my_jobs(user: dict) -> dict:
    """Admin sees all jobs, a recruiter only their own."""
    query = {} if user["role"] == "admin" else {"created_by": str(user["_id"])}
    return {str(j["_id"]): j for j in db.jobs.find(query)}


def my_applications(jobs: dict) -> list:
    return list(db.applications.find({"job_id": {"$in": list(jobs)}}))


@router.get("/summary")
def summary(user: dict = Depends(staff)):
    jobs = my_jobs(user)
    apps = my_applications(jobs)
    return {"total_jobs": len(jobs),
            "open_jobs": sum(j["status"] == "open" for j in jobs.values()),
            "total_applications": len(apps),
            "unique_applicants": len({a["candidate_id"] for a in apps})}


@router.get("/charts")
def charts(user: dict = Depends(staff)):
    jobs = my_jobs(user)
    apps = my_applications(jobs)
    status = Counter(a["status"] for a in apps)
    per_job = Counter(a["job_id"] for a in apps)
    return {"hiring_status": {s: status[s] for s in ("applied", "shortlisted", "rejected")},
            "applications_per_job": [{"job_id": i, "title": j["title"], "count": per_job[i]}
                                     for i, j in jobs.items()]}


def safe(value) -> str:
    """Stops spreadsheet programs from running text as a formula."""
    text = str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


@router.get("/report")
def export_report(user: dict = Depends(staff)):
    jobs = my_jobs(user)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Job", "Candidate", "Email", "Score", "Status"])
    for a in my_applications(jobs):
        person = db.users.find_one({"_id": ObjectId(a["candidate_id"])})
        writer.writerow([safe(x) for x in (jobs[a["job_id"]]["title"], person["name"],
                                           person["email"], a.get("score", "not screened"),
                                           a["status"])])
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="hiring_report.csv"'})
