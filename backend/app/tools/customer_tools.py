from langchain_core.tools import tool
from sqlalchemy.orm import Session
from app.database.connection import SessionLocal
from app.database.models import Customer, Billing, Invoice, Payment, SupportTicket
from datetime import datetime

# Note: Tools la DB session-a manually handle pannuvom
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@tool
def get_customer_details(customer_id: int) -> str:
    """Get the profile details of the customer using their customer_id."""
    db = next(get_db())
    try:
        customer = db.query(Customer).filter(Customer.customer_id == customer_id).first()
        if not customer:
            return "Customer not found."
        return f"Name: {customer.full_name}, Email: {customer.email}, Phone: {customer.phone}, Status: {customer.account_status}"
    finally:
        db.close()

@tool
def get_customer_billing(customer_id: int) -> str:
    """Get the current and past billing details for the customer."""
    db = next(get_db())
    try:
        billings = db.query(Billing).filter(Billing.customer_id == customer_id).all()
        if not billings:
            return "No billing records found."
        
        result = "Billing History:\n"
        for b in billings:
            result += f"- Period: {b.billing_period}, Amount: {b.billing_amount}, Outstanding: {b.outstanding_amount}, Status: {b.billing_status}\n"
        return result
    finally:
        db.close()

@tool
def get_latest_invoice(customer_id: int) -> str:
    """Get the latest invoice details, bill number, and payment status for the customer."""
    db = next(get_db())
    try:
        invoice = db.query(Invoice).filter(Invoice.customer_id == customer_id).order_by(Invoice.invoice_date.desc()).first()
        if not invoice:
            return "No invoices found."
        
        payment_status = "Paid" if invoice.paid_amount >= invoice.total_amount else "Not Paid / Partially Paid"
        payment_date_str = invoice.payment_date.strftime("%Y-%m-%d") if invoice.payment_date else "N/A"
        
        return f"""
        Invoice/Bill Number: {invoice.invoice_number}
        Date: {invoice.invoice_date.strftime('%Y-%m-%d')}
        Total Amount: ${invoice.total_amount}
        Paid Amount: ${invoice.paid_amount}
        Payment Status: {payment_status}
        Payment Mode: {invoice.payment_mode or 'N/A'}
        Payment Date: {payment_date_str}
        """
    finally:
        db.close()

@tool
def get_customer_details_by_name(customer_name: str) -> str:
    """Find customer unique ID, email, and phone details using their name."""
    db = next(get_db())
    try:
        customers = db.query(Customer).filter(Customer.full_name.ilike(f"%{customer_name}%")).all()
        
        if not customers:
            return f"No customer found with the name '{customer_name}' in our database."
        
        result = "Customer Details Found:\n"
        for c in customers:
            result += f"- Unique ID: {c.customer_id}, Name: {c.full_name}, Email: {c.email}, Phone: {c.phone}, Status: {c.account_status}\n"
            invoice = db.query(Invoice).filter(Invoice.customer_id == c.customer_id).order_by(Invoice.invoice_date.desc()).first()
            if invoice:
                payment_status = "Paid" if invoice.paid_amount >= invoice.total_amount else "Not Paid / Partially Paid"
                result += f"  -> Latest Invoice: {invoice.invoice_number}, Amount: ${invoice.total_amount}, Paid: ${invoice.paid_amount}, Status: {payment_status}\n"
        
        return result
    finally:
        db.close()

@tool
def get_unpaid_invoices_count() -> str:
    """Get the total count of unpaid invoices and the total unpaid amount."""
    db = next(get_db())
    try:
        unpaid_invoices = db.query(Invoice).filter(Invoice.invoice_status.in_(["Unpaid", "Overdue"])).all()
        count = len(unpaid_invoices)
        total_amount = sum(inv.total_amount for inv in unpaid_invoices)
        return f"There are currently {count} unpaid/overdue invoices with a total outstanding amount of ${total_amount:,.2f}."
    finally:
        db.close()

@tool
def get_invoice_report(status: str) -> str:
    """Get a detailed list of invoices based on status: 'Paid', 'Unpaid', or 'Partially Paid'. 
    Returns customer name, email, phone, invoice number, amount, paid amount, and status."""
    db = next(get_db())
    try:
        query = db.query(Invoice)
        if status.lower() == "paid":
            query = query.filter(Invoice.invoice_status == "Paid")
        elif status.lower() == "unpaid":
            query = query.filter(Invoice.invoice_status.in_(["Unpaid", "Overdue"]))
        elif status.lower() == "partially paid":
            query = query.filter(Invoice.paid_amount > 0, Invoice.paid_amount < Invoice.total_amount)
        
        invoices = query.limit(20).all()
        
        if not invoices:
            return f"No {status} invoices found."
        
        result = f"Here is the list of {status} invoices:\n\n"
        result += "| Name | Email | Phone | Invoice No | Total | Paid | Status |\n"
        result += "|---|---|---|---|---|---|---|\n"
        
        for inv in invoices:
            cust = db.query(Customer).filter(Customer.customer_id == inv.customer_id).first()
            if cust:
                result += f"| {cust.full_name} | {cust.email} | {cust.phone} | {inv.invoice_number} | ${inv.total_amount} | ${inv.paid_amount} | {inv.invoice_status} |\n"
        
        return result
    finally:
        db.close()

@tool
def send_email_alert(customer_name: str, email: str) -> str:
    """Send an email alert to a specific unpaid customer."""
    print(f"📧 [EMAIL SENT to {email}]: Dear {customer_name}, your invoice is pending. Please pay immediately.")
    return f"Email alert successfully sent to {customer_name} ({email})."

@tool
def send_sms_alert(customer_name: str, phone: str) -> str:
    """Send an SMS alert to a specific unpaid customer."""
    print(f"📱 [SMS SENT to {phone}]: Dear {customer_name}, your payment is overdue. Please contact support.")
    return f"SMS alert successfully sent to {customer_name} ({phone})."

# Ithu ellame oru list-ah vachikonga
TOOLS = [
    get_customer_details, 
    get_customer_billing, 
    get_latest_invoice, 
    get_customer_details_by_name, 
    get_unpaid_invoices_count, 
    get_invoice_report, 
    send_email_alert, 
    send_sms_alert
]