from sqlalchemy.orm import Session
from app.database.models import SupportTicket

def create_ticket(customer_id: int, issue_category: str, description: str, db: Session):
    """Creates a new support ticket for a customer."""
    new_ticket = SupportTicket(
        customer_id=customer_id,
        issue_category=issue_category,
        description=description,
        priority="Medium",
        ticket_status="Open"
    )
    db.add(new_ticket)
    db.commit()
    db.refresh(new_ticket)
    return f"Ticket created successfully with ID: {new_ticket.ticket_id}"