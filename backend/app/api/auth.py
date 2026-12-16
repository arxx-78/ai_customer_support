from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.database.models import Customer, Invoice
from app.database.schemas import (
    CustomerLoginRequest,
    CustomerPortalResponse,
    LoginRequest,
    Token,
    UserCreate,
    UserResponse,
)
from app.services.authentication import get_password_hash, verify_password, create_access_token
from app.tools import customer_tools
from app.tools.customer_tools import format_payment_mode

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(user: UserCreate, db: Session = Depends(get_db)):
    # Check if email already exists
    db_user_email = db.query(Customer).filter(Customer.email == user.email).first()
    if db_user_email:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Check if phone already exists
    db_user_phone = db.query(Customer).filter(Customer.phone == user.phone).first()
    if db_user_phone:
        raise HTTPException(status_code=400, detail="Phone number already registered")

    # Create new user
    hashed_password = get_password_hash(user.password)
    new_user = Customer(
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        password_hash=hashed_password
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    customer_tools._TOOL_CACHE.clear()
    return new_user

@router.post("/login", response_model=Token)
def login(user_credentials: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(Customer).filter(Customer.email == user_credentials.email).first()
    
    if not user or not verify_password(user_credentials.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    # Create JWT token
    access_token = create_access_token(
        data={"sub": user.email, "customer_id": user.customer_id}
    )
    
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/customer-login", response_model=CustomerPortalResponse)
def customer_portal_login(credentials: CustomerLoginRequest, db: Session = Depends(get_db)):
    """Authenticate a customer by unique permanent customer_id + password and return their details."""
    user = db.query(Customer).filter(Customer.customer_id == credentials.customer_id).first()

    if not user or not verify_password(credentials.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Customer ID or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(
        data={"sub": user.email, "customer_id": user.customer_id}
    )

    invoices_rows = (
        db.query(Invoice)
        .filter(Invoice.customer_id == user.customer_id)
        .order_by(Invoice.invoice_date.desc(), Invoice.invoice_id.desc())
        .all()
    )

    paid_count = 0
    unpaid_count = 0
    overdue_count = 0
    total_amount = 0.0
    total_paid = 0.0
    total_outstanding = 0.0
    formatted_invoices = []

    for inv in invoices_rows:
        tot_val = float(inv.total_amount or 0.0)
        paid_val = float(inv.paid_amount or 0.0)
        total_amount += tot_val
        total_paid += paid_val

        status_lower = (inv.invoice_status or "").strip().lower()
        if status_lower == "paid":
            paid_count += 1
        elif status_lower == "overdue":
            overdue_count += 1
            total_outstanding += max(0.0, tot_val - paid_val)
        else:
            unpaid_count += 1
            total_outstanding += max(0.0, tot_val - paid_val)

        formatted_invoices.append(
            {
                "invoice_id": inv.invoice_id,
                "invoice_number": inv.invoice_number,
                "invoice_date": inv.invoice_date,
                "due_date": inv.due_date,
                "subtotal": inv.subtotal,
                "tax_amount": inv.tax_amount,
                "total_amount": tot_val,
                "paid_amount": paid_val,
                "invoice_status": inv.invoice_status,
                "payment_mode": format_payment_mode(inv.payment_mode),
                "payment_date": inv.payment_date,
            }
        )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "customer": user,
        "summary": {
            "total_invoices": len(invoices_rows),
            "paid_invoices": paid_count,
            "unpaid_invoices": unpaid_count,
            "overdue_invoices": overdue_count,
            "total_amount": round(total_amount, 2),
            "total_paid": round(total_paid, 2),
            "total_outstanding": round(total_outstanding, 2),
        },
        "invoices": formatted_invoices,
    }