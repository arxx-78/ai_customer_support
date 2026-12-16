import logging
import os
logging.basicConfig(level=logging.INFO)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database.connection import engine, Base
from app.api import auth, customers, billing, invoices, payments, tickets, chat

# Database Tables Create Pandrom
Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.APP_NAME)

# --- CORS CONFIGURATION ---
origins = [
    "http://localhost:5173",   # Local Vite frontend
    "http://127.0.0.1:5173",
    "http://localhost:4173",   # Local Vite preview
    "http://127.0.0.1:4173",
]
extra_origin = os.getenv("FRONTEND_URL")
if extra_origin:
    origins.append(extra_origin.rstrip("/"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(auth.router)
app.include_router(customers.router)
app.include_router(billing.router)
app.include_router(invoices.router)
app.include_router(payments.router)
app.include_router(tickets.router)
app.include_router(chat.router)

@app.get("/")
def root(): 
    return {"message": f"Welcome to {settings.APP_NAME} API!"}