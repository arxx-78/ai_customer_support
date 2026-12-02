from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.database.models import Customer
from app.database.schemas import UserResponse
from app.services.authentication import get_current_user

router = APIRouter(prefix="/api/customers", tags=["Customers"])

@router.get("/me", response_model=UserResponse)
def get_my_profile(current_user: Customer = Depends(get_current_user)):
    """
    Get the profile of the currently logged-in user.
    Requires a valid JWT token.
    """
    return current_user