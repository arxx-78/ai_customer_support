from datetime import date
from app.database.connection import SessionLocal
from app.database.models import Invoice


def add_sample_invoice():
    db = SessionLocal()
    try:
        invoice = Invoice(
            customer_id=3,
            invoice_number="INV-2024-003",
            invoice_date=date(2024, 7, 1),
            due_date=date(2024, 7, 15),
            subtotal=2000.00,
            tax_amount=360.00,
            total_amount=2360.00,
            invoice_status="Unpaid",
        )
        db.add(invoice)
        db.commit()
        print("Invoice added successfully!")
    finally:
        db.close()


if __name__ == "__main__":
    add_sample_invoice()