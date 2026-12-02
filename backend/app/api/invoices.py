from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from app.database.connection import get_db
from app.database.models import Invoice, Customer
from app.database.schemas import InvoiceResponse
from app.services.authentication import get_current_user

router = APIRouter(prefix="/api/invoices", tags=["Invoices"])

@router.get("", response_model=List[InvoiceResponse])
def get_invoices(current_user: Customer = Depends(get_current_user), db: Session = Depends(get_db)):
    """Get all invoices for the logged-in user."""
    invoices = db.query(Invoice).filter(Invoice.customer_id == current_user.customer_id).all()
    return invoices

@router.get("/latest", response_model=InvoiceResponse)
def get_latest_invoice(current_user: Customer = Depends(get_current_user), db: Session = Depends(get_db)):
    """Get the latest invoice for the logged-in user."""
    invoice = db.query(Invoice).filter(Invoice.customer_id == current_user.customer_id).order_by(Invoice.invoice_date.desc()).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="No invoices found")
    return invoice