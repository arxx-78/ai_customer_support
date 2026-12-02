# File Name: seed_db.py
import random
from datetime import datetime, timedelta
from faker import Faker
from passlib.context import CryptContext
from app.database.connection import SessionLocal, engine, Base
from app.database.models import Customer, Billing, Invoice, Payment

fake = Faker()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def seed_database():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    try:
        print("Database la 1000 customers add panna aarambikirom...")
        
        for i in range(1, 1001):
            if i == 1:
                name = "Agent" # <--- Name maathiruken
                email = "agent@example.com" # <--- Email maathiruken
                phone = "9876543210"
                raw_password = "agent@123" # <--- Password maathiruken
            else:
                name = fake.name()
                email = f"user{i}@example.com" 
                phone = f"9{random.randint(100000000, 999999999)}"
                raw_password = "Password@123"
            
            customer = Customer(
                full_name=name,
                email=email,
                phone=phone,
                password_hash=pwd_context.hash(raw_password), # <--- Ithu dynamic-ah maarum
                account_status=random.choice(["Active", "Active", "Active", "Suspended"])
            )
            db.add(customer)
            db.commit()
            db.refresh(customer) 
            
            # --- INVOICE DATA WITH PAYMENT DETAILS ---
            subtotal = round(random.uniform(100.0, 5000.0), 2)
            tax = round(subtotal * 0.18, 2) # 18% Tax
            total = subtotal + tax
            is_paid = random.choice([True, False, True]) # 66% chance paid
            
            paid_amount = total if is_paid else 0.0
            payment_mode = random.choice(["Credit Card", "UPI", "Bank Transfer"]) if is_paid else None
            payment_date = datetime.now() - timedelta(days=random.randint(1, 30)) if is_paid else None
            invoice_status = "Paid" if is_paid else random.choice(["Unpaid", "Overdue"])
            
            invoice = Invoice(
                customer_id=customer.customer_id,
                invoice_number=f"INV-2024-{1000 + i}",
                invoice_date=datetime.now().date() - timedelta(days=random.randint(1, 60)),
                due_date=datetime.now().date() + timedelta(days=random.randint(5, 30)),
                subtotal=subtotal,
                tax_amount=tax,
                total_amount=total,
                paid_amount=paid_amount,
                payment_mode=payment_mode,
                payment_date=payment_date,
                invoice_status=invoice_status
            )
            db.add(invoice)
            db.commit()
            db.refresh(invoice)

            # --- PAYMENT TABLE DATA (Optional) ---
            if is_paid:
                payment = Payment(
                    customer_id=customer.customer_id,
                    invoice_id=invoice.invoice_id,
                    payment_amount=paid_amount,
                    payment_method=payment_mode,
                    payment_status="Success",
                    transaction_reference=f"TXN-{random.randint(100000, 999999)}",
                    payment_date=payment_date
                )
                db.add(payment)

            # --- BILLING DATA ---
            billing_amount = round(random.uniform(50.0, 1000.0), 2)
            billing_paid = billing_amount if random.choice([True, False]) else 0.0
            outstanding = billing_amount - billing_paid
            due_date = datetime.now().date() + timedelta(days=random.randint(5, 30))
            
            billing = Billing(
                customer_id=customer.customer_id,
                billing_period=f"2024-{random.randint(1, 12):02d}",
                billing_amount=billing_amount,
                paid_amount=billing_paid,
                outstanding_amount=outstanding,
                due_date=due_date,
                billing_status="Paid" if billing_paid == billing_amount else "Pending"
            )
            db.add(billing)
            
            if i % 100 == 0:
                print(f"{i} customers added successfully...")
        
        db.commit()
        print("✅ Super! 1000 Customer details, Invoices, Payments, and Billings successfully add aagiduchu!")
        
    except Exception as e:
        db.rollback()
        print(f"❌ Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()