from sqlalchemy.orm import Session

from ..models import Employee
from .common import role_based_questions, round_number, tool_response
from .customers import get_top_customers
from .delivery import get_delivery_performance
from .revenue import (
    get_invoice_summary,
    get_region_performance,
    get_revenue_summary,
    get_revenue_trend,
)
from .team import get_team_performance


def _first_row(rows: list[dict], key: str, value: str | None = None) -> dict:
    for row in rows:
        if row.get(key) == value or (value is None and key in row):
            return row
    return {}


def get_morning_briefing(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    revenue = get_revenue_summary(db, scope, user)
    trend = get_revenue_trend(db, scope, user)
    customers = get_top_customers(db, scope, user)
    team = get_team_performance(db, scope, user)
    regions = get_region_performance(db, scope, user)
    invoices = get_invoice_summary(db, scope, user)
    delivery = get_delivery_performance(db, scope, user)

    revenue_row = revenue["rows"][0] if revenue["rows"] else {}
    top_customer = customers["rows"][0] if customers["rows"] else {}
    top_rep = _first_row(team["rows"], "view", "revenue_by_sales_rep")
    top_region = _first_row(regions["rows"], "view", "revenue_by_region")
    largest_invoice = _first_row(invoices["rows"], "view", "largest_invoice")
    delivery_summary = _first_row(delivery["rows"], "view", "delivery_summary")

    strongest_quarter = {}
    quarter_rows = [row for row in trend["rows"] if row.get("view") == "revenue_by_quarter"]
    if quarter_rows:
        strongest_quarter = max(
            quarter_rows,
            key=lambda row: float(row.get("total_revenue") or 0),
        )

    highlights: list[dict[str, object]] = []

    if revenue_row:
        highlights.append(
            {
                "section": "revenue",
                "metric": "total_revenue",
                "value": revenue_row.get("total_revenue"),
                "invoice_count": revenue_row.get("invoice_count"),
                "average_invoice_value": revenue_row.get("average_invoice_value"),
            }
        )

    if strongest_quarter:
        highlights.append(
            {
                "section": "trend",
                "metric": "strongest_quarter",
                "period": strongest_quarter.get("period"),
                "value": strongest_quarter.get("total_revenue"),
            }
        )

    if top_customer:
        highlights.append(
            {
                "section": "customer",
                "metric": "top_customer",
                "customer": top_customer.get("customer"),
                "value": top_customer.get("total_revenue"),
                "invoice_count": top_customer.get("invoice_count"),
            }
        )

    if top_rep:
        highlights.append(
            {
                "section": "team",
                "metric": "top_sales_rep",
                "sales_rep": top_rep.get("sales_rep"),
                "sales_manager": top_rep.get("sales_manager"),
                "value": top_rep.get("total_revenue"),
            }
        )

    if top_region:
        highlights.append(
            {
                "section": "region",
                "metric": "top_region",
                "region": top_region.get("region"),
                "value": top_region.get("total_revenue"),
            }
        )

    if largest_invoice:
        highlights.append(
            {
                "section": "invoice",
                "metric": "largest_invoice",
                "invoice_number": largest_invoice.get("invoice_number"),
                "customer": largest_invoice.get("customer"),
                "value": largest_invoice.get("total_revenue"),
            }
        )

    if delivery_summary:
        highlights.append(
            {
                "section": "delivery",
                "metric": "average_delivery_days",
                "value": delivery_summary.get("average_delivery_days"),
                "invoice_count": delivery_summary.get("invoice_count"),
            }
        )

    if not highlights:
        return tool_response(
            "I couldn't find enough data to prepare a morning briefing for this scope yet.",
            [],
            [
                "Show me a revenue summary.",
                "Who are the top customers?",
                "How is revenue trending by quarter?",
            ],
        )

    summary_lines = ["Morning briefing:"]

    total_revenue = revenue_row.get("total_revenue")
    if total_revenue is not None:
        invoice_count = revenue_row.get("invoice_count")
        invoice_text = f" across {int(invoice_count):,} invoices" if invoice_count is not None else ""
        summary_lines.append(f"- Revenue: ${round_number(total_revenue):,.2f}{invoice_text}.")

    if top_customer.get("customer"):
        summary_lines.append(
            f"- Top customer: {top_customer['customer']} at ${round_number(top_customer.get('total_revenue')):,.2f}."
        )

    if top_rep.get("sales_rep"):
        summary_lines.append(
            f"- Top rep: {top_rep['sales_rep']} with ${round_number(top_rep.get('total_revenue')):,.2f}."
        )

    if top_region.get("region"):
        summary_lines.append(
            f"- Top region: {top_region['region']} at ${round_number(top_region.get('total_revenue')):,.2f}."
        )

    if largest_invoice.get("invoice_number"):
        summary_lines.append(
            f"- Largest invoice: {largest_invoice['invoice_number']} for ${round_number(largest_invoice.get('total_revenue')):,.2f}."
        )

    if delivery_summary.get("average_delivery_days") is not None:
        summary_lines.append(
            f"- Delivery: average delivery time is {round_number(delivery_summary.get('average_delivery_days')):,.2f} days."
        )

    answer = "\n".join(summary_lines)

    return tool_response(
        answer,
        highlights,
        role_based_questions(
            user,
            [
                "Which customers drive the most revenue?",
                "What are the largest invoices in this scope?",
                "How are delivery times impacting this scope?",
                "Which regions are contributing the most revenue?",
            ],
            sales_rep_questions=[
                "What are my largest invoices right now?",
                "How are my delivery times impacting my accounts?",
                "Which customers drive most of my revenue?",
                "How is my revenue trending this quarter?",
            ],
        ),
    )
