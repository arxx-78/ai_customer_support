from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.database.models import Customer, Invoice, SupportTicket
from app.database.schemas import AdminInvoiceReportResponse, DashboardSummary, UserResponse
from app.services.authentication import get_current_user
from app.tools.customer_tools import format_payment_mode

router = APIRouter(prefix="/api/customers", tags=["Customers"])


@router.get("/me", response_model=UserResponse)
def get_my_profile(current_user: Customer = Depends(get_current_user)):
    """
    Get the profile of the currently logged-in user.
    Requires a valid JWT token.
    """
    return current_user


@router.get("/dashboard", response_model=DashboardSummary)
def get_dashboard_summary(
    current_user: Customer = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return real database counts, storage breakdown, and weekly invoice levels."""
    total_tickets = db.query(func.count(SupportTicket.ticket_id)).scalar() or 0
    open_tickets = (
        db.query(func.count(SupportTicket.ticket_id))
        .filter(SupportTicket.ticket_status == "Open")
        .scalar()
        or 0
    )

    total_customers = db.query(func.count(Customer.customer_id)).scalar() or 0
    active_customers = (
        db.query(func.count(Customer.customer_id))
        .filter(Customer.account_status == "Active")
        .scalar()
        or 0
    )
    suspended_customers = max(0, total_customers - active_customers)

    all_invoices = db.query(
        Invoice.invoice_date,
        Invoice.invoice_status,
        Invoice.payment_mode,
        Invoice.total_amount,
        Invoice.paid_amount,
        Invoice.customer_id,
    ).all()

    total_invoices = len(all_invoices)
    paid_invoices = 0
    unpaid_only_invoices = 0
    overdue_invoices = 0
    paid_customer_ids = set()
    unpaid_only_customer_ids = set()
    overdue_customer_ids = set()
    online_payments = 0
    cash_payments = 0
    total_collected = 0.0
    total_outstanding = 0.0
    my_invoices = 0
    max_invoice_date = None

    for inv_date, inv_status, pay_mode, tot_amt, paid_amt, cid in all_invoices:
        if cid == current_user.customer_id:
            my_invoices += 1
        if inv_date and (max_invoice_date is None or inv_date > max_invoice_date):
            max_invoice_date = inv_date

        tot_val = float(tot_amt or 0.0)
        paid_val = float(paid_amt or 0.0)
        total_collected += paid_val

        status_lower = (inv_status or "").strip().lower()
        if status_lower == "paid":
            paid_invoices += 1
            if cid is not None:
                paid_customer_ids.add(cid)
        elif status_lower == "overdue":
            overdue_invoices += 1
            total_outstanding += max(0.0, tot_val - paid_val)
            if cid is not None:
                overdue_customer_ids.add(cid)
        else:
            unpaid_only_invoices += 1
            total_outstanding += max(0.0, tot_val - paid_val)
            if cid is not None:
                unpaid_only_customer_ids.add(cid)

        norm_mode = format_payment_mode(pay_mode)
        if norm_mode == "Online":
            online_payments += 1
        elif norm_mode == "Cash":
            cash_payments += 1

    unpaid_invoices = unpaid_only_invoices + overdue_invoices
    paid_customers = len(paid_customer_ids - unpaid_only_customer_ids - overdue_customer_ids)
    unpaid_customers = len(unpaid_only_customer_ids)
    overdue_customers = len(overdue_customer_ids)

    # Anchor the 7-day invoice activity window to the latest stored invoice date so charts stay populated
    today = datetime.now(timezone.utc).date()
    anchor_day = max_invoice_date or today
    start_day = anchor_day - timedelta(days=6)

    recent_tickets = (
        db.query(SupportTicket.created_at)
        .filter(SupportTicket.created_at >= datetime.combine(today - timedelta(days=6), datetime.min.time()))
        .all()
    )
    tkt_by_weekday = {}
    for (created_at,) in recent_tickets:
        if created_at:
            d = created_at.date()
            tkt_by_weekday[d.strftime("%a")] = tkt_by_weekday.get(d.strftime("%a"), 0) + 1

    inv_day_stats: dict = {}
    for inv_date, inv_status, _, _, _, _ in all_invoices:
        if inv_date and start_day <= inv_date <= anchor_day:
            entry = inv_day_stats.setdefault(inv_date, {"total": 0, "paid": 0, "unpaid": 0})
            entry["total"] += 1
            if (inv_status or "").strip().lower() == "paid":
                entry["paid"] += 1
            else:
                entry["unpaid"] += 1

    weekly_activity = []
    for offset in range(6, -1, -1):
        day = anchor_day - timedelta(days=offset)
        day_stats = inv_day_stats.get(day, {"total": 0, "paid": 0, "unpaid": 0})
        weekly_activity.append(
            {
                "name": day.strftime("%b %d"),
                "tickets": tkt_by_weekday.get(day.strftime("%a"), 0),
                "invoices": day_stats["total"],
                "paid": day_stats["paid"],
                "unpaid": day_stats["unpaid"],
            }
        )

    # Multi-week storage trend (group all stored invoices into 7-day buckets ending at anchor_day)
    weekly_buckets: dict[int, dict] = {}
    for inv_date, inv_status, _, _, _, _ in all_invoices:
        if inv_date:
            week_idx = max(0, (anchor_day - inv_date).days // 7)
            if week_idx < 8:
                b = weekly_buckets.setdefault(week_idx, {"total": 0, "paid": 0, "unpaid": 0})
                b["total"] += 1
                if (inv_status or "").strip().lower() == "paid":
                    b["paid"] += 1
                else:
                    b["unpaid"] += 1

    weekly_storage_trend = []
    for w_idx in range(7, -1, -1):
        w_end = anchor_day - timedelta(days=w_idx * 7)
        w_start = w_end - timedelta(days=6)
        b = weekly_buckets.get(w_idx, {"total": 0, "paid": 0, "unpaid": 0})
        weekly_storage_trend.append(
            {
                "name": f"{w_start.strftime('%b %d')}",
                "tickets": 0,
                "invoices": b["total"],
                "paid": b["paid"],
                "unpaid": b["unpaid"],
            }
        )

    weekly_window_label = f"{start_day.strftime('%b %d')} – {anchor_day.strftime('%b %d, %Y')}"

    return {
        "total_tickets": total_tickets,
        "open_tickets": open_tickets,
        "total_invoices": total_invoices,
        "paid_invoices": paid_invoices,
        "unpaid_invoices": unpaid_invoices,
        "unpaid_only_invoices": unpaid_only_invoices,
        "overdue_invoices": overdue_invoices,
        "total_customers": total_customers,
        "active_customers": active_customers,
        "suspended_customers": suspended_customers,
        "paid_customers": paid_customers,
        "unpaid_customers": unpaid_customers,
        "overdue_customers": overdue_customers,
        "online_payments": online_payments,
        "cash_payments": cash_payments,
        "total_collected": round(total_collected, 2),
        "total_outstanding": round(total_outstanding, 2),
        "my_invoices": my_invoices,
        "weekly_window_label": weekly_window_label,
        "weekly_activity": weekly_activity,
        "weekly_storage_trend": weekly_storage_trend,
    }


@router.get("/invoices-report", response_model=AdminInvoiceReportResponse)
def get_all_customer_invoices_report(
    status_filter: str = Query("all", alias="status"),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    current_user: Customer = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Paginated customer invoice explorer for the Agent account."""
    if current_user.email != "agent@example.com":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the Agent account can access all customer invoices.",
        )

    query = db.query(Invoice, Customer).join(Customer, Invoice.customer_id == Customer.customer_id)

    norm_status = (status_filter or "all").strip().lower()
    if norm_status == "paid":
        query = query.filter(Invoice.invoice_status == "Paid")
    elif norm_status == "unpaid":
        query = query.filter(Invoice.invoice_status.in_(["Unpaid", "Overdue"]))
    elif norm_status == "overdue":
        query = query.filter(Invoice.invoice_status == "Overdue")

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Customer.full_name.ilike(term),
                Customer.email.ilike(term),
                Invoice.invoice_number.ilike(term),
            )
        )

    total = query.count()
    offset = (page - 1) * page_size
    rows = query.order_by(Invoice.invoice_id.asc()).offset(offset).limit(page_size).all()

    items = [
        {
            "invoice_id": inv.invoice_id,
            "customer_id": cust.customer_id,
            "customer_name": cust.full_name,
            "customer_email": cust.email,
            "customer_phone": cust.phone,
            "invoice_number": inv.invoice_number,
            "invoice_date": inv.invoice_date,
            "due_date": inv.due_date,
            "total_amount": float(inv.total_amount or 0.0),
            "paid_amount": float(inv.paid_amount or 0.0),
            "invoice_status": inv.invoice_status,
            "payment_mode": format_payment_mode(inv.payment_mode),
            "payment_date": inv.payment_date,
        }
        for inv, cust in rows
    ]

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": items,
    }