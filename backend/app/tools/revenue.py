from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Employee, SalesRecord
from ..scope_resolver import apply_scopes
from .common import int_number, role_based_questions, round_number, tool_response


def _requested_scope_label(scope: dict[str, str]) -> str | None:
    for key, label in (
        ("sales_rep", "sales rep"),
        ("sales_manager", "sales manager"),
        ("regional_director", "regional director"),
        ("customer", "customer"),
        ("product", "product"),
        ("region", "region"),
    ):
        value = scope.get(key)
        if value:
            return f"{label} {value}"
    return None


def _parse_quarter(quarter: str | None) -> tuple[int, int] | None:
    if not quarter:
        return None
    try:
        quarter_part, year_part = quarter.upper().split("-")
        return int(year_part), int(quarter_part.removeprefix("Q"))
    except (ValueError, AttributeError):
        return None


def _previous_quarter(quarter: str | None) -> str | None:
    parsed = _parse_quarter(quarter)
    if parsed is None:
        return None
    year, quarter_number = parsed
    if quarter_number == 1:
        return f"Q4-{year - 1}"
    return f"Q{quarter_number - 1}-{year}"


def _growth_percent(current_value: float, previous_value: float) -> float | None:
    if previous_value == 0:
        return None
    return round_number(((current_value - previous_value) / previous_value) * 100, 2)


def _dimension_growth_rows(
    db: Session,
    scope: dict[str, str],
    user: Employee | None,
    dimension_column,
    view_name: str,
    label_key: str,
) -> tuple[str | None, str | None, list[dict[str, object]]]:
    current_quarter = scope.get("quarter")
    previous_quarter = _previous_quarter(current_quarter)

    if not current_quarter or not previous_quarter:
        return current_quarter, previous_quarter, []

    comparison_scope = dict(scope)
    comparison_scope.pop("quarter", None)
    base_query = apply_scopes(db.query(SalesRecord), comparison_scope, user)

    current_rows = (
        base_query.filter(SalesRecord.quarter == current_quarter)
        .with_entities(
            dimension_column,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("revenue"),
            func.count().label("invoice_count"),
        )
        .group_by(dimension_column)
        .all()
    )
    previous_rows = (
        base_query.filter(SalesRecord.quarter == previous_quarter)
        .with_entities(
            dimension_column,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("revenue"),
            func.count().label("invoice_count"),
        )
        .group_by(dimension_column)
        .all()
    )

    current_map = {key or "Unknown": (float(revenue or 0.0), int_number(invoice_count)) for key, revenue, invoice_count in current_rows}
    previous_map = {key or "Unknown": (float(revenue or 0.0), int_number(invoice_count)) for key, revenue, invoice_count in previous_rows}

    all_keys = set(current_map) | set(previous_map)
    rows: list[dict[str, object]] = []
    for key in all_keys:
        current_revenue, current_invoices = current_map.get(key, (0.0, 0))
        previous_revenue, previous_invoices = previous_map.get(key, (0.0, 0))
        revenue_delta = current_revenue - previous_revenue
        growth_percent = _growth_percent(current_revenue, previous_revenue)
        rows.append(
            {
                "view": view_name,
                label_key: key,
                "current_quarter": current_quarter,
                "previous_quarter": previous_quarter,
                "current_revenue": round_number(current_revenue),
                "previous_revenue": round_number(previous_revenue),
                "revenue_delta": round_number(revenue_delta),
                "revenue_growth_percent": growth_percent,
                "current_invoice_count": current_invoices,
                "previous_invoice_count": previous_invoices,
            }
        )

    rows.sort(
        key=lambda row: (
            -999999 if row["revenue_growth_percent"] is None else -float(row["revenue_growth_percent"]),
            -float(row["revenue_delta"]),
        )
    )
    return current_quarter, previous_quarter, rows[:10]


def get_growth_summary(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    current_quarter = scope.get("quarter")
    previous_quarter = _previous_quarter(current_quarter)

    if not current_quarter or not previous_quarter:
        return tool_response(
            "I need a valid quarter in scope before I can compare quarter-over-quarter growth.",
            [],
            [
                "Show me a revenue summary.",
                "Compare revenue by quarter.",
                "Which customers drive the most revenue?",
            ],
        )

    comparison_scope = dict(scope)
    comparison_scope.pop("quarter", None)
    base_query = apply_scopes(db.query(SalesRecord), comparison_scope, user)

    current_metrics = (
        base_query.filter(SalesRecord.quarter == current_quarter)
        .with_entities(
            func.count(),
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0),
            func.coalesce(func.sum(SalesRecord.units), 0),
            func.coalesce(func.avg(SalesRecord.total_revenue), 0.0),
        )
        .one()
    )
    previous_metrics = (
        base_query.filter(SalesRecord.quarter == previous_quarter)
        .with_entities(
            func.count(),
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0),
            func.coalesce(func.sum(SalesRecord.units), 0),
            func.coalesce(func.avg(SalesRecord.total_revenue), 0.0),
        )
        .one()
    )

    current_invoices, current_revenue, current_units, current_aiv = current_metrics
    previous_invoices, previous_revenue, previous_units, previous_aiv = previous_metrics

    revenue_growth = _growth_percent(float(current_revenue or 0), float(previous_revenue or 0))
    units_growth = _growth_percent(float(current_units or 0), float(previous_units or 0))
    invoice_growth = _growth_percent(float(current_invoices or 0), float(previous_invoices or 0))
    aiv_growth = _growth_percent(float(current_aiv or 0), float(previous_aiv or 0))

    rows = [
        {
            "view": "growth_summary",
            "current_quarter": current_quarter,
            "previous_quarter": previous_quarter,
            "current_revenue": round_number(current_revenue),
            "previous_revenue": round_number(previous_revenue),
            "revenue_growth_percent": revenue_growth,
            "invoice_growth_percent": invoice_growth,
            "units_growth_percent": units_growth,
            "average_invoice_value_growth_percent": aiv_growth,
        }
    ]

    if previous_revenue:
        answer = (
            f"Quarter-over-quarter for {current_quarter} versus {previous_quarter}, revenue is "
            f"{'up' if float(current_revenue or 0) >= float(previous_revenue or 0) else 'down'} "
            f"{abs(revenue_growth or 0):,.2f}%. Invoice count changed {invoice_growth or 0:,.2f}%, "
            f"units changed {units_growth or 0:,.2f}%, and average invoice value changed {aiv_growth or 0:,.2f}%."
        )
    else:
        answer = (
            f"I found {current_quarter} metrics, but there is no comparable revenue in {previous_quarter} "
            f"for a quarter-over-quarter growth calculation."
        )

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            [
                "Which customers drove the quarter-over-quarter change?",
                "Which products grew fastest quarter over quarter?",
                "Which regions improved versus last quarter?",
                "How is revenue trending by quarter?",
            ],
            sales_rep_questions=[
                "Which of my customers drove the quarter-over-quarter change?",
                "Which of my products grew fastest quarter over quarter?",
                "How did my average invoice value change versus last quarter?",
                "How is my revenue trending by quarter?",
            ],
        ),
    )


def get_product_growth_summary(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    current_quarter, previous_quarter, rows = _dimension_growth_rows(
        db,
        scope,
        user,
        SalesRecord.product,
        "product_growth",
        "product",
    )

    if rows:
        lead = rows[0]
        growth_text = (
            f"{lead['revenue_growth_percent']:,.2f}%"
            if lead["revenue_growth_percent"] is not None
            else "from a near-zero prior base"
        )
        answer = (
            f"Using {current_quarter} versus {previous_quarter}, {lead['product']} grew fastest quarter over quarter "
            f"with a revenue change of ${lead['revenue_delta']:,.2f} and growth of {growth_text}."
        )
    else:
        answer = "I couldn't find enough product growth data to compare quarter over quarter for that scope yet."

    return tool_response(
        answer,
        rows,
        [
            "Which customers drove the fastest-growing products?",
            "Which products declined versus last quarter?",
            "Which product categories are growing fastest?",
            "Which customers drive the most revenue?",
        ],
    )


def get_customer_growth_summary(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    current_quarter, previous_quarter, rows = _dimension_growth_rows(
        db,
        scope,
        user,
        SalesRecord.customer,
        "customer_growth",
        "customer",
    )

    if rows:
        lead = rows[0]
        growth_text = (
            f"{lead['revenue_growth_percent']:,.2f}%"
            if lead["revenue_growth_percent"] is not None
            else "from a near-zero prior base"
        )
        answer = (
            f"Using {current_quarter} versus {previous_quarter}, {lead['customer']} grew fastest quarter over quarter "
            f"with a revenue change of ${lead['revenue_delta']:,.2f} and growth of {growth_text}."
        )
    else:
        answer = "I couldn't find enough customer growth data to compare quarter over quarter for that scope yet."

    return tool_response(
        answer,
        rows,
        [
            "Which customers declined versus last quarter?",
            "Which customers are growing fastest quarter over quarter?",
            "Which products contribute the largest revenue share?",
            "How are the top customers trending by quarter?",
        ],
    )


def get_customer_decline_summary(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    current_quarter, previous_quarter, growth_rows = _dimension_growth_rows(
        db,
        scope,
        user,
        SalesRecord.customer,
        "customer_decline",
        "customer",
    )

    rows = sorted(
        growth_rows,
        key=lambda row: (
            float(row["revenue_delta"]),
            999999 if row["revenue_growth_percent"] is None else float(row["revenue_growth_percent"]),
        ),
    )[:10]

    if rows:
        lead = rows[0]
        if float(lead["revenue_delta"]) < 0:
            answer = (
                f"Using {current_quarter} versus {previous_quarter}, {lead['customer']} slowed the most, "
                f"with revenue down ${abs(float(lead['revenue_delta'])):,.2f}."
            )
        else:
            answer = (
                f"I did not find customer revenue declines from {previous_quarter} to {current_quarter}. "
                f"I included the customers with the smallest quarter-over-quarter gains instead."
            )
    else:
        answer = "I couldn't find enough customer data to identify quarter-over-quarter slowdowns for that scope yet."

    return tool_response(
        answer,
        rows,
        [
            "Which customers are growing fastest quarter over quarter?",
            "How are the top customers trending by quarter?",
            "Which products contribute the largest revenue share?",
            "Which customers have the highest discount rates?",
        ],
    )


def get_region_growth_summary(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    current_quarter, previous_quarter, rows = _dimension_growth_rows(
        db,
        scope,
        user,
        SalesRecord.region,
        "region_growth",
        "region",
    )

    if rows:
        lead = rows[0]
        growth_text = (
            f"{lead['revenue_growth_percent']:,.2f}%"
            if lead["revenue_growth_percent"] is not None
            else "from a near-zero prior base"
        )
        answer = (
            f"Using {current_quarter} versus {previous_quarter}, {lead['region']} improved fastest quarter over quarter "
            f"with a revenue change of ${lead['revenue_delta']:,.2f} and growth of {growth_text}."
        )
    else:
        answer = "I couldn't find enough regional growth data to compare quarter over quarter for that scope yet."

    return tool_response(
        answer,
        rows,
        [
            "Which regions declined versus last quarter?",
            "Which regions improved versus last quarter?",
            "Which regions are contributing the most revenue?",
            "Which customers drive the most revenue?",
        ],
    )


def get_contribution_summary(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    base_query = apply_scopes(db.query(SalesRecord), scope, user)
    total_revenue = float(
        base_query.with_entities(func.coalesce(func.sum(SalesRecord.total_revenue), 0.0)).scalar() or 0.0
    )

    customer_rows = (
        base_query.with_entities(
            SalesRecord.customer,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("revenue"),
        )
        .group_by(SalesRecord.customer)
        .order_by(func.sum(SalesRecord.total_revenue).desc())
        .limit(5)
        .all()
    )
    product_rows = (
        base_query.with_entities(
            SalesRecord.product,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("revenue"),
        )
        .group_by(SalesRecord.product)
        .order_by(func.sum(SalesRecord.total_revenue).desc())
        .limit(5)
        .all()
    )
    region_rows = (
        base_query.with_entities(
            SalesRecord.region,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("revenue"),
        )
        .group_by(SalesRecord.region)
        .order_by(func.sum(SalesRecord.total_revenue).desc())
        .limit(5)
        .all()
    )

    rows: list[dict[str, object]] = []
    top_customer_total = 0.0
    for customer, revenue in customer_rows:
        revenue_value = float(revenue or 0.0)
        top_customer_total += revenue_value
        rows.append(
            {
                "view": "contribution_by_customer",
                "customer": customer or "Unknown",
                "total_revenue": round_number(revenue_value),
                "contribution_percent": round_number((revenue_value / total_revenue) * 100) if total_revenue else 0.0,
            }
        )
    for product, revenue in product_rows:
        revenue_value = float(revenue or 0.0)
        rows.append(
            {
                "view": "contribution_by_product",
                "product": product or "Unknown",
                "total_revenue": round_number(revenue_value),
                "contribution_percent": round_number((revenue_value / total_revenue) * 100) if total_revenue else 0.0,
            }
        )
    for region, revenue in region_rows:
        revenue_value = float(revenue or 0.0)
        rows.append(
            {
                "view": "contribution_by_region",
                "region": region or "Unknown",
                "total_revenue": round_number(revenue_value),
                "contribution_percent": round_number((revenue_value / total_revenue) * 100) if total_revenue else 0.0,
            }
        )

    rows.append(
        {
            "view": "revenue_concentration",
            "total_revenue": round_number(total_revenue),
            "top_5_customer_share_percent": round_number((top_customer_total / total_revenue) * 100) if total_revenue else 0.0,
        }
    )

    if customer_rows:
        lead_customer, lead_customer_revenue = customer_rows[0]
        lead_share = (float(lead_customer_revenue or 0.0) / total_revenue) * 100 if total_revenue else 0.0
        answer = (
            f"{lead_customer or 'Unknown'} contributes {round_number(lead_share):,.2f}% of revenue in this scope. "
            f"I also included contribution share by customer, product, and region plus top-customer concentration."
        )
    else:
        answer = "I couldn't find enough revenue data to calculate contribution share for that scope yet."

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            [
                "Which customers create the most concentration risk?",
                "Which products contribute the largest revenue share?",
                "How concentrated is revenue across the top customers?",
                "Which regions are contributing the most revenue?",
            ],
            sales_rep_questions=[
                "Which of my customers create the most concentration risk?",
                "Which products contribute the largest share of my revenue?",
                "How concentrated is my revenue across top accounts?",
                "Which customers drive most of my revenue?",
            ],
        ),
    )


def get_pricing_summary(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    base_query = apply_scopes(db.query(SalesRecord), scope, user)
    metrics = base_query.with_entities(
        func.count(),
        func.coalesce(func.avg(SalesRecord.discount_percent), 0.0),
        func.coalesce(func.sum(SalesRecord.discount_amount), 0.0),
        func.coalesce(func.avg(SalesRecord.rebate_percent), 0.0),
        func.coalesce(func.sum(SalesRecord.rebate_amount), 0.0),
        func.coalesce(func.sum(SalesRecord.gross_revenue), 0.0),
        func.coalesce(func.sum(SalesRecord.total_revenue), 0.0),
    ).one()

    (
        invoice_count,
        average_discount_percent,
        total_discount_amount,
        average_rebate_percent,
        total_rebate_amount,
        gross_revenue,
        total_revenue,
    ) = metrics

    net_realization_percent = round_number((float(total_revenue or 0) / float(gross_revenue or 0)) * 100) if gross_revenue else 0.0

    customer_discount_rows = (
        base_query.with_entities(
            SalesRecord.customer,
            func.coalesce(func.avg(SalesRecord.discount_percent), 0.0).label("average_discount_percent"),
            func.coalesce(func.sum(SalesRecord.discount_amount), 0.0).label("total_discount_amount"),
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("total_revenue"),
        )
        .group_by(SalesRecord.customer)
        .order_by(func.avg(SalesRecord.discount_percent).desc())
        .limit(5)
        .all()
    )

    rows = [
        {
            "view": "pricing_summary",
            "invoice_count": int_number(invoice_count),
            "average_discount_percent": round_number(average_discount_percent),
            "total_discount_amount": round_number(total_discount_amount),
            "average_rebate_percent": round_number(average_rebate_percent),
            "total_rebate_amount": round_number(total_rebate_amount),
            "net_realization_percent": net_realization_percent,
        }
    ]
    rows.extend(
        [
            {
                "view": "customer_discount_profile",
                "customer": customer or "Unknown",
                "average_discount_percent": round_number(avg_discount),
                "total_discount_amount": round_number(discount_amount),
                "total_revenue": round_number(customer_revenue),
            }
            for customer, avg_discount, discount_amount, customer_revenue in customer_discount_rows
        ]
    )

    if invoice_count:
        answer = (
            f"Average discount is {round_number(average_discount_percent):,.2f}% and average rebate is "
            f"{round_number(average_rebate_percent):,.2f}% in this scope. Net realization is "
            f"{net_realization_percent:,.2f}%, with ${round_number(total_discount_amount):,.2f} in discounts "
            f"and ${round_number(total_rebate_amount):,.2f} in rebates."
        )
    else:
        answer = "I couldn't find enough pricing data to calculate discount and rebate metrics for that scope yet."

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            [
                "Which customers have the highest discount rates?",
                "Show me a revenue summary.",
                "What are the largest invoices in this scope?",
                "Which customers drive the most revenue?",
            ],
            sales_rep_questions=[
                "Which of my customers have the highest discount rates?",
                "Show me my revenue summary.",
                "What are my largest invoices?",
                "Which customers drive most of my revenue?",
            ],
        ),
    )


def get_revenue_summary(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    base_query = apply_scopes(db.query(SalesRecord), scope, user)
    totals = base_query.with_entities(
        func.count(),
        func.coalesce(func.sum(SalesRecord.total_revenue), 0.0),
        func.coalesce(func.sum(SalesRecord.gross_revenue), 0.0),
        func.coalesce(func.sum(SalesRecord.units), 0),
        func.coalesce(func.avg(SalesRecord.total_revenue), 0.0),
    ).one()

    invoice_count, total_revenue, gross_revenue, total_units, average_invoice_value = totals

    if int_number(invoice_count) == 0:
        requested_scope = _requested_scope_label(scope)
        if requested_scope:
            answer = (
                f"I couldn't find any revenue data for {requested_scope} within your current access scope."
            )
        else:
            answer = "I couldn't find any revenue data for that scope yet."

        return tool_response(
            answer,
            [],
            role_based_questions(
                user,
                [
                    "Show me a revenue summary.",
                    "How is revenue trending by quarter?",
                    "Who are the top customers?",
                ],
                sales_rep_questions=[
                    "Show me my revenue summary.",
                    "How is my revenue trending by quarter?",
                    "Which customers drive most of my revenue?",
                    "What are my largest invoices?",
                ],
            ),
        )

    rows = [
        {
            "metric": "revenue_summary",
            "invoice_count": int_number(invoice_count),
            "total_revenue": round_number(total_revenue),
            "gross_revenue": round_number(gross_revenue),
            "total_units": int_number(total_units),
            "average_invoice_value": round_number(average_invoice_value),
        }
    ]

    answer = (
        f"I found {int_number(invoice_count)} invoices totaling ${round_number(total_revenue):,.2f} in revenue. "
        f"Gross revenue is ${round_number(gross_revenue):,.2f}, total units are {int_number(total_units):,}, "
        f"and average invoice value is ${round_number(average_invoice_value):,.2f}."
    )

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            [
                "How is revenue trending by quarter?",
                "Which customers drive the most revenue?",
                "Which regions are contributing the most revenue?",
                "What are the largest invoices in this scope?",
            ],
            sales_rep_questions=[
                "How is my revenue trending by quarter?",
                "Which customers drive most of my revenue?",
                "Which products contribute most to my revenue?",
                "What are my largest invoices?",
            ],
        ),
    )


def get_revenue_trend(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    base_query = apply_scopes(db.query(SalesRecord), scope, user)

    quarter_rows = (
        base_query.with_entities(
            SalesRecord.quarter.label("period"),
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("total_revenue"),
        )
        .group_by(SalesRecord.quarter)
        .order_by(func.min(SalesRecord.invoice_date))
        .all()
    )

    month_key = func.strftime("%Y-%m", SalesRecord.invoice_date)
    month_rows = (
        base_query.with_entities(
            month_key.label("period"),
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("total_revenue"),
        )
        .group_by(month_key)
        .order_by(month_key)
        .all()
    )

    rows: list[dict[str, object]] = []
    for period, total_revenue in quarter_rows:
        rows.append(
            {
                "view": "revenue_by_quarter",
                "period": period or "Unknown",
                "total_revenue": round_number(total_revenue),
            }
        )
    for period, total_revenue in month_rows:
        rows.append(
            {
                "view": "revenue_by_month",
                "period": period or "Unknown",
                "total_revenue": round_number(total_revenue),
            }
        )

    if quarter_rows:
        top_quarter_period, top_quarter_revenue = max(quarter_rows, key=lambda row: float(row[1] or 0))
        answer = (
            f"Revenue trends are ready across {len(quarter_rows)} quarters and {len(month_rows)} months. "
            f"The strongest quarter is {top_quarter_period or 'Unknown'} at "
            f"${round_number(top_quarter_revenue):,.2f}."
        )
    else:
        answer = "I couldn't find any revenue trend data for that scope yet."

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            [
                "Which products contributed most to the strongest quarter?",
                "Which customers are driving the monthly trend?",
                "Which regions improved versus last quarter?",
                "What are the largest invoices in this scope?",
            ],
            sales_rep_questions=[
                "Which of my customers are driving the monthly trend?",
                "Which of my products contributed most to the strongest quarter?",
                "Which products contribute most to my revenue?",
                "What are my largest invoices this quarter?",
            ],
        ),
    )


def get_region_performance(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    base_query = apply_scopes(db.query(SalesRecord), scope, user)

    region_rows = (
        base_query.with_entities(
            SalesRecord.region,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("total_revenue"),
        )
        .group_by(SalesRecord.region)
        .order_by(func.sum(SalesRecord.total_revenue).desc())
        .all()
    )
    state_rows = (
        base_query.with_entities(
            SalesRecord.state,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("total_revenue"),
        )
        .group_by(SalesRecord.state)
        .order_by(func.sum(SalesRecord.total_revenue).desc())
        .limit(10)
        .all()
    )
    city_rows = (
        base_query.with_entities(
            SalesRecord.city,
            SalesRecord.state,
            func.coalesce(func.sum(SalesRecord.total_revenue), 0.0).label("total_revenue"),
        )
        .group_by(SalesRecord.city, SalesRecord.state)
        .order_by(func.sum(SalesRecord.total_revenue).desc())
        .limit(10)
        .all()
    )

    rows: list[dict[str, object]] = []
    for region, total_revenue in region_rows:
        rows.append({"view": "revenue_by_region", "region": region or "Unknown", "total_revenue": round_number(total_revenue)})
    for state, total_revenue in state_rows:
        rows.append({"view": "revenue_by_state", "state": state or "Unknown", "total_revenue": round_number(total_revenue)})
    for city, state, total_revenue in city_rows:
        rows.append(
            {
                "view": "revenue_by_city",
                "city": city or "Unknown",
                "state": state or "Unknown",
                "total_revenue": round_number(total_revenue),
            }
        )

    if region_rows:
        best_region_name, best_region_revenue = region_rows[0]
        answer = (
            f"{best_region_name or 'Unknown'} is the top region at "
            f"${round_number(best_region_revenue):,.2f}. I also included revenue by state and city."
        )
    else:
        answer = "I couldn't find any regional performance data for that scope yet."

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            [
                "Which sales managers lead the top-performing regions?",
                "Which customers are strongest in the top states?",
                "Which products are strongest in the top regions?",
                "Which regions improved versus last quarter?",
            ],
            sales_rep_questions=[
                "Which of my customers are strongest in this region?",
                "Which products are strongest in my territory?",
                "Which regions improved versus last quarter?",
                "What are the largest invoices in this area?",
            ],
        ),
    )


def get_invoice_summary(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    base_query = apply_scopes(db.query(SalesRecord), scope, user)
    metrics = base_query.with_entities(
        func.count(),
        func.coalesce(func.avg(SalesRecord.total_revenue), 0.0),
    ).one()
    invoice_count, average_invoice_value = metrics

    largest_invoices = (
        base_query.with_entities(
            SalesRecord.invoice_number,
            SalesRecord.invoice_date,
            SalesRecord.customer,
            SalesRecord.product,
            SalesRecord.total_revenue,
        )
        .order_by(SalesRecord.total_revenue.desc())
        .limit(10)
        .all()
    )

    rows = [
        {
            "view": "invoice_summary",
            "invoice_count": int_number(invoice_count),
            "average_invoice_value": round_number(average_invoice_value),
        }
    ]
    rows.extend(
        [
            {
                "view": "largest_invoice",
                "invoice_number": invoice_number,
                "invoice_date": str(invoice_date) if invoice_date else None,
                "customer": customer or "Unknown",
                "product": product or "Unknown",
                "total_revenue": round_number(total_revenue),
            }
            for invoice_number, invoice_date, customer, product, total_revenue in largest_invoices
        ]
    )

    if largest_invoices:
        lead_invoice_number, _, _, _, lead_total_revenue = largest_invoices[0]
        answer = (
            f"There are {int_number(invoice_count)} invoices in scope with an average value of "
            f"${round_number(average_invoice_value):,.2f}. The largest invoice is {lead_invoice_number} "
            f"for ${round_number(lead_total_revenue):,.2f}."
        )
    else:
        answer = "I couldn't find any invoice data for that scope yet."

    return tool_response(
        answer,
        rows,
        role_based_questions(
            user,
            [
                "Which customers account for the largest invoices?",
                "Which products contribute the most revenue?",
                "Which sales reps own the largest invoices?",
                "Which regions are contributing the most revenue?",
            ],
            sales_rep_questions=[
                "Which of my customers account for the largest invoices?",
                "Which products contribute most to my revenue?",
                "Which accounts are tied to my highest-value deals?",
                "How is my revenue trending by quarter?",
            ],
        ),
    )


def revenue_summary(db: Session, scope: dict[str, str], user: Employee | None = None) -> dict:
    return get_revenue_summary(db, scope, user)
