from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Employee, SalesRecord
from ..scope_resolver import apply_scopes
from .common import int_number, role_based_questions, round_number, tool_response


def get_region_team_performance(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    base_query = apply_scopes(db.query(SalesRecord), scope, user)

    manager_region_rows = (
        base_query.with_entities(
            SalesRecord.region,
            SalesRecord.sales_manager,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("revenue"),
            func.count().label("invoices"),
        )
        .group_by(SalesRecord.region, SalesRecord.sales_manager)
        .order_by(func.sum(SalesRecord.total_revenue).desc(), SalesRecord.region.asc())
        .all()
    )

    rep_region_rows = (
        base_query.with_entities(
            SalesRecord.region,
            SalesRecord.sales_rep,
            SalesRecord.sales_manager,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("revenue"),
            func.count().label("invoices"),
        )
        .group_by(SalesRecord.region, SalesRecord.sales_rep, SalesRecord.sales_manager)
        .order_by(func.sum(SalesRecord.total_revenue).desc(), SalesRecord.region.asc())
        .all()
    )

    rows: list[dict[str, object]] = []
    for region, manager, revenue, invoices in manager_region_rows:
        rows.append(
            {
                "view": "sales_manager_by_region",
                "region": region or "Unknown",
                "sales_manager": manager or "Unknown",
                "total_revenue": round_number(revenue),
                "invoice_count": int_number(invoices),
            }
        )
    for region, rep, manager, revenue, invoices in rep_region_rows:
        rows.append(
            {
                "view": "sales_rep_by_region",
                "region": region or "Unknown",
                "sales_rep": rep or "Unknown",
                "sales_manager": manager or "Unknown",
                "total_revenue": round_number(revenue),
                "invoice_count": int_number(invoices),
            }
        )

    if manager_region_rows:
        top_region, top_manager, top_revenue, top_invoices = manager_region_rows[0]
        answer = (
            f"{top_manager or 'Unknown'} leads {top_region or 'Unknown'} with "
            f"${round_number(top_revenue):,.2f} in revenue across {int_number(top_invoices)} invoices. "
            f"I included manager and rep performance by region."
        )
    else:
        answer = "I couldn't find any manager or rep regional performance data for that scope yet."

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            [
                "Which reps are leading within each region?",
                "Which managers are strongest in the Northeast?",
                "Which regions are strongest for each manager?",
                "Which reps are driving the most revenue?",
            ],
            sales_rep_questions=[
                "How am I performing in my region?",
                "Which customers are strongest in my region?",
                "Which products are strongest in my region?",
                "How do my delivery times look in this region?",
            ],
        ),
    )


def get_org_performance(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    effective_scope = dict(scope)
    requested_top_manager = effective_scope.get("sales_manager") == "__top_manager__"
    if requested_top_manager:
        effective_scope.pop("sales_manager", None)

    base_query = apply_scopes(db.query(SalesRecord), effective_scope, user)

    manager_rows = (
        base_query.with_entities(
            SalesRecord.sales_manager,
            SalesRecord.regional_director,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("revenue"),
            func.count().label("invoices"),
            func.count(func.distinct(SalesRecord.sales_rep)).label("rep_count"),
        )
        .group_by(SalesRecord.sales_manager, SalesRecord.regional_director)
        .order_by(func.sum(SalesRecord.total_revenue).desc())
        .all()
    )

    selected_manager = None
    if requested_top_manager and manager_rows:
        selected_manager = manager_rows[0][0]
        rep_query = base_query.filter(SalesRecord.sales_manager == selected_manager)
    else:
        selected_manager = effective_scope.get("sales_manager")
        rep_query = base_query

    rep_rows = (
        rep_query.with_entities(
            SalesRecord.sales_manager,
            SalesRecord.sales_rep,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("revenue"),
            func.count().label("invoices"),
        )
        .group_by(SalesRecord.sales_manager, SalesRecord.sales_rep)
        .order_by(SalesRecord.sales_manager.asc(), func.sum(SalesRecord.total_revenue).desc())
        .all()
    )

    rows: list[dict[str, object]] = []

    for manager, director, revenue, invoices, rep_count in manager_rows:
        rows.append(
            {
                "view": "manager_org_summary",
                "sales_manager": manager or "Unknown",
                "regional_director": director or "Unknown",
                "total_revenue": round_number(revenue),
                "invoice_count": int_number(invoices),
                "rep_count": int_number(rep_count),
            }
        )

    for manager, rep, revenue, invoices in rep_rows:
        rows.append(
            {
                "view": "rep_org_detail",
                "sales_manager": manager or "Unknown",
                "sales_rep": rep or "Unknown",
                "total_revenue": round_number(revenue),
                "invoice_count": int_number(invoices),
            }
        )

    if manager_rows:
        top_manager, _, top_manager_revenue, _, top_manager_rep_count = manager_rows[0]
        unique_reps = len({row[1] for row in rep_rows if row[1]})
        if requested_top_manager and selected_manager:
            answer = (
                f"{selected_manager} is the top manager in this scope with "
                f"${round_number(top_manager_revenue):,.2f} in revenue across {int_number(top_manager_rep_count)} reps. "
                f"I included the reps reporting under that manager."
            )
        else:
            answer = (
                f"I found {len(manager_rows)} managers and {unique_reps} reps in this reporting structure. "
                f"{top_manager or 'Unknown'} leads the org with ${round_number(top_manager_revenue):,.2f} in revenue "
                f"across {int_number(top_manager_rep_count)} reps."
            )
    else:
        answer = "I couldn't find any reporting-structure performance data for that scope yet."

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            [
                "Show reps under the top manager.",
                "Which reps are driving the most revenue?",
                "Which invoices are largest in this org?",
                "Which customers drive the most revenue?",
            ],
            sales_rep_questions=[
                "Show my revenue summary.",
                "How is my revenue trending by quarter?",
                "Which of my customers are strongest?",
                "What are my largest invoices?",
            ],
        ),
    )


def get_team_performance(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    base_query = apply_scopes(db.query(SalesRecord), scope, user)
    rep_rows = (
        base_query.with_entities(
            SalesRecord.sales_rep,
            SalesRecord.sales_manager,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("revenue"),
            func.count().label("deals"),
        )
        .group_by(SalesRecord.sales_rep, SalesRecord.sales_manager)
        .order_by(func.sum(SalesRecord.total_revenue).desc())
        .limit(10)
        .all()
    )
    manager_rows = (
        base_query.with_entities(
            SalesRecord.sales_manager,
            SalesRecord.regional_director,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("revenue"),
            func.count().label("deals"),
        )
        .group_by(SalesRecord.sales_manager, SalesRecord.regional_director)
        .order_by(func.sum(SalesRecord.total_revenue).desc())
        .limit(10)
        .all()
    )

    rows: list[dict[str, object]] = []
    for rep, manager, revenue, deals in rep_rows:
        rows.append(
            {
                "view": "revenue_by_sales_rep",
                "sales_rep": rep or "Unknown",
                "sales_manager": manager or "Unknown",
                "total_revenue": round_number(revenue),
                "invoice_count": int_number(deals),
            }
        )
    for manager, director, revenue, deals in manager_rows:
        rows.append(
            {
                "view": "revenue_by_sales_manager",
                "sales_manager": manager or "Unknown",
                "regional_director": director or "Unknown",
                "total_revenue": round_number(revenue),
                "invoice_count": int_number(deals),
            }
        )

    if scope.get("sales_rep") and rep_rows:
        lead_rep, lead_manager, lead_revenue, lead_deals = rep_rows[0]
        answer = (
            f"{lead_rep or 'Unknown'} generated ${round_number(lead_revenue):,.2f} "
            f"across {int_number(lead_deals)} invoices, reporting to {lead_manager or 'Unknown'}."
        )
    elif scope.get("sales_manager") and manager_rows:
        lead_manager, lead_director, lead_revenue, lead_deals = manager_rows[0]
        answer = (
            f"{lead_manager or 'Unknown'} generated ${round_number(lead_revenue):,.2f} "
            f"across {int_number(lead_deals)} invoices under {lead_director or 'Unknown'}."
        )
    elif rep_rows:
        lead_rep, lead_manager, lead_revenue, lead_deals = rep_rows[0]
        answer = (
            f"{lead_rep or 'Unknown'} is the top sales rep with ${round_number(lead_revenue):,.2f} "
            f"across {int_number(lead_deals)} invoices, reporting to {lead_manager or 'Unknown'}."
        )
    else:
        answer = "I couldn't find any team performance data for that scope yet."

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            [
                "Which reps are leading within each region?",
                "Which products drive the strongest rep performance?",
                "Which reps are closing the largest invoices?",
                "Which customers drive the most revenue?",
            ],
            sales_rep_questions=[
                "How is my revenue trending by quarter?",
                "Which products drive my strongest performance?",
                "Which of my invoices are the largest?",
                "Which customers are driving most of my revenue?",
            ],
        ),
    )


def team_summary(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    return get_team_performance(db, scope, user)
