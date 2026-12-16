from app.database.connection import engine, Base
from app.database import models

def clean_database():
    print("Database-a clean pandrom...")
    Base.metadata.drop_all(bind=engine)
    print("✅ Super! Database clean aagiduchu.")
    Base.metadata.create_all(bind=engine)
    print("✅ Puthu tables ready!")

if __name__ == "__main__":
    clean_database()
