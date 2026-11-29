import base64
import json
import secrets
import logging
from collections import Counter
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from . import ai, external, monitoring, progress, ratelimit, scoring, settings, textlog
from .db import SessionLocal, engine, get_db
from .logging_setup import setup_logging
from .middleware import RequestContextMiddleware
from .migrate import run_migrations
from .models import AiUsage, Entry, ExerciseLog, Favorite, Food, MealTemplate, Profile, User, Water, WeightLog
from .security import current_user, hash_password, make_token, verify_password
from .seed_extra import rows as extra_rows

KEYS = scoring.KEYS
Meal = Literal["breakfast", "lunch", "dinner", "snack"]
Group = Literal["veg", "fruit", "grain", "protein", "dairy", "fat", "drink", "fast", "sweet", "other"]

setup_logging()
monitoring.init_sentry()
log = logging.getLogger("platewise")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.AUTO_MIGRATE:
        run_migrations()  # schema changes are versioned in migrations/, not create_all
    with SessionLocal() as db:  # idempotent: adds any built-in food that is missing
        have = set(db.scalars(select(Food.name).where(Food.owner_id.is_(None))))
        seed = json.loads((Path(__file__).parent / "foods_seed.json").read_text(encoding="utf-8")) + extra_rows()
        new = [Food(source="builtin", **r) for r in seed if r["name"] not in have]
        if new:
            db.add_all(new)
            db.commit()
    log.info("startup complete", extra={"detail": f"env={settings.ENV}"})
    yield


# API docs expose the full surface; keep them off in production.
app = FastAPI(title="PlateWise API", version="2.1.0", lifespan=lifespan,
              docs_url=None if settings.IS_PROD else "/docs", redoc_url=None, openapi_url=None if settings.IS_PROD else "/openapi.json")
# Order matters: the last middleware added is the outermost. CORS must wrap everything so even 429/500 responses carry CORS headers.
app.add_middleware(RequestContextMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                   allow_headers=["Authorization", "Content-Type"], expose_headers=["X-Request-ID", "Retry-After"], max_age=600)


def charge_ai(db: Session, user: User) -> None:
    """Atomically count one AI request for today; raises AIUnavailable at the daily cap (and always for demo accounts)."""
    if user.is_demo:  # anonymous visitors must not be able to spend the AI budget
        raise ai.AIUnavailable("AI features are turned off in the demo. Create a free account to use them.")
    user_id = user.id
    today = datetime.now(timezone.utc).date()
    for _ in range(2):
        res = db.execute(update(AiUsage).where(AiUsage.user_id == user_id, AiUsage.day == today, AiUsage.n < ai.DAILY_LIMIT)
                         .values(n=AiUsage.n + 1))
        if res.rowcount:
            db.commit()
            return
        if db.get(AiUsage, (user_id, today)) is not None:
            db.rollback()
            raise ai.AIUnavailable(f"Daily AI limit reached ({ai.DAILY_LIMIT} requests). Try again tomorrow.")
        try:
            db.add(AiUsage(user_id=user_id, day=today, n=1))
            db.commit()
            return
        except IntegrityError:  # another request created the row first; retry the UPDATE
            db.rollback()
    raise ai.AIUnavailable("Please try again.")


def check_image(media_type: str, b64: str) -> None:
    """Reject non-images and oversized files before spending money on the AI call."""
    try:
        raw = base64.b64decode(b64, validate=True)
    except Exception:
        raise HTTPException(422, "Image data is not valid base64")
    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(413, "Image is larger than 5 MB")
    sigs = {"image/jpeg": (b"\xff\xd8\xff",), "image/png": (b"\x89PNG\r\n\x1a\n",), "image/gif": (b"GIF87a", b"GIF89a"), "image/webp": (b"RIFF",)}
    if not any(raw.startswith(s) for s in sigs[media_type]) or (media_type == "image/webp" and raw[8:12] != b"WEBP"):
        raise HTTPException(422, "File content does not match its image type")


# ---------- schemas ----------
class Credentials(BaseModel):
    email: str = Field(min_length=5, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=72)


class ProfileIn(BaseModel):
    age: int = Field(ge=14, le=100)
    sex: Literal["f", "m"]
    wt: float = Field(ge=30, le=250)
    ht: float = Field(ge=120, le=230)
    act: Literal[1.2, 1.375, 1.55, 1.725]
    goal: Literal["lose", "maintain", "gain"]
    condition: Literal["none", "diabetes", "hypertension", "heart"] = "none"
    diet: Literal["any", "vegetarian", "vegan"] = "any"
    goal_wt: float | None = Field(default=None, ge=30, le=250)


class FoodIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    serving: str = Field(default="1 serving", max_length=60)
    kcal: float = Field(ge=0, le=5000)
    p: float = Field(default=0, ge=0, le=500)
    c: float = Field(default=0, ge=0, le=1000)
    f: float = Field(default=0, ge=0, le=500)
    fib: float = Field(default=0, ge=0, le=200)
    sug: float = Field(default=0, ge=0, le=500)
    sat: float = Field(default=0, ge=0, le=200)
    na: float = Field(default=0, ge=0, le=20000)
    k: float = Field(default=0, ge=0, le=20000)
    ca: float = Field(default=0, ge=0, le=20000)
    fe: float = Field(default=0, ge=0, le=500)
    vc: float = Field(default=0, ge=0, le=5000)


class AIItem(FoodIn):
    grp: Group = "other"
    proc: int = Field(default=2, ge=1, le=3)
    qty: float = Field(default=1, gt=0, le=20)
    confidence: float | None = None


class EntryIn(BaseModel):
    day: date
    meal: Meal
    food_id: int
    qty: float = Field(default=1, gt=0, le=50)


class QtyIn(BaseModel):
    qty: float = Field(gt=0, le=50)


class DemoIn(BaseModel):
    end: date | None = None


class ImportIn(BaseModel):
    source: Literal["usda", "off"]
    ref: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9]+$")


class WaterIn(BaseModel):
    day: date
    ml: int = Field(ge=0, le=10000)


class CopyIn(BaseModel):
    from_day: date
    to_day: date
    meal: Meal | None = None


class MealSaveIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    day: date
    meal: Meal


class MealLogIn(BaseModel):
    day: date
    meal: Meal


class PhotoIn(BaseModel):
    media_type: Literal["image/jpeg", "image/png", "image/webp", "image/gif"]
    image_b64: str = Field(min_length=100, max_length=7_000_000)


class PhotoConfirmIn(BaseModel):
    day: date
    meal: Meal
    items: list[AIItem] = Field(min_length=1, max_length=8)


class CoachIn(BaseModel):
    day: date


# ---------- helpers ----------
def food_out(f: Food, fav: bool = False) -> dict:
    d = {"id": f.id, "name": f.name, "brand": f.brand, "serving": f.serving, "grp": f.grp, "proc": f.proc,
         "source": f.source, "custom": f.owner_id is not None, "fav": fav, "nd": scoring.nd_score(f)}
    d.update({k: getattr(f, k) for k in KEYS})
    return d


def fav_ids(db: Session, user: User) -> set[int]:
    return set(db.scalars(select(Favorite.food_id).where(Favorite.user_id == user.id)))


def visible_foods(db: Session, user: User) -> list[Food]:
    return list(db.scalars(select(Food).where(or_(Food.owner_id.is_(None), Food.owner_id == user.id))))


def get_profile(db: Session, user: User) -> Profile:
    if not user.profile:
        user.profile = Profile(user_id=user.id)
        db.add(user.profile)
        db.commit()
    return user.profile


def profile_out(p: Profile) -> dict:
    return {"age": p.age, "sex": p.sex, "wt": p.wt, "ht": p.ht, "act": p.act, "goal": p.goal, "condition": p.condition, "diet": p.diet, "goal_wt": p.goal_wt}


def day_rows(db: Session, user: User, start: date, end: date):
    q = (select(Entry).options(joinedload(Entry.food))
         .where(Entry.user_id == user.id, Entry.day >= start, Entry.day <= end).order_by(Entry.id))
    return list(db.scalars(q))


def water_ml(db: Session, user: User, day: date) -> int:
    w = db.get(Water, (user.id, day))
    return w.ml if w else 0


def own_food(db: Session, user: User, fid: int) -> Food:
    f = db.get(Food, fid)
    if not f or f.owner_id not in (None, user.id):
        raise HTTPException(404, "Food not found")
    return f


FOOD_COLS = ["name", "brand", "serving", "source", "ref", "grp", "proc", *KEYS]


LIMITS = {"kcal": 5000, "p": 500, "c": 1000, "f": 500, "fib": 200, "sug": 500, "sat": 200, "na": 20000, "k": 20000, "ca": 20000, "fe": 500, "vc": 5000}


def save_food(db: Session, user: User, data: dict) -> Food:
    """Stores a food. Third-party data (USDA / Open Food Facts) is untrusted: clamp to sane ranges so one bad record
    can't wreck a user's score."""
    row = {k: data.get(k) for k in FOOD_COLS if k in data}
    for k, hi in LIMITS.items():
        if k in row:
            row[k] = min(max(float(row[k] or 0), 0.0), float(hi))
    for k, width in (("name", 120), ("brand", 120), ("serving", 80)):  # match the column widths: Postgres rejects longer text
        if row.get(k):
            row[k] = str(row[k])[:width]
    f = Food(owner_id=user.id, **row)
    db.add(f)
    db.commit()
    return f


# ---------- routes: auth & profile ----------
@app.get("/health")
def health():
    """Liveness: the process is up. Used by Render's health check (must not depend on the database)."""
    return {"ok": True, "ai": ai.configured()}


@app.get("/health/ready")
def ready():
    """Readiness: the database answers. Point an uptime monitor here."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        log.exception("readiness check failed")
        return JSONResponse({"ok": False, "db": "down"}, status_code=503)
    return {"ok": True, "db": "up"}


class ClientError(BaseModel):
    message: str = Field(max_length=500)
    stack: str | None = Field(default=None, max_length=4000)
    url: str | None = Field(default=None, max_length=300)


@app.post("/api/client-error", status_code=204)
def client_error(body: ClientError, request: Request):
    """Browser-side crashes land in the same logs/Sentry as server errors. Unauthenticated, so strictly size- and rate-limited."""
    ratelimit.hit(f"clienterr:{ratelimit.client_ip(request)}", 10, 60)
    log.error("client error", extra={"detail": body.message, "path": body.url})
    try:
        import sentry_sdk
        sentry_sdk.capture_message(f"client: {body.message}\n{body.stack or ''}", level="error")
    except Exception:
        pass


@app.post("/api/auth/register", status_code=201)
def register(c: Credentials, request: Request, db: Session = Depends(get_db)):
    ratelimit.hit(f"register:{ratelimit.client_ip(request)}", 5, 3600, "Too many sign-ups from this network. Try again later.")
    if c.email.lower().endswith("@" + settings.DEMO_EMAIL_DOMAIN):
        raise HTTPException(422, "That email domain is reserved. Please use your own email.")
    user = User(email=c.email.lower(), password_hash=hash_password(c.password), profile=Profile())
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "That email is already registered")
    return {"token": make_token(user.id)}


@app.post("/api/auth/login")
def login(c: Credentials, request: Request, db: Session = Depends(get_db)):
    email = c.email.lower()
    # Per-account limit stops password guessing even from many IPs; per-IP limit slows credential stuffing.
    ratelimit.hit(f"login-acct:{email}", 8, 300, "Too many login attempts for this account. Wait a few minutes.")
    ratelimit.hit(f"login-ip:{ratelimit.client_ip(request)}", 30, 300, "Too many login attempts. Wait a few minutes.")
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(c.password, user.password_hash if user else None) or not user:
        raise HTTPException(401, "Wrong email or password")
    return {"token": make_token(user.id)}


@app.get("/api/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    return {"email": user.email, "profile": profile_out(p), "targets": scoring.targets(p), "ai": ai.configured() and not user.is_demo,
            "demo": user.is_demo}


def purge_demo_users(db: Session) -> int:
    """Deletes demo accounts older than DEMO_HOURS together with everything they own. Called whenever a new demo starts."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=settings.DEMO_HOURS)
    ids = list(db.scalars(select(User.id).where(User.is_demo.is_(True), User.created_at < cutoff)))
    if not ids:
        return 0
    for model in (Entry, Favorite, MealTemplate, Water, AiUsage, WeightLog, ExerciseLog):
        db.execute(delete(model).where(model.user_id.in_(ids)))
    db.execute(delete(Food).where(Food.owner_id.in_(ids)))
    db.execute(delete(Profile).where(Profile.user_id.in_(ids)))
    db.execute(delete(User).where(User.id.in_(ids)))
    db.commit()
    log.info("purged demo accounts", extra={"detail": str(len(ids))})
    return len(ids)


@app.post("/api/auth/demo", status_code=201)
def start_demo(request: Request, db: Session = Depends(get_db)):
    """'Try the demo': a private, temporary account pre-filled with a week of sample data. No sign-up needed.
    Abuse controls: per-IP rate limit, cap on live demos, AI disabled, short-lived token, auto-purge after DEMO_HOURS."""
    ratelimit.hit(f"demo:{ratelimit.client_ip(request)}", 5, 3600, "Too many demo sessions from this network. Please try again later or sign up.")
    purge_demo_users(db)
    live = db.scalar(select(func.count()).select_from(User).where(User.is_demo.is_(True))) or 0
    if live >= settings.DEMO_MAX_ACTIVE:
        raise HTTPException(503, "The demo is busy right now. Please try again in a little while, or create a free account.")
    # An unguessable password nobody knows: the only way into a demo account is the token we hand out here.
    user = User(email=f"demo-{secrets.token_hex(6)}@{settings.DEMO_EMAIL_DOMAIN}", password_hash=hash_password(secrets.token_urlsafe(32)),
                profile=Profile(age=28, sex="f", wt=62, ht=162, act=1.375, goal="maintain"), is_demo=True)
    db.add(user)
    db.commit()
    seed_sample_week(db, user, date.today())
    return {"token": make_token(user.id, days=settings.DEMO_HOURS / 24), "hours": settings.DEMO_HOURS}


@app.put("/api/profile")
def update_profile(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    db.commit()
    return {"profile": profile_out(p), "targets": scoring.targets(p)}


# ---------- routes: foods ----------
@app.get("/api/foods")
def list_foods(q: str = "", sort: str = "best", limit: int = Query(30, ge=1, le=100),
               user: User = Depends(current_user), db: Session = Depends(get_db)):
    foods = visible_foods(db, user)
    q = q.strip().lower()
    if q:
        foods = [f for f in foods if q in f.name.lower() or q in (f.brand or "").lower()]
    keyfn = {
        "best": scoring.nd_score, "low": lambda f: -f.kcal,
        **{k: (lambda f, k=k: getattr(f, k)) for k in ("fib", "p", "fe", "ca", "vc", "k")},
    }.get(sort, scoring.nd_score)
    foods.sort(key=keyfn, reverse=True)
    favs = fav_ids(db, user)
    return [food_out(f, f.id in favs) for f in foods[:limit]]


@app.post("/api/foods", status_code=201)
def create_food(body: FoodIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    f = save_food(db, user, {**body.model_dump(), "source": "custom", "grp": "other", "proc": 2})
    return food_out(f)


@app.get("/api/foods/quick")
def quick_foods(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Favourites + most-logged foods of the last 45 days, for one-tap logging."""
    since = date.today() - timedelta(days=45)
    rows = db.execute(select(Entry.food_id, func.count(Entry.id).label("n")).where(Entry.user_id == user.id, Entry.day >= since)
                      .group_by(Entry.food_id).order_by(func.count(Entry.id).desc()).limit(12)).all()
    favs = fav_ids(db, user)
    recent = [db.get(Food, fid) for fid, _ in rows]
    favorites = [db.get(Food, fid) for fid in favs]
    return {"favorites": [food_out(f, True) for f in favorites if f],
            "recent": [food_out(f, f.id in favs) for f in recent if f]}


@app.get("/api/foods/online")
async def online_foods(q: str = Query(min_length=2, max_length=60), user: User = Depends(current_user)):
    results, errors = await external.search_online(q.strip())
    return {"results": results, "errors": errors}


@app.get("/api/foods/online/preview")
async def preview_online_food(source: Literal["usda", "off"], ref: str = Query(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9]+$"),
                              user: User = Depends(current_user)):
    """Nutrition for one search result WITHOUT saving it. Used to auto-fill the custom-food form."""
    ratelimit.hit(f"preview:{user.id}", 40, 60)
    try:
        data = await external.fetch_one(source, ref)
    except Exception:
        log.warning("external food preview failed", extra={"detail": source}, exc_info=True)
        raise HTTPException(502, "The food database is unavailable right now. Try again in a moment.")
    if not data or data.get("error"):
        raise HTTPException(404, "No nutrition data found for that item")
    keep = ("name", "brand", "serving", "grp", "proc", *KEYS)
    return {k: data[k] for k in keep if k in data}


@app.post("/api/foods/import", status_code=201)
async def import_food(body: ImportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ref = f"{body.source}:{body.ref}"
    ex = db.scalar(select(Food).where(Food.owner_id == user.id, Food.ref == ref))
    if ex:
        return food_out(ex)
    try:
        data = await external.fetch_one(body.source, body.ref)
    except Exception:
        log.warning("external food fetch failed", extra={"detail": body.source}, exc_info=True)
        raise HTTPException(502, "The food database is unavailable right now. Try again in a moment.")
    if not data:
        raise HTTPException(404, "Food not found")
    if data.get("error") == "no_nutrition":
        raise HTTPException(422, "That product has no nutrition data. Add it as a custom food instead.")
    try:
        return food_out(save_food(db, user, data))
    except IntegrityError:  # two requests imported the same product at once; the unique constraint caught it
        db.rollback()
        return food_out(db.scalar(select(Food).where(Food.owner_id == user.id, Food.ref == ref)))


@app.get("/api/foods/barcode/{code}")
async def barcode(code: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not code.isdigit() or not 6 <= len(code) <= 14:
        raise HTTPException(422, "Enter a valid barcode (digits only)")
    return await import_food(ImportIn(source="off", ref=code), user, db)


@app.put("/api/favorites/{food_id}", status_code=204)
def add_favorite(food_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    own_food(db, user, food_id)
    if not db.get(Favorite, (user.id, food_id)):
        db.add(Favorite(user_id=user.id, food_id=food_id))
        db.commit()


@app.delete("/api/favorites/{food_id}", status_code=204)
def remove_favorite(food_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(Favorite).where(Favorite.user_id == user.id, Favorite.food_id == food_id))
    db.commit()


# ---------- routes: log ----------
@app.get("/api/day")
def day(day: date, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    g = scoring.targets(p)
    entries = day_rows(db, user, day, day)
    t = scoring.totals((e, e.food) for e in entries)
    ml = water_ml(db, user, day)
    ex = list(db.scalars(select(ExerciseLog).where(ExerciseLog.user_id == user.id, ExerciseLog.day == day).order_by(ExerciseLog.id)))
    burned = sum(x.kcal for x in ex)
    bonus = round(burned * progress.EAT_BACK)
    g_eff = {**g, "kcal": g["kcal"] + bonus}  # exercise raises today's calorie budget (conservatively)
    ev = scoring.evaluate(t, g_eff, p.goal, ml)
    nxt = scoring.eat_next(t, g_eff, visible_foods(db, user)) if ev else []
    favs = fav_ids(db, user)
    return {
        "day": day.isoformat(), "targets": g, "budget": g_eff["kcal"], "totals": t, "evaluation": ev, "eat_next": nxt, "water": ml,
        "burned": burned, "bonus": bonus,
        "exercise": [{"id": x.id, "activity": x.activity, "label": progress.ACTIVITIES[x.activity][0], "minutes": x.minutes, "kcal": x.kcal} for x in ex],
        "entries": [{"id": e.id, "meal": e.meal, "qty": e.qty, "food": food_out(e.food, e.food_id in favs)} for e in entries],
    }


@app.post("/api/entries", status_code=201)
def add_entry(body: EntryIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    own_food(db, user, body.food_id)
    e = Entry(user_id=user.id, **body.model_dump())
    db.add(e)
    db.commit()
    return {"id": e.id}


def _own_entry(db: Session, user: User, eid: int) -> Entry:
    e = db.get(Entry, eid)
    if not e or e.user_id != user.id:
        raise HTTPException(404, "Entry not found")
    return e


@app.patch("/api/entries/{eid}")
def update_entry(eid: int, body: QtyIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    e = _own_entry(db, user, eid)
    e.qty = body.qty
    db.commit()
    return {"id": e.id, "qty": e.qty}


@app.delete("/api/entries/{eid}", status_code=204)
def delete_entry(eid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_own_entry(db, user, eid))
    db.commit()


@app.post("/api/copy")
def copy_entries(body: CopyIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    src = [e for e in day_rows(db, user, body.from_day, body.from_day) if not body.meal or e.meal == body.meal]
    if not src:
        raise HTTPException(404, "Nothing to copy from that day")
    for e in src:
        db.add(Entry(user_id=user.id, food_id=e.food_id, day=body.to_day, meal=e.meal, qty=e.qty))
    db.commit()
    return {"copied": len(src)}


@app.put("/api/water")
def set_water(body: WaterIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    w = db.get(Water, (user.id, body.day))
    if w:
        w.ml = body.ml
    else:
        db.add(Water(user_id=user.id, day=body.day, ml=body.ml))
    db.commit()
    return {"ml": body.ml}


# ---------- routes: exercise, weight, streaks ----------
class ExerciseIn(BaseModel):
    day: date
    activity: Literal[tuple(progress.ACTIVITIES)]  # type: ignore[valid-type]
    minutes: int = Field(ge=5, le=600)


class WeightIn(BaseModel):
    day: date
    kg: float = Field(ge=30, le=250)


@app.get("/api/exercise/activities")
def activities():
    return [{"id": k, "label": v[0], "met": v[1]} for k, v in progress.ACTIVITIES.items()]


@app.post("/api/exercise", status_code=201)
def add_exercise(body: ExerciseIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    x = ExerciseLog(user_id=user.id, day=body.day, activity=body.activity, minutes=body.minutes,
                    kcal=progress.burn_kcal(body.activity, body.minutes, p.wt))
    db.add(x)
    db.commit()
    return {"id": x.id, "kcal": x.kcal}


@app.delete("/api/exercise/{xid}", status_code=204)
def delete_exercise(xid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    x = db.get(ExerciseLog, xid)
    if not x or x.user_id != user.id:
        raise HTTPException(404, "Exercise entry not found")
    db.delete(x)
    db.commit()


@app.put("/api/weight")
def set_weight(body: WeightIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    w = db.get(WeightLog, (user.id, body.day))
    if w:
        w.kg = body.kg
    else:
        db.add(WeightLog(user_id=user.id, day=body.day, kg=body.kg))
    p = get_profile(db, user)
    latest = db.scalar(select(func.max(WeightLog.day)).where(WeightLog.user_id == user.id))
    if latest is None or body.day >= latest:
        p.wt = body.kg  # calorie targets follow your current weight
    db.commit()
    return {"kg": body.kg}


@app.delete("/api/weight/{day}", status_code=204)
def delete_weight(day: date, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(WeightLog).where(WeightLog.user_id == user.id, WeightLog.day == day))
    db.commit()


@app.get("/api/weight")
def get_weight(today: date, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    rows = list(db.scalars(select(WeightLog).where(WeightLog.user_id == user.id).order_by(WeightLog.day)))
    pts = [(w.day, w.kg) for w in rows]
    bmi = round(p.wt / ((p.ht / 100) ** 2), 1)
    return {"points": [{"day": d.isoformat(), "kg": k} for d, k in pts[-120:]], "trend": progress.weight_trend(pts, p.goal_wt, today),
            "bmi": bmi, "height": p.ht}


@app.get("/api/streaks")
def get_streaks(today: date, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    g = scoring.targets(p)
    all_days = set(db.scalars(select(Entry.day).where(Entry.user_id == user.id).distinct()))
    cur, best = progress.streaks(all_days, today)
    since = today - timedelta(days=60)
    by_day: dict[date, list[Entry]] = {}
    for e in day_rows(db, user, since, today):
        by_day.setdefault(e.day, []).append(e)
    scores, veg_days = [], 0
    for d, es in by_day.items():
        t = scoring.totals((e, e.food) for e in es)
        ev = scoring.evaluate(t, g, p.goal)
        if ev:
            scores.append(ev["total"])
        veg_days += (t["grp"].get("veg", 0) + t["grp"].get("fruit", 0)) >= 5
    water_days = db.scalar(select(func.count()).select_from(Water).where(Water.user_id == user.id, Water.day >= since, Water.ml >= g["water"])) or 0
    weight_logs = db.scalar(select(func.count()).select_from(WeightLog).where(WeightLog.user_id == user.id)) or 0
    return {"current": cur, "best": best, "total_days": len(all_days),
            "badges": progress.badges(cur, best, len(all_days), max(scores, default=0), sum(s >= 70 for s in scores), water_days, veg_days, weight_logs)}


# ---------- routes: describe-your-meal logging and coach chat ----------
class TextLogIn(BaseModel):
    text: str = Field(min_length=2, max_length=400)


@app.post("/api/log-text")
def log_text(body: TextLogIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """'2 idli, sambar and a cup of chai' -> foods + quantities. The offline matcher is free; AI only handles what it can't match."""
    ratelimit.hit(f"logtext:{user.id}", 30, 60)
    parsed = textlog.parse(body.text, visible_foods(db, user))
    favs = fav_ids(db, user)
    matched = [{"query": p.query, "qty": p.qty, "warn": p.warn, "food": food_out(p.food, p.food.id in favs)} for p in parsed if p.food]
    unmatched = [p.query for p in parsed if not p.food]
    ai_items, note = [], None
    if unmatched and ai.configured():
        try:
            charge_ai(db, user)
            res = ai.parse_meal_text(", ".join(unmatched))
            for raw in (res.get("items") or [])[:8]:
                try:
                    ai_items.append(AIItem(**{k: v for k, v in raw.items() if k in AIItem.model_fields}).model_dump())
                except Exception:
                    continue
        except ai.AIUnavailable as e:
            note = str(e)
    if unmatched and not ai_items:
        note = note or "I couldn't find: " + ", ".join(unmatched) + ". Try other words, or add it as a custom food."
        return {"matched": matched, "ai_items": [], "unmatched": unmatched, "note": note}
    return {"matched": matched, "ai_items": ai_items, "unmatched": [], "note": note}


class ChatMsg(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=500)


class ChatIn(BaseModel):
    day: date
    messages: list[ChatMsg] = Field(min_length=1, max_length=10)
    hour: int | None = Field(default=None, ge=0, le=23)  # the user's local hour, so "what next?" suggests the right meal


@app.post("/api/coach/chat")
def coach_chat(body: ChatIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.messages[-1].role != "user":
        raise HTTPException(422, "The last message must be from the user")
    ratelimit.hit(f"chat:{user.id}", 20, 60)
    p = get_profile(db, user)
    g = scoring.targets(p)
    entries = day_rows(db, user, body.day, body.day)
    t = scoring.totals((e, e.food) for e in entries)
    ev = scoring.evaluate(t, g, p.goal, water_ml(db, user, body.day))
    nxt = scoring.eat_next(t, g, visible_foods(db, user)) if ev else []
    fallback_note = None
    if ai.configured():
        try:
            charge_ai(db, user)
            ctx = {"local_hour": body.hour, "profile": {k: v for k, v in profile_out(p).items() if k != "goal_wt"}, "targets": {k: g[k] for k in ("kcal", "p", "c", "f", "fib", "sug", "sat", "na", "water")},
                   "eaten": [{"meal": e.meal, "food": e.food.name, "qty": e.qty} for e in entries], "totals": {k: round(t[k], 1) for k in KEYS},
                   "engine_score": ev["total"] if ev else None, "engine_verdict": [{"status": c["s"], "title": c["title"], "detail": c["msg"]} for c in ev["checks"]] if ev else []}
            return {"ai": True, "reply": ai.chat(ctx, [m.model_dump() for m in body.messages])}
        except ai.AIUnavailable as e:
            fallback_note = str(e)
    earlier = [m.content for m in body.messages[:-1] if m.role == "user"]
    reply = progress.chat_fallback(body.messages[-1].content, ev, nxt, t, g, visible_foods(db, user), p.diet, earlier, body.hour)
    return {"ai": False, "reply": reply, "note": fallback_note}


# ---------- routes: saved meals ----------
def _meal_out(db: Session, m: MealTemplate) -> dict:
    foods = {f.id: f for f in db.scalars(select(Food).where(Food.id.in_([i["food_id"] for i in m.items] or [0])))}
    items = [{"food": food_out(foods[i["food_id"]]), "qty": i["qty"]} for i in m.items if i["food_id"] in foods]
    return {"id": m.id, "name": m.name, "items": items, "kcal": round(sum(i["food"]["kcal"] * i["qty"] for i in items))}


@app.get("/api/meals")
def list_meals(user: User = Depends(current_user), db: Session = Depends(get_db)):
    ms = db.scalars(select(MealTemplate).where(MealTemplate.user_id == user.id).order_by(MealTemplate.id.desc()))
    return [_meal_out(db, m) for m in ms]


@app.post("/api/meals", status_code=201)
def save_meal(body: MealSaveIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    es = [e for e in day_rows(db, user, body.day, body.day) if e.meal == body.meal]
    if not es:
        raise HTTPException(404, f"No {body.meal} logged on that day to save")
    m = MealTemplate(user_id=user.id, name=body.name.strip(), items=[{"food_id": e.food_id, "qty": e.qty} for e in es])
    db.add(m)
    db.commit()
    return _meal_out(db, m)


@app.post("/api/meals/{mid}/log")
def log_meal(mid: int, body: MealLogIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = db.get(MealTemplate, mid)
    if not m or m.user_id != user.id:
        raise HTTPException(404, "Saved meal not found")
    for i in m.items:
        db.add(Entry(user_id=user.id, food_id=i["food_id"], day=body.day, meal=body.meal, qty=i["qty"]))
    db.commit()
    return {"added": len(m.items)}


@app.delete("/api/meals/{mid}", status_code=204)
def delete_meal(mid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = db.get(MealTemplate, mid)
    if not m or m.user_id != user.id:
        raise HTTPException(404, "Saved meal not found")
    db.delete(m)
    db.commit()


# ---------- routes: AI ----------
@app.post("/api/photo")
def photo(body: PhotoIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    check_image(body.media_type, body.image_b64)
    try:
        if not ai.configured():
            raise ai.AIUnavailable("AI features are not configured on this server (missing ANTHROPIC_API_KEY).")
        charge_ai(db, user)
        res = ai.analyze_photo(body.media_type, body.image_b64)
    except ai.AIUnavailable as e:
        raise HTTPException(503, str(e))
    items = []
    for raw in (res.get("items") or [])[:8]:
        try:
            items.append(AIItem(**{k: v for k, v in raw.items() if k in AIItem.model_fields}).model_dump())
        except Exception:
            continue  # skip malformed items rather than failing the whole photo
    return {"items": items, "notes": str(res.get("notes") or "")[:300]}


@app.post("/api/photo/confirm", status_code=201)
def photo_confirm(body: PhotoConfirmIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    for it in body.items:
        d = it.model_dump()
        f = save_food(db, user, {**{k: d[k] for k in FOOD_COLS if k in d}, "source": "ai"})
        db.add(Entry(user_id=user.id, food_id=f.id, day=body.day, meal=body.meal, qty=it.qty))
    db.commit()
    return {"added": len(body.items)}


def rule_coach(ev: dict, nxt: list, diet: str) -> dict:
    good = [c["title"] for c in ev["checks"] if c["s"] == "good"][:3]
    bad = [c for c in ev["checks"] if c["s"] != "good"]
    plan = {"breakfast": ["Oats with berries and a small handful of almonds"],
            "lunch": ["1 cup brown rice, 1 cup dal, big mixed salad" + ("" if diet == "vegan" else ", 1 cup curd")],
            "dinner": ["2 rotis, 1 cup vegetable curry, " + ("tofu or chickpeas" if diet != "any" else "grilled chicken, fish, paneer or tofu")],
            "snack": ["1 fruit + a small handful of nuts"]}
    if nxt:
        plan["snack"].append("Fill your gaps: " + "; ".join(f"{x['label']} via {', '.join(f['name'] for f in x['foods'][:2])}" for x in nxt[:2]))
    return {"summary": f"Your day scores {ev['total']}/100 ({ev['grade'][0]}). " + (f"Biggest opportunity: {bad[0]['title'].lower()}." if bad else "No red flags today."),
            "wins": good, "fixes": [{"issue": c["title"], "action": c["msg"]} for c in bad[:3]], "tomorrow": plan,
            "tip": "Add one vegetable or fruit to every meal this week."}


@app.post("/api/coach")
def coach(body: CoachIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    g = scoring.targets(p)
    entries = day_rows(db, user, body.day, body.day)
    if not entries:
        raise HTTPException(400, "Log some food for this day first")
    t = scoring.totals((e, e.food) for e in entries)
    ev = scoring.evaluate(t, g, p.goal, water_ml(db, user, body.day))
    nxt = scoring.eat_next(t, g, visible_foods(db, user))
    base = rule_coach(ev, nxt, p.diet)
    note = None
    if not ai.configured():
        note = "AI coach is not enabled on this server, so this is the rule-based coach."
    else:
        week = []
        for i in range(1, 7):
            d = body.day - timedelta(days=i)
            tt = scoring.totals((e, e.food) for e in day_rows(db, user, d, d))
            e2 = scoring.evaluate(tt, g, p.goal)
            week.append({"day": d.isoformat(), "score": e2["total"] if e2 else None})
        ctx = {
            "profile": profile_out(p), "targets": {k: g[k] for k in ("kcal", "p", "c", "f", "fib", "sug", "sat", "na", "water")},
            "eaten": [{"meal": e.meal, "food": e.food.name, "qty": e.qty, "serving": e.food.serving} for e in entries],
            "totals": {k: round(t[k], 1) for k in KEYS}, "water_ml": water_ml(db, user, body.day),
            "engine_score": ev["total"], "engine_verdict": [{"status": c["s"], "title": c["title"], "detail": c["msg"]} for c in ev["checks"]],
            "previous_days_scores": week,
        }
        try:
            charge_ai(db, user)
            res = ai.coach(ctx)
            return {"ai": True, "score": ev["total"], **{k: res.get(k, base[k]) for k in ("summary", "wins", "fixes", "tomorrow", "tip")}}
        except ai.AIUnavailable as e:
            note = f"{e} Showing the rule-based coach instead."
    return {"ai": False, "score": ev["total"], "note": note, **base}


# ---------- routes: trends, demo, data ----------
@app.get("/api/trends")
def trends(end: date, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    g = scoring.targets(p)
    start = end - timedelta(days=6)
    by_day: dict[date, list[Entry]] = {}
    for e in day_rows(db, user, start, end):
        by_day.setdefault(e.day, []).append(e)
    days = []
    for i in range(7):
        d = start + timedelta(days=i)
        t = scoring.totals((e, e.food) for e in by_day.get(d, []))
        ev = scoring.evaluate(t, g, p.goal)
        days.append({"day": d.isoformat(), "totals": t, "score": ev["total"] if ev else None,
                     "issues": [c["title"] for c in ev["checks"] if c["s"] != "good"] if ev else []})
    logged = [d for d in days if d["score"] is not None]
    summary = None
    if logged:
        n = len(logged)
        avg = {k: sum(d["totals"][k] for d in logged) / n for k in KEYS}
        grp_avg = {k: sum(d["totals"]["grp"].get(k, 0) for d in logged) / n for k in scoring.RECOMMENDED_SERVINGS}
        counts = Counter(title for d in logged for title in d["issues"])
        half = (n + 1) // 2
        mean = lambda xs: sum(x["score"] for x in xs) / len(xs)  # noqa: E731
        summary = {
            "logged": n, "avg_score": round(mean(logged)), "avg": avg, "grp_avg": grp_avg,
            "best": max(logged, key=lambda d: d["score"])["day"], "worst": min(logged, key=lambda d: d["score"])["day"],
            "trend": round(mean(logged[-half:]) - mean(logged[:half]), 1) if n >= 3 else None,
            "issues": [[k, v] for k, v in counts.most_common(4)],
        }
    return {"targets": g, "recommended": scoring.RECOMMENDED_SERVINGS, "days": days, "summary": summary}


@app.post("/api/demo")
def demo(body: DemoIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    seed_sample_week(db, user, body.end or date.today())
    return {"ok": True}


def seed_sample_week(db: Session, user: User, end: date) -> None:
    """Seven days of realistic sample meals, water and activity (used by 'Load sample week' and the demo account)."""
    foods = visible_foods(db, user)

    def fid(prefix: str) -> int:
        return next(f.id for f in foods if f.owner_id is None and f.name.startswith(prefix))

    T = {
        "good": [("breakfast", "Oats", 1), ("breakfast", "Berries", 1), ("breakfast", "Almonds", 1), ("lunch", "Brown rice", 1), ("lunch", "Lentil dal", 1), ("lunch", "Mixed salad", 1), ("lunch", "Curd (yogurt)", 1), ("snack", "Apple", 1), ("snack", "Walnuts", 1), ("dinner", "Whole wheat roti", 2), ("dinner", "Mixed veg curry", 1), ("dinner", "Chicken breast", 1), ("dinner", "Spinach", 1)],
        "ok": [("breakfast", "Idli", 1), ("breakfast", "Sambar", 1), ("lunch", "Biryani", 1), ("snack", "Banana", 1), ("snack", "Chocolate", 1), ("dinner", "Dosa", 2), ("dinner", "Sambar", 1), ("dinner", "Egg, boiled", 2)],
        "poor": [("breakfast", "Sugary cereal", 1.5), ("lunch", "Cheeseburger", 2), ("lunch", "French fries", 1), ("lunch", "Cola", 1), ("snack", "Potato chips", 2), ("snack", "Ice cream", 1), ("dinner", "Pizza", 3), ("dinner", "Cola", 1), ("dinner", "Instant noodles", 1)],
    }
    pattern = ["poor", "ok", "good", "ok", "good", "good", "ok"]
    for i, kind in enumerate(pattern):
        d = end - timedelta(days=6 - i)
        for meal, name, qty in T[kind]:
            db.add(Entry(user_id=user.id, food_id=fid(name), day=d, meal=meal, qty=qty))
        db.merge(Water(user_id=user.id, day=d, ml=[800, 1500, 2200, 1600, 2000, 2400, 1700][i]))
    db.commit()


@app.delete("/api/data", status_code=204)
def delete_data(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Wipes food data but keeps the account (and the AI usage counter, so the daily cap can't be reset this way)."""
    for model in (Entry, Favorite, MealTemplate, Water, WeightLog, ExerciseLog):
        db.execute(delete(model).where(model.user_id == user.id))
    db.execute(delete(Food).where(Food.owner_id == user.id))
    db.commit()


# ---------- routes: your data (export + account deletion) ----------
@app.get("/api/export")
def export_data(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Everything we store about the user, as JSON (data portability / personal backup)."""
    p = get_profile(db, user)
    foods = list(db.scalars(select(Food).where(Food.owner_id == user.id)))
    entries = day_rows(db, user, date(2000, 1, 1), date(2100, 1, 1))
    body = {
        "exported_at": datetime.now(timezone.utc).isoformat(), "email": user.email, "profile": profile_out(p),
        "custom_foods": [food_out(f) for f in foods],
        "entries": [{"day": e.day.isoformat(), "meal": e.meal, "qty": e.qty, "food": e.food.name, "serving": e.food.serving,
                     **{k: round(getattr(e.food, k) * e.qty, 2) for k in KEYS}} for e in entries],
        "favorites": [f.name for f in (db.get(Food, i) for i in fav_ids(db, user)) if f],
        "saved_meals": [{"name": m["name"], "items": [{"food": i["food"]["name"], "qty": i["qty"]} for i in m["items"]]}
                        for m in (_meal_out(db, mt) for mt in db.scalars(select(MealTemplate).where(MealTemplate.user_id == user.id)))],
        "water": [{"day": w.day.isoformat(), "ml": w.ml} for w in db.scalars(select(Water).where(Water.user_id == user.id))],
        "weight": [{"day": w.day.isoformat(), "kg": w.kg} for w in db.scalars(select(WeightLog).where(WeightLog.user_id == user.id).order_by(WeightLog.day))],
        "exercise": [{"day": x.day.isoformat(), "activity": x.activity, "minutes": x.minutes, "kcal": x.kcal}
                     for x in db.scalars(select(ExerciseLog).where(ExerciseLog.user_id == user.id).order_by(ExerciseLog.day))],
    }
    return JSONResponse(body, headers={"Content-Disposition": 'attachment; filename="platewise-data.json"'})


class DeleteAccount(BaseModel):
    password: str = Field(min_length=1, max_length=72)


@app.post("/api/account/delete", status_code=204)
def delete_account(body: DeleteAccount, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Permanently deletes the account and all of its data. Requires the password (a stolen token alone can't do it)."""
    ratelimit.hit(f"login-acct:{user.email}", 8, 300, "Too many attempts. Wait a few minutes.")
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(403, "Wrong password")
    for model in (Entry, Favorite, MealTemplate, Water, AiUsage, WeightLog, ExerciseLog):
        db.execute(delete(model).where(model.user_id == user.id))
    db.execute(delete(Food).where(Food.owner_id == user.id))
    db.execute(delete(Profile).where(Profile.user_id == user.id))
    db.execute(delete(User).where(User.id == user.id))
    db.commit()
    log.info("account deleted", extra={"user_id": user.id})
