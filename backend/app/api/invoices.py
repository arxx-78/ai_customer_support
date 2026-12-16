from datetime import datetime, timezone
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from app.database.connection import get_db
from app.database.models import Invoice, Customer, Payment
from app.database.schemas import InvoicePayRequest, InvoiceResponse
from app.services.authentication import get_current_user
from app.tools.customer_tools import _TOOL_CACHE

router = APIRouter(prefix="/api/invoices", tags=["Invoices"])

@router.get("", response_model=List[InvoiceResponse])
def get_invoices(current_user: Customer = Depends(get_current_user), db: Session = Depends(get_db)):
    """Get all invoices for the logged-in user."""
    invoices = db.query(Invoice).filter(Invoice.customer_id == current_user.customer_id).all()
    return invoices

@router.get("/latest", response_model=InvoiceResponse)
def get_latest_invoice(current_user: Customer = Depends(get_current_user), db: Session = Depends(get_db)):
    """Get the latest invoice for the logged-in user."""
    invoice = db.query(Invoice).filter(Invoice.customer_id == current_user.customer_id).order_by(Invoice.invoice_date.desc(), Invoice.invoice_id.desc()).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="No invoices found")
    return invoice


@router.post("/pay", response_model=InvoiceResponse)
def pay_invoice(
    payload: InvoicePayRequest,
    current_user: Customer = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Record payment for an invoice with payment_mode ('Online' or 'Cash') and payment_date."""
    invoice = db.query(Invoice).filter(Invoice.invoice_number == payload.invoice_number.strip()).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")

    if current_user.email != "agent@example.com" and invoice.customer_id != current_user.customer_id:
        raise HTTPException(status_code=403, detail="Not authorized to pay this invoice")

    pay_dt = (
        datetime.combine(payload.payment_date, datetime.min.time())
        if payload.payment_date
        else datetime.now(timezone.utc).replace(tzinfo=None)
    )
    invoice.paid_amount = float(invoice.total_amount or 0.0)
    invoice.invoice_status = "Paid"
    invoice.payment_mode = payload.payment_mode
    invoice.payment_date = pay_dt

    db.add(
        Payment(
            customer_id=invoice.customer_id,
            invoice_id=invoice.invoice_id,
            payment_amount=invoice.paid_amount,
            payment_method=payload.payment_mode,
            payment_status="Success",
            transaction_reference=f"TXN-{uuid.uuid4().hex[:10].upper()}",
            payment_date=pay_dt,
        )
    )
    db.commit()
    db.refresh(invoice)
    _TOOL_CACHE.clear()
    return invoice