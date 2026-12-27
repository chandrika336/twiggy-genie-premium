import asyncio
import contextlib
import json
import logging
import secrets

from fastapi import Depends, FastAPI, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from twiggy_mcp.server import build_app

from . import config, guardrails as g, ratelimit, security, services
from .db import Confirmation, User, init_db, session_scope
from .genie.agent import run_turn
from .seed import seed

log = logging.getLogger("twiggy")


async def _simulator() -> None:
    while True:
        await asyncio.sleep(max(0.2, config.SIM_INTERVAL / 4))
        try:
            await asyncio.to_thread(services.simulator_tick, config.SIM_INTERVAL)
        except Exception:
            log.exception("simulator tick failed")


class Signup(BaseModel):
    email: str = Field(min_length=3, max_length=200, pattern=r"^[^@\s]+@[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(default="", max_length=100)
    diet: str = "nonveg"
    allergens: list[str] = []
    budget: int = Field(default=500, ge=0, le=100000)
    city: str = "Bengaluru"
    address: str = Field(default="", max_length=300)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)


class Login(BaseModel):
    email: str
    password: str


class ProfilePatch(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    diet: str | None = None
    allergens: list[str] | None = None
    budget: int | None = Field(default=None, ge=0, le=100000)
    city: str | None = None
    address: str | None = Field(default=None, max_length=300)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)


class EvalProfile(BaseModel):
    diet: str = "nonveg"
    allergens: list[str] = []
    city: str = "Bengaluru"
    budget: int = Field(default=500, ge=0, le=100000)


class CartAdd(BaseModel):
    dish_id: str
    quantity: int = 1
    mode: str = "add"
    replace_cart: bool = False


class Place(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    session_id: str = Field(default="default", max_length=64)


def create_user(p: Signup) -> str:
    city = services.normalize_city(p.city)
    lat, lng = services.CITY_CENTRES[city]
    user = User(id=secrets.token_hex(16), email=p.email.lower(), password_hash=security.hash_password(p.password),
                name=p.name, diet=g.normalize_diet(p.diet), allergens=g.normalize_allergens(p.allergens),
                budget=p.budget, city=city, address=p.address or f"{city} city centre",
                lat=p.lat if p.lat is not None else lat, lng=p.lng if p.lng is not None else lng)
    with session_scope() as s:
        if s.scalar(select(User).where(User.email == user.email)):
            raise g.CommerceError("EMAIL_TAKEN", "That email is already registered", 409)
        s.add(user)
    return user.id


def current_token(authorization: str = Header(default="")) -> str:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise g.CommerceError("UNAUTHORIZED", "Send Authorization: Bearer <token>", 401)
    return token


def uid(token: str = Depends(current_token)) -> str:
    user_id = security.user_id_for_token(token)
    if not user_id:
        raise g.CommerceError("UNAUTHORIZED", "Invalid or expired token", 401)
    return user_id


def profile(user_id: str) -> dict:
    with session_scope() as s:
        u = s.get(User, user_id)
        return {k: getattr(u, k) for k in ("id", "email", "name", "diet", "allergens", "budget", "city",
                                           "address", "lat", "lng")}


def sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


def create_app() -> FastAPI:
    mcp, mcp_app = build_app()

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI):
        init_db()
        await asyncio.to_thread(seed)
        task = asyncio.create_task(_simulator()) if config.SIM_ENABLED else None
        async with mcp.session_manager.run():
            yield
        if task:
            task.cancel()

    app = FastAPI(title="Twiggy Commerce API", version="1.0.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"],
                       allow_headers=["*"], expose_headers=["mcp-session-id"])

    @app.exception_handler(g.CommerceError)
    async def commerce_error(_: Request, err: g.CommerceError):
        return JSONResponse({"error": {"code": err.code, "message": err.message}}, status_code=err.status)

    @app.get("/healthz")
    @app.head("/healthz")
    def healthz():
        return {"ok": True}

    @app.post("/api/eval/token")
    def eval_token(p: EvalProfile, request: Request):
        if not config.EVAL_TOKEN_ENABLED:
            raise g.CommerceError("DISABLED", "Test token endpoint is disabled", 403)
        # Behind a hosting proxy the caller's address arrives in X-Forwarded-For.
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        ratelimit.check_eval_token(forwarded or (request.client.host if request.client else "unknown"))
        user_id = create_user(Signup(email=f"eval-{secrets.token_hex(8)}@test.invalid",
                                     password=secrets.token_urlsafe(24), name="Eval user", **p.model_dump()))
        return {"token": security.issue_token(user_id)}

    @app.post("/api/auth/signup")
    def signup(p: Signup):
        return {"token": security.issue_token(create_user(p))}

    @app.post("/api/auth/login")
    def login(p: Login):
        with session_scope() as s:
            user = s.scalar(select(User).where(User.email == p.email.lower()))
        if not user or not security.verify_password(p.password, user.password_hash):
            raise g.CommerceError("BAD_CREDENTIALS", "Wrong email or password", 401)
        return {"token": security.issue_token(user.id)}

    @app.post("/api/auth/logout")
    def logout(token: str = Depends(current_token)):
        security.revoke_token(token)
        return {"ok": True}

    @app.get("/api/me")
    def me(user_id: str = Depends(uid)):
        return profile(user_id)

    @app.patch("/api/me")
    def update_me(p: ProfilePatch, user_id: str = Depends(uid)):
        changes = p.model_dump(exclude_none=True)
        if "diet" in changes:
            changes["diet"] = g.normalize_diet(changes["diet"])
        if "allergens" in changes:
            changes["allergens"] = g.normalize_allergens(changes["allergens"])
        if "city" in changes:
            changes["city"] = services.normalize_city(changes["city"])
            lat, lng = services.CITY_CENTRES[changes["city"]]
            changes.setdefault("lat", lat)
            changes.setdefault("lng", lng)
        with session_scope() as s:
            user = s.get(User, user_id)
            for key, value in changes.items():
                setattr(user, key, value)
            s.query(Confirmation).filter_by(user_id=user_id, used_at=None).delete()
        return profile(user_id)

    @app.get("/api/me/preferences")
    def prefs(user_id: str = Depends(uid)):
        return services.preferences(user_id)

    @app.get("/api/restaurants")
    def restaurants(user_id: str = Depends(uid), query: str | None = None, city: str | None = None,
                    cuisine: str | None = None, veg: bool | None = None, max_price: int | None = None,
                    price_band: int | None = None, min_rating: float | None = None,
                    max_eta_mins: int | None = None, open_only: bool = True, limit: int = 10):
        return services.search_restaurants(user_id, query, city, cuisine, veg, max_price, price_band, min_rating,
                                           max_eta_mins, None, None, open_only, limit)

    @app.get("/api/restaurants/{restaurant_id}/menu")
    def menu(restaurant_id: str, user_id: str = Depends(uid)):
        return services.get_menu(user_id, restaurant_id)

    @app.get("/api/cart")
    def cart(user_id: str = Depends(uid)):
        return services.view_cart(user_id)

    @app.post("/api/cart/items")
    def cart_add(p: CartAdd, user_id: str = Depends(uid)):
        return services.add_to_cart(user_id, p.dish_id, p.quantity, p.mode, p.replace_cart)

    @app.delete("/api/cart")
    def cart_clear(user_id: str = Depends(uid)):
        return services.clear_cart(user_id)

    @app.post("/api/orders/preview")
    def preview(user_id: str = Depends(uid)):
        return services.preview_order(user_id)

    @app.post("/api/orders")
    def place(p: Place, user_id: str = Depends(uid)):
        return services.place_order(user_id, p.confirmation_id, p.confirm_high_value)

    @app.get("/api/orders")
    def orders(user_id: str = Depends(uid)):
        return services.list_orders(user_id)

    @app.get("/api/orders/{order_id}")
    def order(order_id: str, user_id: str = Depends(uid)):
        return services.track_order(user_id, order_id)

    @app.post("/api/orders/{order_id}/cancel")
    def cancel(order_id: str, user_id: str = Depends(uid)):
        return services.cancel_order(user_id, order_id)

    @app.post("/api/orders/{order_id}/{action}")
    def hook(order_id: str, action: str, user_id: str = Depends(uid)):
        if not config.TEST_HOOKS or action not in ("advance", "reset"):
            raise g.CommerceError("NOT_FOUND", "Not found", 404)
        return services.advance_order(user_id, order_id, reset=action == "reset")

    @app.get("/api/orders/{order_id}/stream")
    async def stream(order_id: str, user_id: str = Depends(uid)):
        services.track_order(user_id, order_id)  # 404 before the stream starts

        async def events():
            last, idle = None, 0
            while idle < 1800:
                current = await asyncio.to_thread(services.track_order, user_id, order_id)
                if current.status != last:
                    last = current.status
                    yield sse(current.model_dump())
                elif idle % 15 == 0:
                    yield ": keep-alive\n\n"
                if current.status in ("DELIVERED", "CANCELLED"):
                    return
                idle += 1
                await asyncio.sleep(1)

        return StreamingResponse(events(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})

    @app.post("/api/chat")
    async def chat(p: ChatIn, token: str = Depends(current_token), user_id: str = Depends(uid)):
        async def events():
            try:
                async for event in run_turn(user_id, token, p.session_id, p.message):
                    yield sse(event)
            except Exception:
                log.exception("chat turn failed")
                yield sse({"type": "error", "text": "Genie hit a problem. Your cart is unchanged by this error; "
                                                     "please try again."})
            yield sse({"type": "done"})

        return StreamingResponse(events(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})

    app.mount("/", mcp_app)  # last, so it only receives what the REST routes did not: /mcp
    return app


app = create_app()
