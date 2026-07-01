from contextlib import asynccontextmanager
import sqlite3
import traceback

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Employee
from .orchestrator import handle_chat
from .schemas import ChatRequest, ChatResponse, HealthResponse, UserRead

def normalize_sales_schema() -> None:
    database_path = engine.url.database
    if not database_path:
        return

    column_renames = {
        "invoice": "invoice_number",
        "discount": "discount_percent",
        "discount_amt": "discount_amount",
        "rebate": "rebate_percent",
        "rebate_amt": "rebate_amount",
    }

    with sqlite3.connect(database_path) as connection:
        cursor = connection.cursor()
        table_exists = cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='sales_transactions'"
        ).fetchone()
        if not table_exists:
            return

        existing_columns = {
            row[1] for row in cursor.execute("PRAGMA table_info(sales_transactions)").fetchall()
        }

        for old_name, new_name in column_renames.items():
            if old_name in existing_columns and new_name not in existing_columns:
                cursor.execute(f"ALTER TABLE sales_transactions RENAME COLUMN {old_name} TO {new_name}")

        existing_columns = {
            row[1] for row in cursor.execute("PRAGMA table_info(sales_transactions)").fetchall()
        }
        if "id" not in existing_columns:
            cursor.execute("ALTER TABLE sales_transactions ADD COLUMN id INTEGER")

        connection.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    normalize_sales_schema()
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Sales Copilot Backend", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(status="ok")


@app.get("/users", response_model=list[UserRead])
def list_users(db: Session = Depends(get_db)) -> list[UserRead]:
    users = db.query(Employee).order_by(Employee.role.asc(), Employee.name.asc()).all()
    return [
        UserRead(
            id=user.id,
            name=user.name,
            email=user.email,
            role=user.role,
            manager_name=None,
            regional_director_name=None,
            region=user.region,
        )
        for user in users
    ]


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
    user = db.query(Employee).filter(func.lower(Employee.email) == request.user_email.lower()).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Employee not found")

    try:
        result = handle_chat(request.message, db, user)
        return ChatResponse(**result)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={
                "error": str(exc),
                "type": exc.__class__.__name__,
                "traceback": traceback.format_exc().splitlines(),
            },
        ) from exc
