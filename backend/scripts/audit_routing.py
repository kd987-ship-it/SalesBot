from __future__ import annotations

import ast
import sys
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.orchestrator import route_tool  # noqa: E402


def collect_question_literals() -> list[str]:
    questions: set[str] = set()
    for path in (BACKEND_ROOT / "app" / "tools").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and "?" in node.value:
                question = node.value.strip()
                if len(question) > 8:
                    questions.add(question)
    return sorted(questions)


def main() -> int:
    questions = collect_question_literals()
    misses: list[str] = []

    for question in questions:
        route = route_tool(question, {})
        if route is None:
            misses.append(question)
            print(f"MISS :: {question}")
        else:
            tool_name, _ = route
            print(f"OK {tool_name} :: {question}")

    print()
    print(f"Checked {len(questions)} suggested questions.")
    print(f"Missing routes: {len(misses)}")
    return 1 if misses else 0


if __name__ == "__main__":
    raise SystemExit(main())
