from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import db
from .routers import (auth, chatbot, dashboard, insights, interviews, jobs,
                      questions, resumes, screening, search, shortlisting, skill_gaps)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.users.create_index("email", unique=True)
    db.slots.create_index("application_id", unique=True, sparse=True)
    yield


app = FastAPI(title="HireXpert API", lifespan=lifespan,
              swagger_ui_parameters={"tryItOutEnabled": True})
app.add_middleware(CORSMiddleware,
                   allow_origins=["http://localhost:5173", "http://localhost:3000"],
                   allow_methods=["*"], allow_headers=["*"])
for module in (auth, jobs, resumes, screening, shortlisting, dashboard, search,
               insights, skill_gaps, questions, chatbot, interviews):
    app.include_router(module.router)
