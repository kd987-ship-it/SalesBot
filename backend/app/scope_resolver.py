import re

from sqlalchemy import func
from sqlalchemy.orm import Query, Session

from .models import Employee, SalesRecord


def _extract_match(message: str, pattern: str) -> str | None:
    match = re.search(pattern, message, flags=re.IGNORECASE)
    if not match:
        return None
    return match.group(1).strip(" .,!?\n\t")


def _apply_employee_scope(scope: dict[str, str], employee: Employee | None) -> None:
    if employee is None:
        return

    role = (employee.role or "").upper()
    if role == "SALES_REP":
        scope["sales_rep"] = employee.name
    elif role == "SALES_MANAGER":
        scope["sales_manager"] = employee.name
    elif role == "REGIONAL_DIRECTOR":
        scope["regional_director"] = employee.name


def _find_employee_by_name(db: Session, name: str) -> Employee | None:
    employee = (
        db.query(Employee)
        .filter(func.lower(Employee.name) == name.lower())
        .first()
    )
    if employee is None:
        employee = (
            db.query(Employee)
            .filter(Employee.name.ilike(f"%{name}%"))
            .first()
        )
    return employee


def _quarter_sort_key(value: str) -> tuple[int, int]:
    match = re.fullmatch(r"Q([1-4])-(\d{4})", value or "", flags=re.IGNORECASE)
    if not match:
        return (0, 0)
    quarter_number = int(match.group(1))
    year = int(match.group(2))
    return (year, quarter_number)


def resolve_scope(message: str, db: Session) -> dict[str, str]:
    scope: dict[str, str] = {}
    lowered_message = message.lower()

    quarter = _extract_match(message, r"\b(Q[1-4]-\d{4})\b")
    if quarter:
        scope["quarter"] = quarter.upper()

    region = _extract_match(message, r"\b(?:in|for|within)\s+(West|Midwest|South|Northeast)\b")
    if region:
        scope["region"] = region.title()

    state = _extract_match(message, r"\bstate\s+([A-Z]{2})\b")
    if state:
        scope["state"] = state.upper()

    for field_name, label in (
        ("customer", "customer"),
        ("product_category", "category"),
        ("sales_rep", "rep"),
        ("sales_manager", "manager"),
    ):
        value = _extract_match(message, rf"\b{label}\s+([A-Za-z0-9&\-' ]+)")
        if value:
            scope[field_name] = value

    if "sales_manager" not in scope:
        if "under the top manager" in lowered_message or "under top manager" in lowered_message:
            scope["sales_manager"] = "__top_manager__"

    if "sales_manager" not in scope:
        manager_name = _extract_match(message, r"\bunder\s+([A-Za-z0-9&\-' ]+)")
        if manager_name:
            scope["sales_manager"] = manager_name

    if "region" not in scope:
        known_regions = [row[0] for row in db.query(func.distinct(SalesRecord.region)).all() if row[0]]
        for known_region in known_regions:
            if known_region.lower() in lowered_message:
                scope["region"] = known_region
                break

    if "customer" not in scope:
        known_customers = [row[0] for row in db.query(func.distinct(SalesRecord.customer)).all() if row[0]]
        for known_customer in known_customers:
            if known_customer.lower() in lowered_message:
                scope["customer"] = known_customer
                break

    if not any(scope.get(key) for key in ("sales_rep", "sales_manager", "regional_director")):
        performance_name = _extract_match(message, r"\bperformance\s+(?:of|for)\s+([A-Za-z][A-Za-z .'\-]+)")
        if performance_name:
            employee = _find_employee_by_name(db, performance_name)
            _apply_employee_scope(scope, employee)

    if not any(scope.get(key) for key in ("sales_rep", "sales_manager", "regional_director")):
        employees = db.query(Employee.name, Employee.role).all()
        for employee_name, employee_role in employees:
            if not employee_name or employee_name.lower() not in lowered_message:
                continue
            if employee_role and employee_role.upper() in {"SALES_REP", "SALES_MANAGER", "REGIONAL_DIRECTOR"}:
                _apply_employee_scope(scope, _find_employee_by_name(db, employee_name))
                break

    if "product" not in scope:
        known_products = [row[0] for row in db.query(func.distinct(SalesRecord.product)).all() if row[0]]
        for known_product in known_products:
            if known_product.lower() in lowered_message:
                scope["product"] = known_product
                break

    return scope


def get_latest_quarter(db: Session) -> str | None:
    quarter_values = [
        row[0]
        for row in db.query(func.distinct(SalesRecord.quarter)).all()
        if row[0]
    ]
    if not quarter_values:
        return None
    return max(quarter_values, key=_quarter_sort_key)


def get_scope_filter(user: Employee | None) -> dict[str, str]:
    if user is None:
        return {}

    role = (user.role or "").upper()
    name = user.name

    if role == "SALES_REP":
        return {"sales_rep": name}
    if role == "SALES_MANAGER":
        return {"sales_manager": name}
    if role == "REGIONAL_DIRECTOR":
        return {"regional_director": name}
    return {}


def apply_scope_filter(query: Query, user: Employee | None) -> Query:
    scope_filter = get_scope_filter(user)

    if scope_filter.get("sales_rep"):
        query = query.filter(SalesRecord.sales_rep == scope_filter["sales_rep"])
    if scope_filter.get("sales_manager"):
        query = query.filter(SalesRecord.sales_manager == scope_filter["sales_manager"])
    if scope_filter.get("regional_director"):
        query = query.filter(SalesRecord.regional_director == scope_filter["regional_director"])

    return query


def apply_scope(query: Query, scope: dict[str, str]) -> Query:
    if scope.get("quarter"):
        query = query.filter(SalesRecord.quarter == scope["quarter"])
    if scope.get("region"):
        query = query.filter(SalesRecord.region == scope["region"])
    if scope.get("state"):
        query = query.filter(SalesRecord.state == scope["state"])
    if scope.get("customer"):
        query = query.filter(SalesRecord.customer.ilike(f"%{scope['customer']}%"))
    if scope.get("product"):
        query = query.filter(SalesRecord.product.ilike(f"%{scope['product']}%"))
    if scope.get("product_category"):
        query = query.filter(SalesRecord.product_category.ilike(f"%{scope['product_category']}%"))
    if scope.get("sales_rep"):
        query = query.filter(SalesRecord.sales_rep.ilike(f"%{scope['sales_rep']}%"))
    if scope.get("sales_manager"):
        query = query.filter(SalesRecord.sales_manager.ilike(f"%{scope['sales_manager']}%"))
    return query


def apply_scopes(query: Query, scope: dict[str, str], user: Employee | None) -> Query:
    query = apply_scope_filter(query, user)
    return apply_scope(query, scope)
