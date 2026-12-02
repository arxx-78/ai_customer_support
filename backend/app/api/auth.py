from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.database.models import Customer
from app.database.schemas import UserCreate, UserResponse, LoginRequest, Token
from app.services.authentication import get_password_hash, verify_password, create_access_token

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