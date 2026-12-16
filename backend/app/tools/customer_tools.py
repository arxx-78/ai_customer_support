from datetime import datetime, timezone
import time
import uuid
from langchain_core.tools import tool
from sqlalchemy import func
from sqlalchemy.exc import OperationalError
from app.database.connection import SessionLocal, engine as default_engine
from app.database.models import Customer, Billing, Invoice, Payment, SupportTicket

_DEFAULT_SESSION_FACTORY = SessionLocal
_TOOL_CACHE: dict[tuple, tuple[float, str]] = {}
_TOOL_CACHE_TTL = 120.0


def _run_with_db(fn):
    """Execute a DB tool callback with automatic stale-SSL connection retry."""
    for attempt in range(2):
        db = SessionLocal()
        try:
            return fn(db)
        except OperationalError:
            db.rollback()
            if attempt == 0 and SessionLocal is _DEFAULT_SESSION_FACTORY:
                default_engine.dispose()
                continue
            raise
        finally:
            db.close()


def _cache_get(key: tuple) -> str | None:
    if SessionLocal is not _DEFAULT_SESSION_FACTORY:
        return None
    entry = _TOOL_CACHE.get(key)
    if entry and time.monotonic() < entry[0]:
        return entry[1]
    return None


def _cache_set(key: tuple, value: str) -> str:
    if SessionLocal is _DEFAULT_SESSION_FACTORY:
        _TOOL_CACHE[key] = (time.monotonic() + _TOOL_CACHE_TTL, value)
    return value


def format_payment_mode(raw_mode: str | None) -> str:
    """Normalize payment modes into 'Online', 'Cash', or 'N/A'."""
    if not raw_mode or not str(raw_mode).strip():
        return "N/A"
    norm = str(raw_mode).strip().lower()
    if norm == "cash":
        return "Cash"
    if norm in {"online", "upi", "credit card", "debit card", "bank transfer", "net banking", "card"}:
        return "Online"
    return str(raw_mode).strip()


# Note: Tools la DB session-a manually handle pannuvom
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@tool
def get_customer_details(customer_id: int) -> str:
    """Get the profile details of the customer using their customer_id."""
    def _query(db):
        customer = db.query(Customer).filter(Customer.customer_id == int(customer_id)).first()
        if not customer:
            return "Customer not found."
        return (
            "### Your Profile Details\n\n"
            "| Customer ID | Name | Email | Phone | Status |\n"
            "|---|---|---|---|---|\n"
            f"| {customer.customer_id} | {customer.full_name} | {customer.email} | {customer.phone} | {customer.account_status} |"
        )

    return _run_with_db(_query)


@tool
def get_customer_billing(customer_id: int) -> str:
    """Get the current and past billing summary records for the customer."""
    def _query(db):
        billings = db.query(Billing).filter(Billing.customer_id == int(customer_id)).all()
        if not billings:
            return "No billing records found. If you need invoice details, use get_customer_invoices."

        result = "### Billing History\n\n"
        result += "| Period | Billing Amount | Paid Amount | Outstanding | Due Date | Status |\n"
        result += "|---|---|---|---|---|---|\n"
        for b in billings:
            due_str = b.due_date.strftime("%Y-%m-%d") if b.due_date else "N/A"
            result += (
                f"| {b.billing_period} | ${float(b.billing_amount or 0.0):.2f} | "
                f"${float(b.paid_amount or 0.0):.2f} | ${float(b.outstanding_amount or 0.0):.2f} | "
                f"{due_str} | {b.billing_status} |\n"
            )
        return result

    return _run_with_db(_query)


@tool
def get_customer_invoices(customer_id: int) -> str:
    """Get all personal invoices for the logged-in customer_id (and customer overview for Agent)."""
    cid = int(customer_id)
    cache_key = ("get_customer_invoices", cid)
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    def _query(db):
        customer = db.query(Customer).filter(Customer.customer_id == cid).first()
        invoices = (
            db.query(Invoice)
            .filter(Invoice.customer_id == cid)
            .order_by(Invoice.invoice_date.desc(), Invoice.invoice_id.desc())
            .all()
        )
        if not invoices and not (customer and customer.email == "agent@example.com"):
            return "No invoices found for your account."

        parts = []
        if invoices:
            cust_name = customer.full_name if customer else "N/A"
            section = f"### Personal Invoices (Customer ID {cid} - {cust_name})\n\n"
            section += "| Customer ID | Customer Name | Invoice No | Date | Due Date | Total Amount | Paid Amount | Status | Payment Mode | Payment Date |\n"
            section += "|---|---|---|---|---|---|---|---|---|---|\n"
            for inv in invoices:
                inv_date = inv.invoice_date.strftime("%Y-%m-%d") if inv.invoice_date else "N/A"
                due_date = inv.due_date.strftime("%Y-%m-%d") if inv.due_date else "N/A"
                pay_date = inv.payment_date.strftime("%Y-%m-%d") if inv.payment_date else "N/A"
                total_amt = float(inv.total_amount or 0.0)
                paid_amt = float(inv.paid_amount or 0.0)
                section += (
                    f"| {cid} | {cust_name} | {inv.invoice_number} | {inv_date} | {due_date} | "
                    f"${total_amt:.2f} | ${paid_amt:.2f} | {inv.invoice_status} | "
                    f"{format_payment_mode(inv.payment_mode)} | {pay_date} |\n"
                )
            parts.append(section)

        if customer and customer.email == "agent@example.com":
            total_system = db.query(func.count(Invoice.invoice_id)).scalar() or 0
            sample_rows = (
                db.query(Invoice, Customer)
                .join(Customer, Invoice.customer_id == Customer.customer_id)
                .order_by(Invoice.invoice_id.asc())
                .limit(25)
                .all()
            )
            admin_section = f"### All Customer Invoices (Showing 1-{len(sample_rows)} of {total_system} total)\n\n"
            admin_section += "| Customer ID | Customer Name | Contact Details | Email | Invoice No | Date | Due Date | Total Amount | Paid Amount | Payment Method | Paid Amount Date | Status |\n"
            admin_section += "|---|---|---|---|---|---|---|---|---|---|---|---|\n"
            for inv, cust in sample_rows:
                total_amt = float(inv.total_amount or 0.0)
                paid_amt = float(inv.paid_amount or 0.0)
                inv_date = inv.invoice_date.strftime("%Y-%m-%d") if inv.invoice_date else "N/A"
                due_date = inv.due_date.strftime("%Y-%m-%d") if inv.due_date else "N/A"
                pay_date = inv.payment_date.strftime("%Y-%m-%d") if inv.payment_date else "N/A"
                admin_section += (
                    f"| {cust.customer_id} | {cust.full_name} | {cust.phone} | {cust.email} | "
                    f"{inv.invoice_number} | {inv_date} | {due_date} | ${total_amt:.2f} | ${paid_amt:.2f} | "
                    f"{format_payment_mode(inv.payment_mode)} | {pay_date} | {inv.invoice_status} |\n"
                )
            if total_system > len(sample_rows):
                admin_section += f"\n*(Showing first {len(sample_rows)} of {total_system}. Ask for `offset={len(sample_rows)}` or open **Admin Dashboard** to browse/search all {total_system} invoices.)*"
            parts.append(admin_section)

        return "\n\n".join(parts)

    return _cache_set(cache_key, _run_with_db(_query))


@tool
def get_latest_invoice(customer_id: int) -> str:
    """Get the latest invoice details, bill number, customer info, and payment status for the customer."""
    cid = int(customer_id)

    def _query(db):
        row = (
            db.query(Invoice, Customer)
            .join(Customer, Invoice.customer_id == Customer.customer_id)
            .filter(Invoice.customer_id == cid)
            .order_by(Invoice.invoice_date.desc(), Invoice.invoice_id.desc())
            .first()
        )
        if not row:
            return "No invoices found."

        invoice, customer = row
        total_amount = float(invoice.total_amount or 0.0)
        paid_amount = float(invoice.paid_amount or 0.0)
        payment_status = "Paid" if paid_amount >= total_amount and total_amount > 0 else "Not Paid / Partially Paid"
        inv_date_str = invoice.invoice_date.strftime("%Y-%m-%d") if invoice.invoice_date else "N/A"
        due_date_str = invoice.due_date.strftime("%Y-%m-%d") if invoice.due_date else "N/A"
        payment_date_str = invoice.payment_date.strftime("%Y-%m-%d") if invoice.payment_date else "N/A"

        return (
            "### Latest Invoice Details\n\n"
            "| Customer ID | Customer Name | Invoice No | Date | Due Date | Total Amount | Paid Amount | Status | Payment Mode | Payment Date |\n"
            "|---|---|---|---|---|---|---|---|---|---|\n"
            f"| {customer.customer_id} | {customer.full_name} | {invoice.invoice_number} | {inv_date_str} | {due_date_str} | "
            f"${total_amount:.2f} | ${paid_amount:.2f} | {payment_status} | "
            f"{format_payment_mode(invoice.payment_mode)} | {payment_date_str} |"
        )

    return _run_with_db(_query)


@tool
def get_customer_details_by_name(customer_name: str) -> str:
    """Find customer unique ID, email, and phone details using their name."""
    query_name = (customer_name or "").strip()
    if not query_name:
        return "Please provide a customer name to search."

    def _query(db):
        customers = db.query(Customer).filter(Customer.full_name.ilike(f"%{query_name}%")).limit(20).all()
        if not customers:
            return f"No customer found with the name '{query_name}' in our database."

        result = f"### Customer Details Matching \"{query_name}\"\n\n"
        result += "| Customer ID | Customer Name | Email | Phone | Status | Latest Invoice | Total | Paid | Payment Status | Payment Mode | Payment Date |\n"
        result += "|---|---|---|---|---|---|---|---|---|---|---|\n"
        for c in customers:
            invoice = (
                db.query(Invoice)
                .filter(Invoice.customer_id == c.customer_id)
                .order_by(Invoice.invoice_date.desc(), Invoice.invoice_id.desc())
                .first()
            )
            if invoice:
                total_amount = float(invoice.total_amount or 0.0)
                paid_amount = float(invoice.paid_amount or 0.0)
                payment_status = "Paid" if paid_amount >= total_amount and total_amount > 0 else "Not Paid / Partially Paid"
                inv_num = invoice.invoice_number
                tot_str = f"${total_amount:.2f}"
                paid_str = f"${paid_amount:.2f}"
                pay_mode = format_payment_mode(invoice.payment_mode)
                pay_date = invoice.payment_date.strftime("%Y-%m-%d") if invoice.payment_date else "N/A"
            else:
                inv_num = "N/A"
                tot_str = "N/A"
                paid_str = "N/A"
                payment_status = "N/A"
                pay_mode = "N/A"
                pay_date = "N/A"

            result += (
                f"| {c.customer_id} | {c.full_name} | {c.email} | {c.phone} | "
                f"{c.account_status} | {inv_num} | {tot_str} | {paid_str} | {payment_status} | {pay_mode} | {pay_date} |\n"
            )
        return result

    return _run_with_db(_query)


@tool
def get_unpaid_invoices_count() -> str:
    """Get the total count of unpaid invoices and the total unpaid amount."""
    cache_key = ("get_unpaid_invoices_count",)
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    def _query(db):
        row = (
            db.query(
                func.count(Invoice.invoice_id),
                func.coalesce(
                    func.sum(
                        func.coalesce(Invoice.total_amount, 0.0)
                        - func.coalesce(Invoice.paid_amount, 0.0)
                    ),
                    0.0,
                ),
            )
            .filter(Invoice.invoice_status.in_(["Unpaid", "Overdue"]))
            .one()
        )
        count = int(row[0] or 0)
        total_outstanding = max(0.0, float(row[1] or 0.0))
        return (
            "### Unpaid & Overdue Summary\n\n"
            "| Metric | Value |\n"
            "|---|---|\n"
            f"| Unpaid / Overdue Invoices | {count} |\n"
            f"| Total Outstanding Amount | ${total_outstanding:,.2f} |"
        )

    return _cache_set(cache_key, _run_with_db(_query))


@tool
def get_invoice_report(status: str = "All", limit: int = 25, offset: int = 0) -> str:
    """Get a paginated list of customer invoices based on status: 'Paid', 'Unpaid', 'Overdue', 'Partially Paid', or 'All'.
    Supports limit (1-100, default 25) and offset (default 0) for browsing large datasets."""
    normalized = (status or "All").strip().lower()
    safe_limit = max(1, min(int(limit or 25), 100))
    safe_offset = max(0, int(offset or 0))
    if normalized not in {"paid", "unpaid", "overdue", "partially paid", "all"}:
        return f"Unsupported invoice status '{status}'. Please use 'Paid', 'Unpaid', 'Overdue', 'Partially Paid', or 'All'."

    cache_key = ("get_invoice_report", normalized, safe_limit, safe_offset)
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    def _query(db):
        query = db.query(Invoice, Customer).join(Customer, Invoice.customer_id == Customer.customer_id)
        if normalized == "paid":
            query = query.filter(Invoice.invoice_status == "Paid")
        elif normalized == "unpaid":
            query = query.filter(Invoice.invoice_status.in_(["Unpaid", "Overdue"]))
        elif normalized == "overdue":
            query = query.filter(Invoice.invoice_status == "Overdue")
        elif normalized == "partially paid":
            query = query.filter(Invoice.paid_amount > 0, Invoice.paid_amount < Invoice.total_amount)

        rows = query.order_by(Invoice.invoice_id.asc()).offset(safe_offset).limit(safe_limit).all()
        if safe_offset == 0 and len(rows) < safe_limit:
            total_count = len(rows)
        else:
            total_count = query.count()
        if not rows:
            return f"No {status} invoices found (total matching: {total_count})."

        start_num = safe_offset + 1
        end_num = safe_offset + len(rows)
        result = f"Showing {start_num}-{end_num} of {total_count} total {status} invoices:\n\n"
        result += "| Customer ID | Customer Name | Contact Details | Email | Invoice No | Date | Due Date | Total Amount | Paid Amount | Payment Method | Paid Amount Date | Status |\n"
        result += "|---|---|---|---|---|---|---|---|---|---|---|---|\n"

        for inv, cust in rows:
            total_amt = float(inv.total_amount or 0.0)
            paid_amt = float(inv.paid_amount or 0.0)
            inv_date = inv.invoice_date.strftime("%Y-%m-%d") if inv.invoice_date else "N/A"
            due_date = inv.due_date.strftime("%Y-%m-%d") if inv.due_date else "N/A"
            pay_date = inv.payment_date.strftime("%Y-%m-%d") if inv.payment_date else "N/A"
            result += (
                f"| {cust.customer_id} | {cust.full_name} | {cust.phone} | {cust.email} | "
                f"{inv.invoice_number} | {inv_date} | {due_date} | ${total_amt:.2f} | ${paid_amt:.2f} | "
                f"{format_payment_mode(inv.payment_mode)} | {pay_date} | {inv.invoice_status} |\n"
            )

        if end_num < total_count:
            result += f"\n(More records available: ask for offset={end_num} to see the next batch, or open Admin Dashboard to browse all {total_count} invoices.)"
        return result

    return _cache_set(cache_key, _run_with_db(_query))


@tool
def send_email_alert(customer_name: str, email: str) -> str:
    """Send an email alert to a specific unpaid customer."""
    if not (email or "").strip():
        return "Cannot send email alert: recipient email address is missing."
    name = (customer_name or "Customer").strip()
    target_email = email.strip()
    print(f"📧 [EMAIL SENT to {target_email}]: Dear {name}, your invoice is pending. Please pay immediately.")
    return f"Email alert successfully sent to {name} ({target_email})."


@tool
def send_sms_alert(customer_name: str, phone: str) -> str:
    """Send an SMS alert to a specific unpaid customer."""
    if not (phone or "").strip():
        return "Cannot send SMS alert: recipient phone number is missing."
    name = (customer_name or "Customer").strip()
    target_phone = phone.strip()
    print(f"📱 [SMS SENT to {target_phone}]: Dear {name}, your payment is overdue. Please contact support.")
    return f"SMS alert successfully sent to {name} ({target_phone})."


def lookup_customer_by_id_markdown(requested_customer_id: int, actor_customer_id: int) -> str:
    """Return full profile and invoice details for a requested customer_id (Agent/Admin or self only)."""
    req_cid = int(requested_customer_id)
    act_cid = int(actor_customer_id)

    def _query(db):
        actor = db.query(Customer).filter(Customer.customer_id == act_cid).first()
        is_agent = actor and actor.email == "agent@example.com"
        if req_cid != act_cid and not is_agent:
            return f"Access denied: you can only view details for your own Customer ID (#{act_cid})."

        cust = db.query(Customer).filter(Customer.customer_id == req_cid).first()
        if not cust:
            return f"No customer found with Customer ID **#{req_cid}**."

        invoices = (
            db.query(Invoice)
            .filter(Invoice.customer_id == req_cid)
            .order_by(Invoice.invoice_date.desc(), Invoice.invoice_id.desc())
            .all()
        )

        result = f"### Customer Details (ID #{cust.customer_id} — {cust.full_name})\n\n"
        result += "| Customer ID | Customer Name | Contact Details | Email | Invoice No | Date | Due Date | Total Amount | Paid Amount | Payment Method | Paid Amount Date | Status |\n"
        result += "|---|---|---|---|---|---|---|---|---|---|---|---|\n"

        if not invoices:
            result += (
                f"| {cust.customer_id} | {cust.full_name} | {cust.phone} | {cust.email} | "
                f"N/A | N/A | N/A | $0.00 | $0.00 | N/A | N/A | {cust.account_status} |\n\n"
                f"*(No invoices recorded for Customer ID #{cust.customer_id} yet.)*"
            )
            return result

        for inv in invoices:
            inv_date = inv.invoice_date.strftime("%Y-%m-%d") if inv.invoice_date else "N/A"
            due_date = inv.due_date.strftime("%Y-%m-%d") if inv.due_date else "N/A"
            pay_date = inv.payment_date.strftime("%Y-%m-%d") if inv.payment_date else "N/A"
            total_amt = float(inv.total_amount or 0.0)
            paid_amt = float(inv.paid_amount or 0.0)
            result += (
                f"| {cust.customer_id} | {cust.full_name} | {cust.phone} | {cust.email} | "
                f"{inv.invoice_number} | {inv_date} | {due_date} | ${total_amt:.2f} | ${paid_amt:.2f} | "
                f"{format_payment_mode(inv.payment_mode)} | {pay_date} | {inv.invoice_status} |\n"
            )
        return result

    return _run_with_db(_query)


@tool
def get_all_customers_list(limit: int = 25, offset: int = 0) -> str:
    """Get a paginated list of all customers (1-100 per page) with full invoice & payment details."""
    safe_limit = max(1, min(int(limit or 25), 100))
    safe_offset = max(0, int(offset or 0))
    cache_key = ("get_all_customers_list", safe_limit, safe_offset)
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    def _query(db):
        customers = (
            db.query(Customer)
            .order_by(Customer.customer_id.asc())
            .offset(safe_offset)
            .limit(safe_limit)
            .all()
        )
        if safe_offset == 0 and len(customers) < safe_limit:
            total_count = len(customers)
        else:
            total_count = db.query(func.count(Customer.customer_id)).scalar() or 0
        if not customers:
            return f"No customers found at offset {safe_offset} (total customers: {total_count})."

        cids = [c.customer_id for c in customers]
        inv_rows = (
            db.query(Invoice)
            .filter(Invoice.customer_id.in_(cids))
            .order_by(Invoice.invoice_date.desc(), Invoice.invoice_id.desc())
            .all()
        )
        latest_inv_by_cid: dict[int, Invoice] = {}
        for inv in inv_rows:
            if inv.customer_id not in latest_inv_by_cid:
                latest_inv_by_cid[inv.customer_id] = inv

        start_num = safe_offset + 1
        end_num = safe_offset + len(customers)
        result = f"Showing {start_num}-{end_num} of {total_count} total customers:\n\n"
        result += "| Customer ID | Customer Name | Contact Details | Email | Invoice No | Date | Due Date | Total Amount | Paid Amount | Payment Method | Paid Amount Date | Status |\n"
        result += "|---|---|---|---|---|---|---|---|---|---|---|---|\n"

        for c in customers:
            inv = latest_inv_by_cid.get(c.customer_id)
            if inv:
                inv_no = inv.invoice_number
                inv_date = inv.invoice_date.strftime("%Y-%m-%d") if inv.invoice_date else "N/A"
                due_date = inv.due_date.strftime("%Y-%m-%d") if inv.due_date else "N/A"
                total_amt = f"${float(inv.total_amount or 0.0):.2f}"
                paid_amt = f"${float(inv.paid_amount or 0.0):.2f}"
                pay_method = format_payment_mode(inv.payment_mode)
                pay_date = inv.payment_date.strftime("%Y-%m-%d") if inv.payment_date else "N/A"
                inv_status = inv.invoice_status
            else:
                inv_no = "N/A"
                inv_date = "N/A"
                due_date = "N/A"
                total_amt = "$0.00"
                paid_amt = "$0.00"
                pay_method = "N/A"
                pay_date = "N/A"
                inv_status = c.account_status

            result += (
                f"| {c.customer_id} | {c.full_name} | {c.phone} | {c.email} | "
                f"{inv_no} | {inv_date} | {due_date} | {total_amt} | {paid_amt} | "
                f"{pay_method} | {pay_date} | {inv_status} |\n"
            )

        if end_num < total_count:
            result += f"\n(More customers available: ask for offset={end_num} to view the next batch.)"
        return result

    return _cache_set(cache_key, _run_with_db(_query))


@tool
def create_support_ticket(customer_id: int, issue_category: str, description: str, priority: str = "Medium") -> str:
    """Create a support ticket for a customer when they report an issue or request human assistance."""
    db = next(get_db())
    try:
        allowed = {"Low", "Medium", "High", "Urgent"}
        norm_priority = (priority or "Medium").strip().capitalize()
        if norm_priority not in allowed:
            norm_priority = "Medium"

        new_ticket = SupportTicket(
            customer_id=int(customer_id),
            issue_category=(issue_category or "General").strip()[:100],
            description=(description or "").strip() or "Customer requested support.",
            priority=norm_priority,
            ticket_status="Open",
        )
        db.add(new_ticket)
        db.commit()
        db.refresh(new_ticket)
        return (
            f"Support ticket #{new_ticket.ticket_id} created successfully "
            f"(Category: {new_ticket.issue_category}, Priority: {new_ticket.priority}, Status: {new_ticket.ticket_status})."
        )
    finally:
        db.close()


@tool
def record_invoice_payment(customer_id: int, invoice_number: str, payment_mode: str, payment_date: str = "") -> str:
    """Record payment for an invoice using payment_mode ('Online' or 'Cash') and optional payment_date (YYYY-MM-DD)."""
    norm_mode = (payment_mode or "").strip().lower()
    if norm_mode == "cash":
        clean_mode = "Cash"
    elif norm_mode in {"online", "upi", "credit card", "debit card", "bank transfer", "net banking", "card"}:
        clean_mode = "Online"
    else:
        return "Invalid payment mode. Please specify either 'Online' or 'Cash'."

    if (payment_date or "").strip():
        try:
            parsed_dt = datetime.strptime(payment_date.strip(), "%Y-%m-%d")
        except ValueError:
            return "Invalid payment_date format. Please use YYYY-MM-DD (e.g. 2026-12-14)."
    else:
        parsed_dt = datetime.now(timezone.utc).replace(tzinfo=None)

    def _query(db):
        cid = int(customer_id)
        actor = db.query(Customer).filter(Customer.customer_id == cid).first()
        row = (
            db.query(Invoice, Customer)
            .join(Customer, Invoice.customer_id == Customer.customer_id)
            .filter(Invoice.invoice_number == invoice_number.strip())
            .first()
        )
        if not row:
            return f"Invoice '{invoice_number}' not found."

        inv, owner = row
        is_agent = actor and actor.email == "agent@example.com"
        if not is_agent and inv.customer_id != cid:
            return "You can only pay invoices belonging to your own account."

        inv.paid_amount = float(inv.total_amount or 0.0)
        inv.invoice_status = "Paid"
        inv.payment_mode = clean_mode
        inv.payment_date = parsed_dt

        db.add(
            Payment(
                customer_id=owner.customer_id,
                invoice_id=inv.invoice_id,
                payment_amount=inv.paid_amount,
                payment_method=clean_mode,
                payment_status="Success",
                transaction_reference=f"TXN-{uuid.uuid4().hex[:10].upper()}",
                payment_date=parsed_dt,
            )
        )
        db.commit()
        _TOOL_CACHE.clear()
        pay_date_str = parsed_dt.strftime("%Y-%m-%d")
        return (
            "### Payment Recorded Successfully\n\n"
            "| Customer ID | Customer Name | Invoice No | Total Paid | Status | Payment Mode | Payment Date |\n"
            "|---|---|---|---|---|---|---|\n"
            f"| {owner.customer_id} | {owner.full_name} | {inv.invoice_number} | ${inv.paid_amount:.2f} | Paid | {clean_mode} | {pay_date_str} |"
        )

    return _run_with_db(_query)


TOOLS = [
    get_customer_details,
    get_customer_billing,
    get_customer_invoices,
    get_latest_invoice,
    get_customer_details_by_name,
    get_unpaid_invoices_count,
    get_invoice_report,
    send_email_alert,
    send_sms_alert,
    get_all_customers_list,
    create_support_ticket,
    record_invoice_payment,
]