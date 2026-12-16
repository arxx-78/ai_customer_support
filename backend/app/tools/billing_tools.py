from sqlalchemy.orm import Session
from app.database.models import Billing

def get_billing_info(customer_id: int, db: Session):
    billing = db.query(Billing).filter(Billing.customer_id == customer_id).first()
    if not billing:
        return "No billing information found."
    return f"Billing Amount: ${billing.billing_amount}, Outstanding: ${billing.outstanding_amount}"