from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List
from app.database.connection import get_db
from app.database.models import Payment, Customer
from app.database.schemas import PaymentResponse
from app.services.authentication import get_current_user

router = APIRouter(prefix="/api/payments", tags=["Payments"])

@router.get("", response_model=List[PaymentResponse])
def get_payments(current_user: Customer = Depends(get_current_user), db: Session = Depends(get_db)):
    """Get all payment history for the logged-in user."""
    payments = db.query(Payment).filter(Payment.customer_id == current_user.customer_id).all()
    return payments