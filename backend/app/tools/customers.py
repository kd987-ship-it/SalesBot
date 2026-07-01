from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Employee, SalesRecord
from ..scope_resolver import apply_scopes
from .common import int_number, role_based_questions, round_number, tool_response
from .revenue import _dimension_growth_rows


def get_top_customers(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    base_query = apply_scopes(db.query(SalesRecord), scope, user)
    top_customers = (
        base_query.with_entities(
            SalesRecord.customer,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("revenue"),
            func.coalesce(func.sum(SalesRecord.units), 0).label("units"),
            func.count().label("invoice_count"),
        )
        .group_by(SalesRecord.customer)
        .order_by(func.sum(SalesRecord.total_revenue).desc())
        .limit(10)
        .all()
    )

    rows = [
        {
            "customer": customer or "Unknown",
            "total_revenue": round_number(revenue),
            "total_units": int_number(units),
            "invoice_count": int_number(invoice_count),
        }
        for customer, revenue, units, invoice_count in top_customers
    ]

    if rows and scope.get("product"):
        lead = rows[0]
        answer = (
            f"For product {scope['product']}, the top customer is {lead['customer']} with "
            f"${lead['total_revenue']:,.2f} in revenue across {lead['invoice_count']} invoices."
        )
    elif rows:
        lead = rows[0]
        answer = (
            f"The top customer is {lead['customer']} with ${lead['total_revenue']:,.2f} in revenue "
            f"across {lead['total_units']:,} units and {lead['invoice_count']} invoices."
        )
    else:
        answer = "I couldn't find any customer records for that scope yet."

    named_customer_questions = [
        f"Which products are most important for customer {row['customer']}?"
        for row in rows[:2]
        if row.get("customer") and row["customer"] != "Unknown"
    ]

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            named_customer_questions
            + [
                "How are the top customers trending by quarter?",
                "Which top customers are placing the largest invoices?",
            ],
            sales_rep_questions=[
                *(named_customer_questions[:2] or ["Which products are most important for customer my top accounts?"]),
                "How are my top customers trending by quarter?",
                "Which of my customers are placing the largest invoices?",
            ],
        ),
    )


def customer_summary(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    return get_top_customers(db, scope, user)


def get_customer_trend(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    base_query = apply_scopes(db.query(SalesRecord), scope, user)
    quarter_rows = (
        base_query.with_entities(
            SalesRecord.customer,
            SalesRecord.quarter,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("total_revenue"),
        )
        .group_by(SalesRecord.customer, SalesRecord.quarter)
        .order_by(func.sum(SalesRecord.total_revenue).desc())
        .limit(20)
        .all()
    )

    rows = [
        {
            "view": "customer_trend_by_quarter",
            "customer": customer or "Unknown",
            "quarter": quarter or "Unknown",
            "total_revenue": round_number(total_revenue),
        }
        for customer, quarter, total_revenue in quarter_rows
    ]

    if rows:
        lead = rows[0]
        answer = (
            f"{lead['customer']} is leading the customer trend view, with "
            f"${lead['total_revenue']:,.2f} in {lead['quarter']}."
        )
    else:
        answer = "I couldn't find any customer trend data by quarter for that scope yet."

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            [
                "Which customers are growing fastest quarter over quarter?",
                "Which products are most important for the top trending customers?",
                "Which customers are slowing down versus prior quarters?",
                "Which regions are contributing the most revenue?",
            ],
            sales_rep_questions=[
                "Which of my customers are growing fastest quarter over quarter?",
                "Which products are most important for my top trending customers?",
                "Which of my customers are slowing down versus prior quarters?",
                "Which customers drive most of my revenue?",
            ],
        ),
    )


def get_customers_for_fastest_growing_products(
    db: Session,
    scope: dict[str, str],
    user: Employee | None = None,
) -> dict:
    current_quarter, previous_quarter, product_growth_rows = _dimension_growth_rows(
        db,
        scope,
        user,
        SalesRecord.product,
        "product_growth_driver",
        "product",
    )

    fastest_products = [
        row["product"]
        for row in product_growth_rows[:3]
        if row.get("product") and row["product"] != "Unknown"
    ]

    if not fastest_products:
        return tool_response(
            "I couldn't find enough product growth data to identify which customers drove the fastest-growing products.",
            [],
            [
                "Which products grew fastest quarter over quarter?",
                "Which customers grew fastest quarter over quarter?",
                "Which regions improved versus last quarter?",
            ],
        )

    base_query = apply_scopes(db.query(SalesRecord), scope, user)
    customer_rows = (
        base_query.filter(SalesRecord.product.in_(fastest_products))
        .with_entities(
            SalesRecord.product,
            SalesRecord.customer,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("total_revenue"),
            func.count().label("invoice_count"),
        )
        .group_by(SalesRecord.product, SalesRecord.customer)
        .order_by(func.sum(SalesRecord.total_revenue).desc())
        .limit(12)
        .all()
    )

    rows = [
        {
            "view": "customers_for_fastest_growing_products",
            "product": product or "Unknown",
            "customer": customer or "Unknown",
            "total_revenue": round_number(total_revenue),
            "invoice_count": int_number(invoice_count),
            "current_quarter": current_quarter,
            "previous_quarter": previous_quarter,
        }
        for product, customer, total_revenue, invoice_count in customer_rows
    ]

    if rows:
        lead = rows[0]
        answer = (
            f"For the fastest-growing products from {previous_quarter} to {current_quarter}, "
            f"{lead['customer']} is the leading customer for {lead['product']} with "
            f"${lead['total_revenue']:,.2f} in revenue."
        )
    else:
        answer = "I couldn't find customer revenue for the fastest-growing products in that scope yet."

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            [
                "Which products grew fastest quarter over quarter?",
                "Which customers are driving the product growth?",
                "Which regions are buying the fastest-growing products?",
                "Which customers have the highest discount rates?",
            ],
            sales_rep_questions=[
                "Which of my customers are driving the product growth?",
                "Which of my products grew fastest quarter over quarter?",
                "Which customers have the highest discount rates?",
                "Which customers drive most of my revenue?",
            ],
        ),
    )
