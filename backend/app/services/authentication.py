from datetime import datetime, timedelta, timezone
import time
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from app.config import settings
from app.database.connection import engine as default_engine, get_db
from app.database.models import Customer

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT setup
SECRET_KEY = settings.SECRET_KEY
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES

# This URL will be used by FastAPI docs (Swagger) to login
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")

# Lightweight 60s user lookup cache for production engine to avoid cloud DB round-trip per request
_USER_CACHE: dict[tuple[str, int], tuple[float, Customer]] = {}
_USER_CACHE_TTL = 300.0

def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not plain_password or len(plain_password.encode("utf-8")) > 72:
        return False
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except ValueError:
        return False

def get_password_hash(password: str) -> str:
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 bytes")
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        customer_id: int = payload.get("customer_id")
        
        if email is None or customer_id is None:
            raise credentials_exception
            
    except JWTError as e:
        print(f"JWT Error: {e}")
        raise credentials_exception
        
    # Only use short TTL cache on the production engine (tests use overridden engines)
    use_cache = db.get_bind() is default_engine
    cache_key = (email, int(customer_id))
    now = time.monotonic()
    if use_cache and cache_key in _USER_CACHE:
        expires_at, cached_user = _USER_CACHE[cache_key]
        if now < expires_at:
            return cached_user

    for attempt in range(2):
        try:
            user = (
                db.query(Customer)
                .filter(Customer.email == email, Customer.customer_id == customer_id)
                .first()
            )
            break
        except OperationalError:
            db.rollback()
            if attempt == 0 and use_cache:
                default_engine.dispose()
                continue
            raise

    if user is None:
        raise credentials_exception

    if use_cache:
        db.expunge(user)
        _USER_CACHE[cache_key] = (now + _USER_CACHE_TTL, user)

    return user