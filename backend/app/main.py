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
# Inga namma Ellaa domains-ayum allow pandrom (Testing-ku).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # <-- Ellaa domains-ayum allow pannum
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