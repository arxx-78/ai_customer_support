-- database/seed.sql

-- Insert Fictional Customers
INSERT INTO customers (full_name, email, phone, password_hash, account_status) VALUES
('Arun Kumar', 'arun@example.com', '+919876543210', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj4J/488.8i', 'Active'),
('Priya Sharma', 'priya@example.com', '+919876543211', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj4J/488.8i', 'Active');

-- Insert Invoices for Arun (customer_id = 1)
INSERT INTO invoices (customer_id, invoice_number, invoice_date, due_date, subtotal, tax_amount, total_amount, invoice_status) VALUES
(1, 'INV-2024-001', '2024-05-01', '2024-05-15', 5000.00, 900.00, 5900.00, 'Paid'),
(1, 'INV-2024-002', '2024-06-01', '2024-06-15', 3000.00, 540.00, 3540.00, 'Unpaid');

-- Insert Payments for Arun
INSERT INTO payments (customer_id, invoice_id, payment_amount, payment_method, payment_status, transaction_reference) VALUES
(1, 1, 5900.00, 'Credit Card', 'Success', 'TXN-987654321');

-- Insert Billing for Arun
INSERT INTO billing (customer_id, billing_period, billing_amount, paid_amount, outstanding_amount, due_date, billing_status) VALUES
(1, 'May 2024', 5900.00, 5900.00, 0.00, '2024-05-15', 'Paid'),
(1, 'June 2024', 3540.00, 0.00, 3540.00, '2024-06-15', 'Pending');