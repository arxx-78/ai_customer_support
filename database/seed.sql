-- database/seed.sql

-- Insert Fictional Customers (password: Password@123)
INSERT INTO customers (full_name, email, phone, password_hash, account_status) VALUES
('Arun Kumar', 'arun@example.com', '+919876543210', '$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW', 'Active'),
('Priya Sharma', 'priya@example.com', '+919876543211', '$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW', 'Active');

-- Insert Invoices for Arun (customer_id = 1)
INSERT INTO invoices (customer_id, invoice_number, invoice_date, due_date, subtotal, tax_amount, total_amount, invoice_status, paid_amount, payment_mode) VALUES
(1, 'INV-2024-001', '2024-05-01', '2024-05-15', 5000.00, 900.00, 5900.00, 'Paid', 5900.00, 'Credit Card'),
(1, 'INV-2024-002', '2024-06-01', '2024-06-15', 3000.00, 540.00, 3540.00, 'Unpaid', 0.00, NULL);

-- Insert Payments for Arun
INSERT INTO payments (customer_id, invoice_id, payment_amount, payment_method, payment_status, transaction_reference) VALUES
(1, 1, 5900.00, 'Credit Card', 'Success', 'TXN-987654321');

-- Insert Billing for Arun
INSERT INTO billing (customer_id, billing_period, billing_amount, paid_amount, outstanding_amount, due_date, billing_status) VALUES
(1, 'May 2024', 5900.00, 5900.00, 0.00, '2024-05-15', 'Paid'),
(1, 'June 2024', 3540.00, 0.00, 3540.00, '2024-06-15', 'Pending');

-- Additional Customers
INSERT INTO customers (full_name, email, phone, password_hash, account_status) VALUES
('Arasu', 'arasu@example.com', '+919876543212', '$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW', 'Active');

-- Invoices for Priya (customer_id = 2)
INSERT INTO invoices (customer_id, invoice_number, invoice_date, due_date, subtotal, tax_amount, total_amount, invoice_status, paid_amount, payment_mode) VALUES
(2, 'INV-2024-003', '2024-07-01', '2024-07-15', 8000.00, 1440.00, 9440.00, 'Paid', 9440.00, 'UPI');

-- Payments for Priya (references invoice_id = 3)
INSERT INTO payments (customer_id, invoice_id, payment_amount, payment_method, payment_status, transaction_reference) VALUES
(2, 3, 9440.00, 'UPI', 'Success', 'TXN-987654322');

-- Billing for Priya
INSERT INTO billing (customer_id, billing_period, billing_amount, paid_amount, outstanding_amount, due_date, billing_status) VALUES
(2, 'July 2024', 9440.00, 9440.00, 0.00, '2024-07-15', 'Paid');

-- Knowledge Base (RAG ku)
INSERT INTO knowledge_base (title, content, category) VALUES
('Refund Policy', 'Customers can request a refund within 30 days of purchase. Refunds are processed within 5-7 business days.', 'Billing'),
('Invoice Query', 'To query an invoice, provide the invoice number or your registered email address.', 'Billing'),
('Account Security', 'Always use a strong password. Enable 2FA for added security.', 'Security');