from collections.abc import Callable

from sqlalchemy.orm import Session

from .models import Employee
from .scope_resolver import get_latest_quarter, resolve_scope
from .tools.briefing import get_morning_briefing
from .tools.customers import (
    get_customer_trend,
    get_customers_for_fastest_growing_products,
    get_top_customers,
)
from .tools.delivery import get_delivery_performance
from .tools.products import get_product_performance
from .tools.revenue import (
    get_contribution_summary,
    get_customer_decline_summary,
    get_customer_growth_summary,
    get_growth_summary,
    get_invoice_summary,
    get_pricing_summary,
    get_product_growth_summary,
    get_region_performance,
    get_region_growth_summary,
    get_revenue_summary,
    get_revenue_trend,
)
from .tools.team import get_org_performance, get_region_team_performance, get_team_performance

DEFAULT_REPLY = (
    "I can route questions about revenue summaries, trends, customers, products, team performance, "
    "regional performance, invoices, and delivery performance."
)

QUARTERLESS_KEYWORDS = (
    "all time",
    "overall",
    "across all quarters",
    "all quarters",
    "full year",
    "trailing 4q",
    "trailing four quarters",
)


def _has_any_keyword(message: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword in message for keyword in keywords)


def route_tool(message: str, scope: dict[str, str] | None = None) -> tuple[str, Callable] | None:
    lowered = message.lower()
    scope = scope or {}

    has_product_intent = _has_any_keyword(lowered, ("product", "products", "category", "categories"))
    has_customer_context = _has_any_keyword(lowered, ("customer", "customers", "account", "accounts"))
    has_delivery_intent = _has_any_keyword(
        lowered,
        ("delivery", "deliveries", "delivered", "shipping", "shipment", "shipments", "delayed"),
    )
    has_invoice_intent = _has_any_keyword(lowered, ("invoice", "invoices", "order", "orders", "deal", "deals"))
    has_team_intent = _has_any_keyword(lowered, ("team", "rep", "reps", "manager", "managers", "sales reps"))
    has_region_intent = _has_any_keyword(
        lowered,
        ("region", "regions", "state", "states", "city", "cities", "territory", "territories", "area"),
    )
    has_pricing_intent = _has_any_keyword(
        lowered,
        ("discount", "rebate", "realization", "pricing", "margin", "pricing pressure"),
    )
    has_concentration_intent = _has_any_keyword(
        lowered,
        ("contribution", "share", "concentration", "mix", "dependent", "overdependent", "diversify", "small set"),
    )
    has_trend_intent = _has_any_keyword(
        lowered,
        ("trend", "trending", "compare", "quarter", "month", "over time", "monthly"),
    )
    has_growth_intent = _has_any_keyword(
        lowered,
        (
            "growth",
            "growing",
            "grew",
            "qoq",
            "quarter over quarter",
            "versus last quarter",
            "vs last quarter",
            "declined",
            "decline",
            "slowing",
            "slowing down",
            "improved",
            "improve",
        ),
    )
    has_decline_intent = _has_any_keyword(
        lowered,
        ("declined", "decline", "slowing", "slowing down", "slowdown", "slowdowns", "down versus"),
    )
    has_employee_scope = any(scope.get(key) for key in ("sales_rep", "sales_manager", "regional_director"))
    has_focus_intent = _has_any_keyword(
        lowered,
        ("focus on next", "focus next", "need attention", "should i focus on", "pay attention", "focus on", "focus first"),
    )
    has_risk_intent = _has_any_keyword(
        lowered,
        ("risk", "risks", "at risk", "biggest risks"),
    )
    has_summary_intent = _has_any_keyword(
        lowered,
        ("summary", "summarize", "overview", "recap"),
    )

    if has_risk_intent and has_concentration_intent:
        return "get_contribution_summary", get_contribution_summary

    if has_risk_intent and has_pricing_intent:
        return "get_pricing_summary", get_pricing_summary

    if has_focus_intent and has_growth_intent:
        if has_product_intent:
            return "get_product_growth_summary", get_product_growth_summary
        if has_customer_context or scope.get("customer"):
            return "get_customer_growth_summary", get_customer_growth_summary
        if has_region_intent or scope.get("region"):
            return "get_region_growth_summary", get_region_growth_summary
        return "get_growth_summary", get_growth_summary

    if has_focus_intent and has_delivery_intent:
        return "get_delivery_performance", get_delivery_performance

    if has_focus_intent and has_invoice_intent:
        return "get_invoice_summary", get_invoice_summary

    if has_focus_intent and has_product_intent:
        return "get_product_performance", get_product_performance

    if has_focus_intent and has_customer_context:
        return "get_top_customers", get_top_customers

    if has_focus_intent and has_region_intent:
        return "get_region_performance", get_region_performance

    if has_focus_intent:
        return "get_morning_briefing", get_morning_briefing

    if has_summary_intent:
        if has_product_intent:
            return "get_product_performance", get_product_performance
        if has_customer_context or scope.get("customer"):
            return "get_top_customers", get_top_customers
        if has_team_intent:
            return "get_team_performance", get_team_performance
        if has_region_intent:
            return "get_region_performance", get_region_performance
        if has_invoice_intent:
            return "get_invoice_summary", get_invoice_summary
        if has_delivery_intent:
            return "get_delivery_performance", get_delivery_performance
        return "get_morning_briefing", get_morning_briefing

    if ("performance of" in lowered or "performance for" in lowered) and has_employee_scope:
        return "get_team_performance", get_team_performance

    if lowered.startswith("which customers") and _has_any_keyword(lowered, ("fastest-growing products", "fastest growing products")):
        return "get_customers_for_fastest_growing_products", get_customers_for_fastest_growing_products

    if has_customer_context and has_decline_intent:
        return "get_customer_decline_summary", get_customer_decline_summary

    if has_concentration_intent:
        return "get_contribution_summary", get_contribution_summary

    if has_pricing_intent:
        return "get_pricing_summary", get_pricing_summary

    if has_growth_intent:
        if has_product_intent:
            return "get_product_growth_summary", get_product_growth_summary
        if has_customer_context or scope.get("customer"):
            return "get_customer_growth_summary", get_customer_growth_summary
        if has_region_intent or scope.get("region"):
            return "get_region_growth_summary", get_region_growth_summary
        if has_team_intent:
            return "get_team_performance", get_team_performance
        return "get_growth_summary", get_growth_summary

    if has_customer_context and has_trend_intent:
        return "get_customer_trend", get_customer_trend

    if has_team_intent and (has_region_intent or scope.get("region")):
        return "get_region_team_performance", get_region_team_performance

    if lowered.startswith("which customers") and (has_product_intent or scope.get("product")):
        return "get_top_customers", get_top_customers

    if has_product_intent and (has_customer_context or scope.get("customer")):
        return "get_product_performance", get_product_performance

    routing_rules: list[tuple[tuple[str, ...], str, Callable]] = [
        (
            ("morning briefing", "briefing", "executive summary", "what should i focus on", "what should i pay attention to"),
            "get_morning_briefing",
            get_morning_briefing,
        ),
        (
            ("org performance", "my org", "reporting structure", "show reps under", "reps under", "org view"),
            "get_org_performance",
            get_org_performance,
        ),
        (("delivery", "deliveries", "delivered", "shipping", "shipment", "shipments", "delayed"), "get_delivery_performance", get_delivery_performance),
        (("invoice", "invoices", "order", "orders", "deal", "deals"), "get_invoice_summary", get_invoice_summary),
        (("region", "regions", "state", "states", "city", "cities", "territory", "territories", "area"), "get_region_performance", get_region_performance),
        (("team", "rep", "reps", "manager", "managers", "outperforming", "underperforming", "behind"), "get_team_performance", get_team_performance),
        (("customer", "customers", "account", "accounts", "top customer", "top customers"), "get_top_customers", get_top_customers),
        (("product", "category"), "get_product_performance", get_product_performance),
        (("trend", "trending", "compare", "quarter", "month", "over time", "monthly"), "get_revenue_trend", get_revenue_trend),
        (("total sales", "revenue", "sales"), "get_revenue_summary", get_revenue_summary),
    ]

    for keywords, tool_name, tool_fn in routing_rules:
        if _has_any_keyword(lowered, keywords):
            return tool_name, tool_fn

    return None


def _should_default_to_latest_quarter(message: str, tool_name: str, scope: dict[str, str]) -> bool:
    lowered = message.lower()

    if scope.get("quarter"):
        return False
    if tool_name == "get_revenue_trend":
        return False
    if any(keyword in lowered for keyword in QUARTERLESS_KEYWORDS):
        return False
    return True


def handle_chat(message: str, db: Session, user: Employee | None = None) -> dict:
    scope = resolve_scope(message, db)
    route = route_tool(message, scope)

    if route is None:
        if "risk" in message.lower() or "risks" in message.lower():
            return {
                "answer": (
                    "I don't have a dedicated risk analysis tool yet. I can show concentration, pricing, "
                    "delivery, invoice, or growth views that help investigate risk."
                ),
                "rows": [],
                "suggested_questions": [
                    "How concentrated is revenue across the top customers?",
                    "Which customers have the highest discount rates?",
                    "Which customers have the slowest deliveries?",
                ],
            }

        return {
            "answer": DEFAULT_REPLY,
            "rows": [],
            "suggested_questions": [
                "Show me a revenue summary.",
                "Compare revenue by quarter.",
                "Who are the top customers?",
                "Give me my morning briefing.",
            ],
        }

    tool_name, tool_fn = route
    defaulted_latest_quarter = False
    latest_quarter = None
    if _should_default_to_latest_quarter(message, tool_name, scope):
        latest_quarter = get_latest_quarter(db)
        if latest_quarter:
            scope["quarter"] = latest_quarter
            defaulted_latest_quarter = True

    tool_result = tool_fn(db, scope, user)
    if defaulted_latest_quarter and tool_result.get("answer"):
        tool_result["answer"] = f"Using the latest quarter ({latest_quarter}). {tool_result['answer']}"
    return tool_result
