import os
import re
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# .env file la irundhu variables-a load pandrom
load_dotenv()

# Database URL-a eduthukkrom (.env la illa na, default-ah localhost)
db_url = os.getenv("DATABASE_URL", "mysql+pymysql://root:password@localhost/customer_db")

# Mukkiyam: URL start-la "mysql://" nu irundha, adha "mysql+pymysql://" nu maathunga
if db_url.startswith("mysql://"):
    db_url = db_url.replace("mysql://", "mysql+pymysql://", 1)

# Remove ssl-mode if it exists (pymysql doesn't support it in URL string)
if "ssl-mode=" in db_url:
    db_url = re.sub(r"[?&]ssl-mode=[^&]+", "", db_url)

# Enable SSL and timeouts for Aiven MySQL
connect_args = {}
if "mysql" in db_url:
    connect_args["connect_timeout"] = 10
if "aivencloud" in db_url:
    connect_args["ssl"] = {"ssl": True}

# Engine create pandrom (Pool settings add panniruken)
engine = create_engine(
    db_url,
    connect_args=connect_args,
    pool_size=5,
    max_overflow=10,
    pool_recycle=45,     # Recycle before Aiven SSL idle timeout without extra SELECT 1 ping
    pool_pre_ping=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()