import logging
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
# Inga namma Localhost and Vercel URL rendu-vayum allow pandrom.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173", 
        "http://127.0.0.1:5173",
        "https://ai-customer-support-sandy.vercel.app"  # <-- Unga Vercel URL
    ], 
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