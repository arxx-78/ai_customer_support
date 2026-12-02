from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List
from app.database.connection import get_db
from app.database.models import Billing, Customer
from app.database.schemas import BillingResponse
from app.services.authentication import get_current_user

router = APIRouter(prefix="/api/billing", tags=["Billing"])

@router.get("", response_model=List[BillingResponse])
def get_billing(current_user: Customer = Depends(get_current_user), db: Session = Depends(get_db)):
    """Get current and past billing details for the logged-in user."""
    billings = db.query(Billing).filter(Billing.customer_id == current_user.customer_id).all()
    return billings