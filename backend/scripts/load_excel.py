from pathlib import Path
import re
import sqlite3

import pandas as pd


BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent
EXCEL_PATH = PROJECT_DIR / "data" / "Apex_Dynamics_Sales_Trailing4Q.xlsx"
DB_PATH = BACKEND_DIR / "sales_copilot.db"
TABLE_NAME = "sales_transactions"
EMPLOYEES_TABLE_NAME = "employees"
DATE_COLUMNS = ("order_date", "invoice_date", "delivery_date")
INDEX_COLUMNS = (
    "sales_rep",
    "sales_manager",
    "regional_director",
    "region",
    "quarter",
    "customer",
    "product",
)
ROLE_MAP = {
    "sales_rep": "SALES_REP",
    "sales_manager": "SALES_MANAGER",
    "regional_director": "REGIONAL_DIRECTOR",
}
COLUMN_RENAMES = {
    "invoice": "invoice_number",
    "discount": "discount_percent",
    "discount_amt": "discount_amount",
    "rebate": "rebate_percent",
    "rebate_amt": "rebate_amount",
}


def to_snake_case(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[%#$()]+", "", value)
    value = re.sub(r"[^a-z0-9]+", "_", value)
    return value.strip("_")


def load_workbook() -> pd.DataFrame:
    if not EXCEL_PATH.exists():
        raise FileNotFoundError(f"Excel file not found: {EXCEL_PATH}")

    frame = pd.read_excel(EXCEL_PATH, engine="openpyxl")
    frame = frame.dropna(how="all").copy()
    frame.columns = [to_snake_case(str(column)) for column in frame.columns]
    frame = frame.rename(columns=COLUMN_RENAMES)
    frame.insert(0, "id", range(1, len(frame) + 1))

    for column in DATE_COLUMNS:
        if column in frame.columns:
            frame[column] = pd.to_datetime(frame[column], errors="coerce")

    frame = frame.where(pd.notnull(frame), None)
    return frame


def demo_email(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", ".", name.strip().lower())
    slug = re.sub(r"\.+", ".", slug).strip(".")
    return f"{slug}@apexdemo.com"


def build_employees(frame: pd.DataFrame) -> pd.DataFrame:
    employees_by_email: dict[str, dict] = {}

    role_configs = (
        ("sales_rep", "sales_manager", "regional_director"),
        ("sales_manager", None, "regional_director"),
        ("regional_director", None, None),
    )

    for role_column, manager_column, director_column in role_configs:
        required_columns = [role_column, "region"]
        if manager_column:
            required_columns.append(manager_column)
        if director_column:
            required_columns.append(director_column)

        distinct_rows = frame[required_columns].dropna(subset=[role_column]).drop_duplicates()
        for _, row in distinct_rows.iterrows():
            name = str(row[role_column]).strip()
            email = demo_email(name)
            employees_by_email[email] = {
                "name": name,
                "email": email,
                "role": ROLE_MAP[role_column],
                "manager_name": row[manager_column] if manager_column else None,
                "regional_director_name": row[director_column] if director_column else name,
                "region": row["region"],
            }

    employees = pd.DataFrame(employees_by_email.values())
    employees.insert(0, "id", range(1, len(employees) + 1))
    return employees


def create_indexes(connection: sqlite3.Connection, columns: tuple[str, ...]) -> None:
    cursor = connection.cursor()
    for column in columns:
        cursor.execute(
            f"CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_{column} "
            f"ON {TABLE_NAME} ({column})"
        )
    connection.commit()


def main() -> None:
    frame = load_workbook()
    employees = build_employees(frame)

    with sqlite3.connect(DB_PATH) as connection:
        frame.to_sql(TABLE_NAME, connection, if_exists="replace", index=False)
        employees.to_sql(EMPLOYEES_TABLE_NAME, connection, if_exists="replace", index=False)
        create_indexes(connection, INDEX_COLUMNS)

    print(
        f"Loaded {len(frame)} rows into {TABLE_NAME} and "
        f"{len(employees)} rows into {EMPLOYEES_TABLE_NAME} from {EXCEL_PATH.name}"
    )


if __name__ == "__main__":
    main()
