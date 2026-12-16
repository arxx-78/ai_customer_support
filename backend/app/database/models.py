from sqlalchemy import Column, Integer, String, Float, Date, DateTime, ForeignKey, Text
from datetime import datetime, timezone
from app.database.connection import Base

def utc_now_naive():
    """Return current UTC time as a naive datetime compatible with MySQL DATETIME."""
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Customer(Base):
    __tablename__ = "customers"
    customer_id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=False)
    phone = Column(String(20), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    account_status = Column(String(20), default="Active")
    created_at = Column(DateTime, default=utc_now_naive)

class Invoice(Base):
    __tablename__ = "invoices"
    invoice_id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.customer_id"))
    invoice_number = Column(String(50), unique=True, nullable=False)
    invoice_date = Column(Date, nullable=False)
    due_date = Column(Date, nullable=False)
    subtotal = Column(Float, nullable=False)
    tax_amount = Column(Float, nullable=False)
    total_amount = Column(Float, nullable=False)
    invoice_status = Column(String(20), default="Unpaid") # Paid, Unpaid, Overdue
    pdf_path = Column(String(255), nullable=True)
    
    # NEW: Payment details directly in Invoice for quick access
    paid_amount = Column(Float, default=0.0)
    payment_mode = Column(String(50), nullable=True)  # Credit Card, UPI, etc.
    payment_date = Column(DateTime, nullable=True)
    billing_address = Column(Text, nullable=True)

class Payment(Base):
    __tablename__ = "payments"
    payment_id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.customer_id"))
    invoice_id = Column(Integer, ForeignKey("invoices.invoice_id"))
    payment_amount = Column(Float, nullable=False)
    payment_method = Column(String(50), nullable=False)
    payment_status = Column(String(20), default="Success")
    transaction_reference = Column(String(100), unique=True, nullable=False)
    payment_date = Column(DateTime, default=utc_now_naive)

class Billing(Base):
    __tablename__ = "billing"
    billing_id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.customer_id"))
    billing_period = Column(String(50), nullable=False)
    billing_amount = Column(Float, nullable=False)
    paid_amount = Column(Float, default=0.0)
    outstanding_amount = Column(Float, nullable=False)
    due_date = Column(Date, nullable=False)
    billing_status = Column(String(20), default="Pending")

class SupportTicket(Base):
    __tablename__ = "support_tickets"
    ticket_id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.customer_id"))
    issue_category = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    priority = Column(String(20), default="Medium")
    ticket_status = Column(String(20), default="Open")
    created_at = Column(DateTime, default=utc_now_naive)

class Conversation(Base):
    __tablename__ = "conversations"
    conversation_id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.customer_id"))
    thread_id = Column(String(100), unique=True, nullable=False)
    created_at = Column(DateTime, default=utc_now_naive)

class ConversationMessage(Base):
    __tablename__ = "conversation_messages"
    message_id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.conversation_id"))
    sender = Column(String(20), nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utc_now_naive)