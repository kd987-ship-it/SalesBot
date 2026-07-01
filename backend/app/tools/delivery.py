from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Employee, SalesRecord
from ..scope_resolver import apply_scopes
from .common import int_number, role_based_questions, round_number, tool_response


def get_delivery_performance(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    base_query = apply_scopes(db.query(SalesRecord), scope, user)
    delivery_days = func.julianday(SalesRecord.delivery_date) - func.julianday(SalesRecord.order_date)
    metrics = base_query.with_entities(
        func.count(),
        func.coalesce(func.avg(delivery_days), 0.0),
    ).one()
    count, avg_days = metrics

    slowest_rows = (
        base_query.with_entities(
            SalesRecord.invoice_number,
            SalesRecord.customer,
            SalesRecord.order_date,
            SalesRecord.delivery_date,
            delivery_days.label("delivery_days"),
        )
        .filter(SalesRecord.order_date.is_not(None), SalesRecord.delivery_date.is_not(None))
        .order_by(delivery_days.desc())
        .limit(10)
        .all()
    )
    fastest_rows = (
        base_query.with_entities(
            SalesRecord.invoice_number,
            SalesRecord.customer,
            SalesRecord.order_date,
            SalesRecord.delivery_date,
            delivery_days.label("delivery_days"),
        )
        .filter(SalesRecord.order_date.is_not(None), SalesRecord.delivery_date.is_not(None))
        .order_by(delivery_days.asc())
        .limit(10)
        .all()
    )

    rows = [
        {
            "view": "delivery_summary",
            "invoice_count": int_number(count),
            "average_delivery_days": round_number(avg_days),
        }
    ]
    rows.extend(
        [
            {
                "view": "slowest_delivery",
                "invoice_number": invoice_number,
                "customer": customer or "Unknown",
                "order_date": str(order_date) if order_date else None,
                "delivery_date": str(delivery_date_value) if delivery_date_value else None,
                "delivery_days": round_number(days),
            }
            for invoice_number, customer, order_date, delivery_date_value, days in slowest_rows
        ]
    )
    rows.extend(
        [
            {
                "view": "fastest_delivery",
                "invoice_number": invoice_number,
                "customer": customer or "Unknown",
                "order_date": str(order_date) if order_date else None,
                "delivery_date": str(delivery_date_value) if delivery_date_value else None,
                "delivery_days": round_number(days),
            }
            for invoice_number, customer, order_date, delivery_date_value, days in fastest_rows
        ]
    )

    if slowest_rows:
        slowest_days = slowest_rows[0][4]
        fastest_days = fastest_rows[0][4] if fastest_rows else None
        answer = (
            f"Average delivery time is {round_number(avg_days):,.2f} days across {int_number(count)} invoices. "
            f"The slowest delivery took {round_number(slowest_days):,.2f} days"
            f"{f', while the fastest took {round_number(fastest_days):,.2f} days.' if fastest_days is not None else '.'}"
        )
    else:
        answer = "I couldn't find any delivery performance data for that scope yet."

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            [
                "Which customers have the slowest deliveries?",
                "Which products are tied to the slowest shipments?",
                "Which customers have the fastest deliveries?",
                "Which regions are contributing the most revenue?",
            ],
            sales_rep_questions=[
                "Which of my customers have the slowest deliveries?",
                "Which of my products are tied to the slowest shipments?",
                "Which of my customers have the fastest deliveries?",
                "What are my largest invoices?",
            ],
        ),
    )


def delivery_summary(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    return get_delivery_performance(db, scope, user)
