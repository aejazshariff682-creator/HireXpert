from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException

from ..database import db
from ..schemas import JobCreate, JobUpdate
from ..security import current_user, require_roles

router = APIRouter(prefix="/jobs", tags=["Job Management"])
staff = require_roles("recruiter", "admin")


def serialize(job: dict) -> dict:
    job["id"] = str(job.pop("_id"))
    return job


def find_job(job_id: str) -> dict:
    job = db.jobs.find_one({"_id": ObjectId(job_id)}) if ObjectId.is_valid(job_id) else None
    if not job:
        raise HTTPException(404, "Job not found")
    return job


@router.post("", status_code=201)
def create_job(body: JobCreate, user: dict = Depends(staff)):
    job = body.model_dump() | {"status": "open", "created_by": str(user["_id"])}
    db.jobs.insert_one(job)
    return serialize(job)


@router.get("")
def list_jobs(_: dict = Depends(current_user)):
    return [serialize(j) for j in db.jobs.find({"status": "open"})]


@router.get("/{job_id}")
def get_job(job_id: str, _: dict = Depends(current_user)):
    return serialize(find_job(job_id))


@router.patch("/{job_id}")
def update_job(job_id: str, body: JobUpdate, user: dict = Depends(staff)):
    job = find_job(job_id)
    if user["role"] != "admin" and job["created_by"] != str(user["_id"]):
        raise HTTPException(403, "You can only edit your own jobs")
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if changes:
        db.jobs.update_one({"_id": job["_id"]}, {"$set": changes})
    return serialize(job | changes)
