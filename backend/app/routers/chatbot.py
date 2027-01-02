# Epic 11: Recruitment Chatbot
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ..database import db
from ..security import current_user, require_roles

router = APIRouter(prefix="/chatbot", tags=["Recruitment Chatbot"])

FAQS = [
    ("How do I apply for a job?", "Upload your resume, then apply to an open job."),
    ("Which resume file formats are accepted?", "PDF or DOCX files up to 2 MB."),
    ("How are candidates screened?",
     "Resumes are compared with the job skills and description. A recruiter decides."),
    ("How will I know the result?", "Check your application status."),
    ("How do I book an interview?", "Once shortlisted, choose one of the open slots."),
]


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=300)


class Faq(Question):
    answer: str = Field(min_length=2, max_length=1000)


def all_faqs() -> list:
    return FAQS + [(f["question"], f["answer"]) for f in db.faqs.find()]


@router.get("/faqs")
def list_faqs(_: dict = Depends(current_user)):
    return [{"question": q, "answer": a} for q, a in all_faqs()]


@router.post("/faqs", status_code=201)
def add_faq(body: Faq, _: dict = Depends(require_roles("admin"))):
    db.faqs.insert_one(body.model_dump())
    return body


@router.post("/ask")
def ask(body: Question, user: dict = Depends(current_user)):
    text = body.question.lower()
    if "status" in text and user["role"] == "candidate":
        apps = list(db.applications.find({"candidate_id": str(user["_id"])}))
        if not apps:
            return {"answer": "You have not applied to any job yet."}
        titles = {str(j["_id"]): j["title"] for j in db.jobs.find()}
        return {"answer": "; ".join(f"{titles[a['job_id']]}: {a['status']}" for a in apps)}
    faqs = all_faqs()
    vectors = TfidfVectorizer().fit_transform([q for q, _ in faqs] + [text])
    scores = cosine_similarity(vectors[-1], vectors[:-1])[0]
    best = int(scores.argmax())
    if scores[best] < 0.25:
        return {"answer": "Sorry, I don't know that yet. Please contact the recruiter."}
    return {"answer": faqs[best][1]}
