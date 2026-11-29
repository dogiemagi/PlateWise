from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    # Temporary "Try the demo" accounts: sample data, AI off, purged after 24 hours.
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), index=True)
    profile: Mapped["Profile"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


class Profile(Base):
    __tablename__ = "profiles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    age: Mapped[int] = mapped_column(Integer, default=30)
    sex: Mapped[str] = mapped_column(String(1), default="f")
    wt: Mapped[float] = mapped_column(Float, default=65)
    ht: Mapped[float] = mapped_column(Float, default=165)
    act: Mapped[float] = mapped_column(Float, default=1.375)
    goal: Mapped[str] = mapped_column(String(10), default="maintain")
    condition: Mapped[str] = mapped_column(String(14), default="none")  # none | diabetes | hypertension | heart
    diet: Mapped[str] = mapped_column(String(12), default="any")  # any | vegetarian | vegan
    goal_wt: Mapped[float | None] = mapped_column(Float, nullable=True)  # target weight in kg
    user: Mapped[User] = relationship(back_populates="profile")


class Food(Base):
    __tablename__ = "foods"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)  # NULL = built-in
    name: Mapped[str] = mapped_column(String(160), index=True)
    brand: Mapped[str | None] = mapped_column(String(120), nullable=True)
    serving: Mapped[str] = mapped_column(String(80), default="1 serving")
    source: Mapped[str] = mapped_column(String(10), default="builtin")  # builtin | custom | usda | off | ai
    ref: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)  # "off:<barcode>" / "usda:<fdcId>"
    kcal: Mapped[float] = mapped_column(Float, default=0)
    p: Mapped[float] = mapped_column(Float, default=0)
    c: Mapped[float] = mapped_column(Float, default=0)
    f: Mapped[float] = mapped_column(Float, default=0)
    fib: Mapped[float] = mapped_column(Float, default=0)
    sug: Mapped[float] = mapped_column(Float, default=0)
    sat: Mapped[float] = mapped_column(Float, default=0)
    na: Mapped[float] = mapped_column(Float, default=0)
    k: Mapped[float] = mapped_column(Float, default=0)
    ca: Mapped[float] = mapped_column(Float, default=0)
    fe: Mapped[float] = mapped_column(Float, default=0)
    vc: Mapped[float] = mapped_column(Float, default=0)
    grp: Mapped[str] = mapped_column(String(12), default="other")
    proc: Mapped[int] = mapped_column(Integer, default=2)
    # One imported copy per user per external product (also makes concurrent imports safe).
    __table_args__ = (UniqueConstraint("owner_id", "ref", name="uq_foods_owner_ref"),)


class Entry(Base):
    __tablename__ = "entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    food_id: Mapped[int] = mapped_column(ForeignKey("foods.id", ondelete="CASCADE"), index=True)
    day: Mapped[date] = mapped_column(Date)
    meal: Mapped[str] = mapped_column(String(10))
    qty: Mapped[float] = mapped_column(Float, default=1)
    food: Mapped[Food] = relationship()
    __table_args__ = (Index("ix_entries_user_day", "user_id", "day"),)


class Favorite(Base):
    __tablename__ = "favorites"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    food_id: Mapped[int] = mapped_column(ForeignKey("foods.id", ondelete="CASCADE"), primary_key=True)


class MealTemplate(Base):
    """A saved meal, e.g. 'My usual breakfast'. items = [{"food_id": 1, "qty": 1.0}, ...]"""
    __tablename__ = "meal_templates"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    items: Mapped[list] = mapped_column(JSON, default=list)


class AiUsage(Base):
    """Per-user daily count of AI requests. In the database (not memory) so restarts and extra instances can't reset it."""
    __tablename__ = "ai_usage"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    n: Mapped[int] = mapped_column(Integer, default=0)


class WeightLog(Base):
    __tablename__ = "weight_logs"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    kg: Mapped[float] = mapped_column(Float)


class ExerciseLog(Base):
    __tablename__ = "exercise_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    day: Mapped[date] = mapped_column(Date)
    activity: Mapped[str] = mapped_column(String(20))
    minutes: Mapped[int] = mapped_column(Integer)
    kcal: Mapped[int] = mapped_column(Integer)  # estimate at the time of logging (uses your weight then)
    __table_args__ = (Index("ix_exercise_user_day", "user_id", "day"),)


class Water(Base):
    __tablename__ = "water"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    ml: Mapped[int] = mapped_column(Integer, default=0)
