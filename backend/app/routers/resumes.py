# Epic 03: Resume Management
import io
from datetime import datetime, timezone

from bson import Binary, ObjectId
from docx import Document
from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile
from pydantic import BaseModel
from pypdf import PdfReader

from ..database import db
from ..security import require_roles
from .jobs import find_job

router = APIRouter(prefix="/resumes", tags=["Resume Management"])
candidate = require_roles("candidate")
staff = require_roles("recruiter", "admin")
MAX_SIZE = 2 * 1024 * 1024  # 2 MB


class Profile(BaseModel):
    phone: str = ""
    location: str = ""
    summary: str = ""


def extract_text(name: str, data: bytes) -> str:
    try:
        if name.endswith(".pdf") and data.startswith(b"%PDF"):
            return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
        if name.endswith(".docx"):
            doc = Document(io.BytesIO(data))
            lines = [p.text for p in doc.paragraphs]
            lines += [c.text for t in doc.tables for r in t.rows for c in r.cells]
            return "\n".join(lines)
    except Exception:
        raise HTTPException(400, "The file is damaged or protected")
    raise HTTPException(400, "Only PDF or DOCX files are allowed")


@router.post("/upload", status_code=201)
def upload_resume(file: UploadFile, user: dict = Depends(candidate)):
    data = file.file.read(MAX_SIZE + 1)
    if len(data) > MAX_SIZE:
        raise HTTPException(413, "File must be 2 MB or smaller")
    text = extract_text(file.filename.lower(), data).strip()
    if not text:
        raise HTTPException(400, "No text found. Scanned images are not supported")
    db.resumes.update_one(
        {"candidate_id": str(user["_id"])},
        {"$set": {"filename": file.filename, "file": Binary(data), "text": text,
                  "uploaded_at": datetime.now(timezone.utc)}},
        upsert=True)
    return {"message": "Resume uploaded", "filename": file.filename}


@router.put("/profile")
def save_profile(body: Profile, user: dict = Depends(candidate)):
    db.users.update_one({"_id": user["_id"]}, {"$set": {"profile": body.model_dump()}})
    return body


@router.get("/me")
def my_resume(user: dict = Depends(candidate)):
    resume = db.resumes.find_one({"candidate_id": str(user["_id"])})
    return {"name": user["name"], "email": user["email"],
            "profile": user.get("profile", {}),
            "resume": resume["filename"] if resume else None}


@router.post("/apply/{job_id}", status_code=201)
def apply(job_id: str, user: dict = Depends(candidate)):
    job = find_job(job_id)
    if job["status"] != "open":
        raise HTTPException(400, "This job is closed")
    uid = str(user["_id"])
    if not db.resumes.find_one({"candidate_id": uid}):
        raise HTTPException(400, "Upload your resume first")
    if db.applications.find_one({"job_id": job_id, "candidate_id": uid}):
        raise HTTPException(409, "You have already applied")
    result = db.applications.insert_one(
        {"job_id": job_id, "candidate_id": uid, "status": "applied", "notes": []})
    return {"application_id": str(result.inserted_id), "status": "applied"}


@router.get("/applications")
def my_applications(user: dict = Depends(candidate)):
    return [{"application_id": str(a["_id"]), "job_id": a["job_id"], "status": a["status"]}
            for a in db.applications.find({"candidate_id": str(user["_id"])})]


@router.get("/file/{application_id}")
def download_resume(application_id: str, user: dict = Depends(staff)):
    app_doc = (db.applications.find_one({"_id": ObjectId(application_id)})
               if ObjectId.is_valid(application_id) else None)
    if not app_doc:
        raise HTTPException(404, "Application not found")
    job = find_job(app_doc["job_id"])
    if user["role"] != "admin" and job["created_by"] != str(user["_id"]):
        raise HTTPException(403, "Not your job")
    resume = db.resumes.find_one({"candidate_id": app_doc["candidate_id"]})
    ext = resume["filename"].rsplit(".", 1)[-1].lower()
    return Response(bytes(resume["file"]), media_type="application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="resume.{ext}"'})
