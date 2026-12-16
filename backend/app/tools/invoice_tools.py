from sqlalchemy.orm import Session
from app.database.models import Invoice, Customer

def get_latest_invoice(customer_id: int, db: Session):
    """
    Fetches the most recent invoice for a specific customer
    and returns a formatted Markdown table.
    """
    # 1. Fetch the latest invoice
    invoice = db.query(Invoice).filter(
        Invoice.customer_id == customer_id
    ).order_by(Invoice.invoice_date.desc()).first()
    
    if not invoice:
        return "I couldn't find any invoices for your account."
        
    # 2. Fetch the customer details
    customer = db.query(Customer).filter(
        Customer.customer_id == customer_id
    ).first()
    
    # Get name and ID with fallbacks in case customer record is missing
    cust_name = customer.full_name if customer else "Valued Customer"
    cust_id = customer.customer_id if customer else "N/A"

    # 3. Format the dates safely (handle None values)
    inv_date = invoice.invoice_date.strftime("%Y-%m-%d") if invoice.invoice_date else "N/A"
    pay_date = invoice.payment_date.strftime("%Y-%m-%d") if invoice.payment_date else "N/A"
    
    # Format amounts to 2 decimal places with commas
    total_amt = f"${invoice.total_amount:,.2f}"
    paid_amt = f"${invoice.paid_amount:,.2f}"

    # 4. Build the Markdown response
    response = f"### Hello {cust_name}\n\n"
    response += "Here are the details of your most recent invoice:\n\n"
    
    # Header Row (Includes Customer Name and ID)
    response += "| Customer Name | Customer ID | Invoice # | Date | Total Amount | Paid Amount | Status | Payment Mode | Payment Date |\n"
    # Separator Row
    response += "|---|---|---|---|---|---|---|---|---|\n"
    # Data Row
    response += f"| {cust_name} | {cust_id} | {invoice.invoice_number} | {inv_date} | {total_amt} | {paid_amt} | {invoice.invoice_status} | {invoice.payment_mode or 'N/A'} | {pay_date} |\n\n"
    
    response += "If you need any further information or assistance, just let me know!"
    
    return response