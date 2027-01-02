from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import db
from .routers import (auth, dashboard, insights, jobs, resumes, screening,
                      search, shortlisting)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.users.create_index("email", unique=True)
    yield


app = FastAPI(title="HireXpert API", lifespan=lifespan,
              swagger_ui_parameters={"tryItOutEnabled": True})
app.add_middleware(CORSMiddleware,
                   allow_origins=["http://localhost:5173", "http://localhost:3000"],
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router)
app.include_router(jobs.router)
app.include_router(resumes.router)
app.include_router(screening.router)
app.include_router(shortlisting.router)
app.include_router(dashboard.router)
app.include_router(search.router)
app.include_router(insights.router)
