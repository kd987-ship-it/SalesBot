from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class SalesRecord(Base):
    __tablename__ = "sales_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    invoice_number: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    order_date: Mapped[DateTime | None] = mapped_column(DateTime, nullable=True)
    invoice_date: Mapped[DateTime | None] = mapped_column(DateTime, nullable=True)
    delivery_date: Mapped[DateTime | None] = mapped_column(DateTime, nullable=True)
    quarter: Mapped[str | None] = mapped_column(String(32), index=True)
    customer: Mapped[str | None] = mapped_column(String(255), index=True)
    billing_address: Mapped[str | None] = mapped_column(String(255))
    city: Mapped[str | None] = mapped_column(String(128), index=True)
    state: Mapped[str | None] = mapped_column(String(16), index=True)
    zip_code: Mapped[str | None] = mapped_column(String(16))
    region: Mapped[str | None] = mapped_column(String(64), index=True)
    business_division: Mapped[str | None] = mapped_column(String(128), index=True)
    product: Mapped[str | None] = mapped_column(String(255), index=True)
    product_category: Mapped[str | None] = mapped_column(String(128), index=True)
    units: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    gross_revenue: Mapped[float | None] = mapped_column(Float, nullable=True)
    discount_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    discount_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    rebate_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    rebate_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_revenue: Mapped[float | None] = mapped_column(Float, nullable=True)
    sales_rep: Mapped[str | None] = mapped_column(String(128), index=True)
    sales_manager: Mapped[str | None] = mapped_column(String(128), index=True)
    regional_director: Mapped[str | None] = mapped_column(String(128), index=True)


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(128), index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    role: Mapped[str] = mapped_column(String(64), index=True)
    region: Mapped[str | None] = mapped_column(String(64), nullable=True)
