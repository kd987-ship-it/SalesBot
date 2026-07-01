from typing import Any

from ..models import Employee


def round_number(value: Any, digits: int = 2) -> float:
    return round(float(value or 0), digits)


def int_number(value: Any) -> int:
    return int(value or 0)


def get_user_role(user: Employee | None) -> str:
    return (user.role or "").upper() if user else ""


def role_based_questions(
    user: Employee | None,
    default_questions: list[str],
    sales_rep_questions: list[str] | None = None,
    sales_manager_questions: list[str] | None = None,
) -> list[str]:
    role = get_user_role(user)

    if role == "SALES_REP" and sales_rep_questions:
        return sales_rep_questions
    if role == "SALES_MANAGER" and sales_manager_questions:
        return sales_manager_questions
    return default_questions


def tool_response(answer: str, rows: list[dict[str, Any]], suggested_questions: list[str]) -> dict[str, Any]:
    deduped_questions = list(dict.fromkeys(suggested_questions))[:4]
    return {
        "answer": answer,
        "rows": rows,
        "suggested_questions": deduped_questions,
    }
