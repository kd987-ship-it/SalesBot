from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Employee, SalesRecord
from ..scope_resolver import apply_scopes
from .common import int_number, role_based_questions, round_number, tool_response


def get_product_performance(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    base_query = apply_scopes(db.query(SalesRecord), scope, user)
    product_revenue_rows = (
        base_query.with_entities(
            SalesRecord.product,
            SalesRecord.product_category,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("revenue"),
        )
        .group_by(SalesRecord.product, SalesRecord.product_category)
        .order_by(func.sum(SalesRecord.total_revenue).desc())
        .limit(10)
        .all()
    )
    product_unit_rows = (
        base_query.with_entities(
            SalesRecord.product,
            SalesRecord.product_category,
            func.coalesce(func.sum(SalesRecord.units), 0).label("units"),
        )
        .group_by(SalesRecord.product, SalesRecord.product_category)
        .order_by(func.sum(SalesRecord.units).desc())
        .limit(10)
        .all()
    )
    category_rows = (
        base_query.with_entities(
            SalesRecord.product_category,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("revenue"),
        )
        .group_by(SalesRecord.product_category)
        .order_by(func.sum(SalesRecord.total_revenue).desc())
        .all()
    )

    rows: list[dict[str, object]] = []
    for product, category, revenue in product_revenue_rows:
        rows.append(
            {
                "view": "revenue_by_product",
                "product": product or "Unknown",
                "product_category": category or "Unknown",
                "total_revenue": round_number(revenue),
            }
        )
    for product, category, units in product_unit_rows:
        rows.append(
            {
                "view": "units_by_product",
                "product": product or "Unknown",
                "product_category": category or "Unknown",
                "total_units": int_number(units),
            }
        )
    for category, revenue in category_rows:
        rows.append(
            {
                "view": "revenue_by_product_category",
                "product_category": category or "Unknown",
                "total_revenue": round_number(revenue),
            }
        )

    if product_revenue_rows:
        lead_product, _, lead_revenue = product_revenue_rows[0]
        top_category_name = category_rows[0][0] if category_rows else "Unknown"
        answer = (
            f"The leading product is {lead_product or 'Unknown'} at ${round_number(lead_revenue):,.2f}. "
            f"{top_category_name or 'Unknown'} is the top category."
        )
    else:
        answer = "I couldn't find any product performance data for that scope yet."

    named_product_questions = [
        f"Which customers buy product {product} most often?"
        for product, _, _ in product_revenue_rows[:2]
        if product
    ]

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            named_product_questions
            + [
                "Which products grew fastest quarter over quarter?",
                "Which product categories are growing fastest?",
            ],
            sales_rep_questions=[
                *(named_product_questions[:2] or ["Which of my customers buy my top products most often?"]),
                "Which products contribute most to my revenue?",
                "What are my largest invoices?",
            ],
        ),
    )


def product_summary(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    return get_product_performance(db, scope, user)
