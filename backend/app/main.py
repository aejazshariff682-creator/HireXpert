from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import db
from .routers import auth, jobs


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.users.create_index("email", unique=True)
    yield


app = FastAPI(title="HireXpert API", lifespan=lifespan)
# Allow the React dev server to call this API
app.add_middleware(CORSMiddleware,
                   allow_origins=["http://localhost:5173", "http://localhost:3000"],
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router)
app.include_router(jobs.router)
