from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database.connection import get_db
from app.database.models import SupportTicket, Customer
from app.database.schemas import TicketCreate, TicketResponse
from app.services.authentication import get_current_user

router = APIRouter(prefix="/api/tickets", tags=["Support Tickets"])

@router.post("", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
def create_ticket(ticket: TicketCreate, current_user: Customer = Depends(get_current_user), db: Session = Depends(get_db)):
    new_ticket = SupportTicket(
        customer_id=current_user.customer_id,
        issue_category=ticket.issue_category,
        description=ticket.description,
        priority=ticket.priority
    )
    db.add(new_ticket)
    db.commit()
    db.refresh(new_ticket)
    return new_ticket

@router.get("", response_model=List[TicketResponse])
def get_my_tickets(current_user: Customer = Depends(get_current_user), db: Session = Depends(get_db)):
    tickets = db.query(SupportTicket).filter(SupportTicket.customer_id == current_user.customer_id).all()
    return tickets

@router.get("/{ticket_id}", response_model=TicketResponse)
def get_ticket_status(ticket_id: int, current_user: Customer = Depends(get_current_user), db: Session = Depends(get_db)):
    ticket = db.query(SupportTicket).filter(
        SupportTicket.ticket_id == ticket_id,
        SupportTicket.customer_id == current_user.customer_id
    ).first()
    
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket