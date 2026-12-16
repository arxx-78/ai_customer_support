from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from typing import List, Optional
from datetime import datetime, date

# --- User / Auth Schemas ---
class UserCreate(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: str = Field(..., min_length=5, max_length=20)
    password: str = Field(..., min_length=6)

    @field_validator("full_name", "phone")
    @classmethod
    def strip_non_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes")
        return v

class UserResponse(BaseModel):
    customer_id: int
    full_name: str
    email: EmailStr
    phone: str
    account_status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class CustomerLoginRequest(BaseModel):
    customer_id: int = Field(..., ge=1)
    password: str = Field(..., min_length=1)

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None
    customer_id: Optional[int] = None

# --- Business Schemas ---
class InvoiceResponse(BaseModel):
    invoice_id: int
    invoice_number: str
    invoice_date: Optional[date] = None
    due_date: date
    subtotal: Optional[float] = None
    tax_amount: Optional[float] = None
    total_amount: float
    paid_amount: Optional[float] = 0.0
    invoice_status: str
    payment_mode: Optional[str] = None
    payment_date: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

# --- Billing Schemas ---
class BillingResponse(BaseModel):
    billing_id: int
    billing_period: str
    billing_amount: float
    paid_amount: float
    outstanding_amount: float
    due_date: date
    billing_status: str

    model_config = ConfigDict(from_attributes=True)

# --- Payment Schemas ---
class PaymentResponse(BaseModel):
    payment_id: int
    invoice_id: Optional[int] = None
    payment_amount: float
    payment_method: str
    payment_status: str
    transaction_reference: str
    payment_date: datetime

    model_config = ConfigDict(from_attributes=True)

# --- Support Ticket Schemas ---
class TicketCreate(BaseModel):
    issue_category: str = Field(..., min_length=1, max_length=100)
    description: str = Field(..., min_length=1)
    priority: str = "Medium"

    @field_validator("issue_category", "description")
    @classmethod
    def non_blank_text(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, v: str) -> str:
        allowed = {"Low", "Medium", "High", "Urgent"}
        normalized = v.strip().capitalize()
        if normalized not in allowed:
            raise ValueError(f"Priority must be one of: {', '.join(sorted(allowed))}")
        return normalized

class TicketResponse(BaseModel):
    ticket_id: int
    issue_category: str
    description: str
    priority: str
    ticket_status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

# --- Dashboard Analytics Schemas ---
class DashboardActivityItem(BaseModel):
    name: str
    tickets: int
    invoices: int
    paid: int = 0
    unpaid: int = 0


class DashboardSummary(BaseModel):
    total_tickets: int
    open_tickets: int
    total_invoices: int
    paid_invoices: int = 0
    unpaid_invoices: int
    unpaid_only_invoices: int = 0
    overdue_invoices: int = 0
    total_customers: int = 0
    active_customers: int
    suspended_customers: int = 0
    paid_customers: int = 0
    unpaid_customers: int = 0
    overdue_customers: int = 0
    online_payments: int = 0
    cash_payments: int = 0
    total_collected: float = 0.0
    total_outstanding: float = 0.0
    my_invoices: int
    weekly_window_label: str = ""
    weekly_activity: List[DashboardActivityItem]
    weekly_storage_trend: List[DashboardActivityItem] = []


class CustomerPortalSummary(BaseModel):
    total_invoices: int
    paid_invoices: int
    unpaid_invoices: int
    overdue_invoices: int
    total_amount: float
    total_paid: float
    total_outstanding: float


class CustomerPortalResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    customer: UserResponse
    summary: CustomerPortalSummary
    invoices: List[InvoiceResponse]


class AdminInvoiceItem(BaseModel):
    invoice_id: int
    customer_id: int
    customer_name: str
    customer_email: str
    customer_phone: str
    invoice_number: str
    invoice_date: Optional[date] = None
    due_date: date
    total_amount: float
    paid_amount: float
    invoice_status: str
    payment_mode: Optional[str] = None
    payment_date: Optional[datetime] = None


class InvoicePayRequest(BaseModel):
    invoice_number: str = Field(..., min_length=1, max_length=50)
    payment_mode: str
    payment_date: Optional[date] = None

    @field_validator("payment_mode")
    @classmethod
    def validate_payment_mode(cls, v: str) -> str:
        norm = (v or "").strip().lower()
        if norm == "cash":
            return "Cash"
        if norm in {"online", "upi", "credit card", "debit card", "bank transfer", "net banking", "card"}:
            return "Online"
        raise ValueError("Payment mode must be 'Online' or 'Cash'")


class AdminInvoiceReportResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[AdminInvoiceItem]