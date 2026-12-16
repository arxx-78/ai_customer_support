-- database/schema.sql

CREATE DATABASE IF NOT EXISTS customer_support;
USE customer_support;

-- 1. Customers Table
CREATE TABLE IF NOT EXISTS customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    phone VARCHAR(20) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    account_status VARCHAR(20) DEFAULT 'Active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Invoices Table
CREATE TABLE IF NOT EXISTS invoices (
    invoice_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    invoice_number VARCHAR(50) UNIQUE NOT NULL,
    invoice_date DATE NOT NULL,
    due_date DATE NOT NULL,
    subtotal DECIMAL(10,2) NOT NULL,
    tax_amount DECIMAL(10,2) NOT NULL,
    total_amount DECIMAL(10,2) NOT NULL,
    invoice_status VARCHAR(20) DEFAULT 'Unpaid',
    pdf_path VARCHAR(255),
    paid_amount DECIMAL(10,2) DEFAULT 0.00,
    payment_mode VARCHAR(50),
    payment_date TIMESTAMP NULL,
    billing_address TEXT,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
);

-- 3. Payments Table
CREATE TABLE IF NOT EXISTS payments (
    payment_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    invoice_id INT NOT NULL,
    payment_amount DECIMAL(10,2) NOT NULL,
    payment_method VARCHAR(50) NOT NULL,
    payment_status VARCHAR(20) DEFAULT 'Success',
    transaction_reference VARCHAR(100) UNIQUE NOT NULL,
    payment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
    FOREIGN KEY (invoice_id) REFERENCES invoices(invoice_id) ON DELETE CASCADE
);

-- 4. Billing Table
CREATE TABLE IF NOT EXISTS billing (
    billing_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    billing_period VARCHAR(50) NOT NULL,
    billing_amount DECIMAL(10,2) NOT NULL,
    paid_amount DECIMAL(10,2) DEFAULT 0.00,
    outstanding_amount DECIMAL(10,2) NOT NULL,
    due_date DATE NOT NULL,
    billing_status VARCHAR(20) DEFAULT 'Pending',
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
);

-- 5. Support Tickets Table
CREATE TABLE IF NOT EXISTS support_tickets (
    ticket_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    issue_category VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    priority VARCHAR(20) DEFAULT 'Medium',
    ticket_status VARCHAR(20) DEFAULT 'Open',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
);

-- 6. Conversations Table (LangGraph Memory)
CREATE TABLE IF NOT EXISTS conversations (
    conversation_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    thread_id VARCHAR(100) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
);

-- 7. Conversation Messages Table
CREATE TABLE IF NOT EXISTS conversation_messages (
    message_id INT AUTO_INCREMENT PRIMARY KEY,
    conversation_id INT NOT NULL,
    sender VARCHAR(20) NOT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE
);

-- Indexes for performance
CREATE INDEX idx_customer_email ON customers(email);
CREATE INDEX idx_invoice_customer ON invoices(customer_id);
CREATE INDEX idx_payment_customer ON payments(customer_id);
CREATE INDEX idx_billing_customer ON billing(customer_id);
CREATE INDEX idx_ticket_customer ON support_tickets(customer_id);

-- 8. Tickets Table (Already irukku, aana advanced fields add pandrom)
ALTER TABLE support_tickets ADD COLUMN assigned_agent VARCHAR(100);
ALTER TABLE support_tickets ADD COLUMN resolution_notes TEXT;
ALTER TABLE support_tickets ADD COLUMN sentiment_score DECIMAL(3,2) DEFAULT 0.00;

-- 9. RAG Knowledge Base Table
CREATE TABLE IF NOT EXISTS knowledge_base (
    kb_id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    category VARCHAR(100),
    embedding_vector BLOB, -- Vector store ku (Chroma/FAISS)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 10. Admin Analytics Table
CREATE TABLE IF NOT EXISTS analytics_events (
    event_id INT AUTO_INCREMENT PRIMARY KEY,
    event_type VARCHAR(50) NOT NULL, -- 'chat_started', 'invoice_paid', 'ticket_created'
    customer_id INT,
    metadata JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 11. Human Handoff Table
CREATE TABLE IF NOT EXISTS handoff_requests (
    handoff_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    conversation_id INT NOT NULL,
    reason TEXT,
    status VARCHAR(20) DEFAULT 'Pending', -- Pending, Assigned, Resolved
    assigned_to VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id)
);