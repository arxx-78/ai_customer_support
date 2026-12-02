import pymysql

conn = pymysql.connect(
    host='localhost',
    user='root',
    password='Arasu@2006',
    database='customer_support'
)

cursor = conn.cursor()

sql = """
INSERT INTO invoices (customer_id, invoice_number, invoice_date, due_date, subtotal, tax_amount, total_amount, invoice_status)
VALUES (3, 'INV-2024-003', '2024-07-01', '2024-07-15', 2000.00, 360.00, 2360.00, 'Unpaid')
"""

cursor.execute(sql)
conn.commit()
print("Invoice added successfully!")