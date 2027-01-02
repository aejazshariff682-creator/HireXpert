from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import db
from .routers import auth, jobs, resumes, screening, shortlisting


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.users.create_index("email", unique=True)
    yield


app = FastAPI(title="HireXpert API", lifespan=lifespan)
app.add_middleware(CORSMiddleware,
                   allow_origins=["http://localhost:5173", "http://localhost:3000"],
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router)
app.include_router(jobs.router)
app.include_router(resumes.router)
app.include_router(screening.router)
app.include_router(shortlisting.router)