from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime, date

# --- User / Auth Schemas ---
class UserCreate(BaseModel):
    full_name: str
    email: EmailStr
    phone: str
    password: str

class UserResponse(BaseModel):
    customer_id: int
    full_name: str
    email: EmailStr
    phone: str
    account_status: str
    created_at: datetime

    class Config:
        from_attributes = True

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None
    customer_id: Optional[int] = None

# --- Business Schemas (Future use) ---
class InvoiceResponse(BaseModel):
    invoice_id: int
    invoice_number: str
    total_amount: float
    invoice_status: str
    due_date: date

    class Config:
        from_attributes = True
# --- Billing Schemas ---
class BillingResponse(BaseModel):
    billing_id: int
    billing_period: str
    billing_amount: float
    paid_amount: float
    outstanding_amount: float
    due_date: date
    billing_status: str

    class Config:
        from_attributes = True

# --- Payment Schemas ---
class PaymentResponse(BaseModel):
    payment_id: int
    payment_amount: float
    payment_method: str
    payment_status: str
    transaction_reference: str
    payment_date: datetime

    class Config:
        from_attributes = True
# --- Support Ticket Schemas ---
class TicketCreate(BaseModel):
    issue_category: str
    description: str
    priority: str = "Medium"

class TicketResponse(BaseModel):
    ticket_id: int
    issue_category: str
    description: str
    priority: str
    ticket_status: str
    created_at: datetime

    class Config:
        from_attributes = True