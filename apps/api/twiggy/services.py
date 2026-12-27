"""The one place where commerce rules are enforced. REST routes and MCP tools both call these."""
import hashlib
import json
import math
import re
import secrets
import time
from datetime import datetime, timedelta, timezone
from statistics import mean

from sqlalchemy import delete, select, update

from . import config, guardrails as g
from .db import CartItem, Confirmation, Dish, Order, Restaurant, User, session_scope
from .sanitize import clean_text
from .schemas import Cart, CartLine, DishOut, Menu, OrderOut, Preview, RestaurantOut, SearchResult

FLOW = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
CITY_CENTRES = {
    "Bengaluru": (12.9716, 77.5946), "Mumbai": (19.0760, 72.8777), "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867), "Chennai": (13.0827, 80.2707), "Pune": (18.5204, 73.8567),
}
IST = timezone(timedelta(hours=5, minutes=30))
# Lets the simulator stop querying when nothing is in flight, so a serverless Postgres can scale to zero.
_orders_in_flight = True


def normalize_city(city: str) -> str:
    aliases = {"bangalore": "Bengaluru", "bombay": "Mumbai", "madras": "Chennai", "new delhi": "Delhi"}
    key = (city or "").strip().lower()
    for name in CITY_CENTRES:
        if key == name.lower():
            return name
    if key in aliases:
        return aliases[key]
    raise g.CommerceError("UNKNOWN_CITY", f"city must be one of {', '.join(CITY_CENTRES)}", 422)


def travel_minutes(user: User, r: Restaurant) -> int:
    """Haversine distance, x1.2 for roads, at 25 km/h."""
    p1, p2 = math.radians(user.lat), math.radians(r.lat)
    dp, dl = p2 - p1, math.radians(r.lng - user.lng)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    km = 6371 * 2 * math.asin(math.sqrt(a))
    return math.ceil(km * 1.2 / 25 * 60)


def open_now(r: Restaurant, now: datetime | None = None) -> bool:
    if not r.is_open:
        return False
    if not config.ENFORCE_OPEN_HOURS:
        return True
    start, end = r.open_hours.split("-")
    t = (now or datetime.now(IST)).strftime("%H:%M")
    return start <= t < end if start < end else t >= start or t < end


def assert_serviceable(r: Restaurant, user: User) -> None:
    if r.city != user.city:
        raise g.CommerceError("NOT_SERVICEABLE", f"This restaurant is in {r.city} and cannot deliver to "
                              f"{user.city}", 409)


def _user(s, user_id: str) -> User:
    user = s.get(User, user_id)
    if not user:
        raise g.CommerceError("UNAUTHORIZED", "Unknown user", 401)
    return user


def _dish_out(d: Dish, user: User, travel: int) -> DishOut:
    reasons = g.dish_violations(d, user.diet, user.allergens)
    return DishOut(
        id=d.id, restaurant_id=d.restaurant_id, name=clean_text(d.name, 100), veg_type=d.veg_type,
        jain_friendly=d.jain_friendly, spice_level=d.spice_level, allergens=d.allergens, price=d.price,
        prep_minutes=d.prep_minutes, rating=d.rating, delivery_eta_mins=d.prep_minutes + travel,
        allowed=not reasons, blocked_reasons=reasons,
    )


def _restaurant_out(r: Restaurant, eta: int, dishes: list[DishOut] | None = None) -> RestaurantOut:
    return RestaurantOut(
        id=r.id, name=clean_text(r.name, 100), city=r.city, cuisine=r.cuisine,
        description=clean_text(r.description), rating=r.rating, price_band=r.price_band,
        is_open=open_now(r), open_hours=r.open_hours, delivery_eta_mins=eta, matching_dishes=dishes or [],
    )


def search_restaurants(
    user_id: str, query: str | None = None, city: str | None = None, cuisine: str | None = None,
    veg: bool | None = None, max_price: int | None = None, price_band: int | None = None,
    min_rating: float | None = None, max_eta_mins: int | None = None, min_spice: int | None = None,
    max_spice: int | None = None, open_only: bool = True, limit: int = 10,
) -> SearchResult:
    """`query` accepts comma-separated alternatives, matched against dish and restaurant names."""
    with session_scope() as s:
        user = _user(s, user_id)
        city = normalize_city(city or user.city)
        stmt = select(Restaurant).where(Restaurant.city == city)
        restaurants = {r.id: r for r in s.scalars(stmt)}
        dishes = s.scalars(select(Dish).where(Dish.restaurant_id.in_(restaurants)).order_by(Dish.id)).all()
        terms = [t.strip().lower() for t in (query or "").split(",") if t.strip()]
        grouped: dict[str, list[DishOut]] = {}
        blocked: dict[str, int] = {}
        for d in dishes:
            r = restaurants[d.restaurant_id]
            if (open_only and not open_now(r)) or (cuisine and r.cuisine.lower() != cuisine.lower()):
                continue
            if (min_rating and r.rating < min_rating) or (price_band and r.price_band != price_band):
                continue
            if terms and not any(t in d.name.lower() or t in r.name.lower() for t in terms):
                continue
            out = _dish_out(d, user, travel_minutes(user, r))
            if not out.allowed:
                for reason in out.blocked_reasons:
                    blocked[reason] = blocked.get(reason, 0) + 1
                continue
            if (veg and d.veg_type != "veg") or (max_price is not None and d.price > max_price):
                continue
            if (max_eta_mins and out.delivery_eta_mins > max_eta_mins) or \
                    (min_spice and d.spice_level < min_spice) or (max_spice and d.spice_level > max_spice):
                continue
            grouped.setdefault(r.id, []).append(out)
        results = []
        for rid, found in grouped.items():
            found.sort(key=lambda x: (-x.rating, x.price, x.id))
            results.append(_restaurant_out(restaurants[rid], min(x.delivery_eta_mins for x in found), found[:5]))
        results.sort(key=lambda x: (-x.matching_dishes[0].rating, -x.rating, x.delivery_eta_mins, x.id))
        return SearchResult(restaurants=results[: max(1, min(limit, 25))], total_found=len(results),
                            blocked_matches=blocked)


def get_menu(user_id: str, restaurant_id: str) -> Menu:
    with session_scope() as s:
        user = _user(s, user_id)
        r = s.get(Restaurant, restaurant_id)
        if not r:
            raise g.CommerceError("NOT_FOUND", "Restaurant not found", 404)
        travel = travel_minutes(user, r)
        dishes = [_dish_out(d, user, travel) for d in
                  s.scalars(select(Dish).where(Dish.restaurant_id == r.id).order_by(Dish.id))]
        eta = min((d.delivery_eta_mins for d in dishes), default=travel)
        return Menu(restaurant=_restaurant_out(r, eta), dishes=dishes)


def _cart_rows(s, user_id: str) -> list[tuple[CartItem, Dish]]:
    return list(s.execute(
        select(CartItem, Dish).join(Dish, Dish.id == CartItem.dish_id)
        .where(CartItem.user_id == user_id).order_by(CartItem.dish_id)).all())


def _cart(s, user: User) -> Cart:
    rows = _cart_rows(s, user.id)
    if not rows:
        return Cart()
    r = s.get(Restaurant, rows[0][1].restaurant_id)
    lines = [CartLine(dish_id=d.id, name=clean_text(d.name, 100), quantity=i.quantity, unit_price=d.price,
                      line_total=d.price * i.quantity, spice_level=d.spice_level) for i, d in rows]
    total = sum(x.line_total for x in lines)
    warnings = g.total_warnings(total, user.budget)
    if r.city != user.city:
        warnings.append(f"This restaurant is in {r.city} but your address is in {user.city}.")
    if not open_now(r):
        warnings.append("This restaurant is closed right now.")
    for _, d in rows:
        warnings += [f"{d.name}: {v}" for v in g.dish_violations(d, user.diet, user.allergens)]
    return Cart(restaurant_id=r.id, restaurant_name=clean_text(r.name, 100), items=lines, total=total,
                delivery_eta_mins=max(d.prep_minutes for _, d in rows) + travel_minutes(user, r),
                warnings=warnings, requires_high_value_confirmation=total > config.HIGH_VALUE_LIMIT)


def view_cart(user_id: str) -> Cart:
    with session_scope() as s:
        return _cart(s, _user(s, user_id))


def _invalidate_confirmations(s, user_id: str) -> None:
    s.execute(delete(Confirmation).where(Confirmation.user_id == user_id, Confirmation.used_at.is_(None)))


def add_to_cart(user_id: str, dish_id: str, quantity: int = 1, mode: str = "add",
                replace_cart: bool = False) -> Cart:
    """mode='add' increases the quantity; mode='set' replaces it (0 removes the dish)."""
    if mode not in ("add", "set") or not 0 <= quantity <= 50 or (mode == "add" and quantity == 0):
        raise g.CommerceError("INVALID_QUANTITY", "quantity must be 1-50 ('set' also allows 0 to remove)", 422)
    with session_scope() as s:
        user = _user(s, user_id)
        dish = s.get(Dish, dish_id)
        if not dish:
            raise g.CommerceError("NOT_FOUND", "Dish not found", 404)
        item = s.get(CartItem, (user_id, dish_id))
        if quantity == 0:
            if item:
                s.delete(item)
        else:
            g.assert_dish_allowed(dish, user)
            assert_serviceable(s.get(Restaurant, dish.restaurant_id), user)
            if not open_now(s.get(Restaurant, dish.restaurant_id)):
                raise g.CommerceError("RESTAURANT_CLOSED", "This restaurant is not taking orders", 409)
            others = {d.restaurant_id for _, d in _cart_rows(s, user_id)} - {dish.restaurant_id}
            if others:
                if not replace_cart:
                    raise g.CommerceError("CART_RESTAURANT_MISMATCH",
                                          "Your cart has another restaurant. Pass replace_cart=true to start over.", 409)
                s.execute(delete(CartItem).where(CartItem.user_id == user_id))
                item = None
            new_qty = quantity if mode == "set" or not item else item.quantity + quantity
            if new_qty > 50:
                raise g.CommerceError("INVALID_QUANTITY", "At most 50 of one dish", 422)
            if item:
                item.quantity = new_qty
            else:
                s.add(CartItem(user_id=user_id, dish_id=dish_id, quantity=new_qty))
        _invalidate_confirmations(s, user_id)
        s.flush()
        return _cart(s, user)


def clear_cart(user_id: str) -> Cart:
    with session_scope() as s:
        s.execute(delete(CartItem).where(CartItem.user_id == user_id))
        _invalidate_confirmations(s, user_id)
    return Cart()


def _checked_cart(s, user: User) -> tuple[Cart, str]:
    """Re-run every guardrail against current data, then fingerprint what the user is agreeing to."""
    rows = _cart_rows(s, user.id)
    if not rows:
        raise g.CommerceError("EMPTY_CART", "Your cart is empty", 409)
    for _, dish in rows:
        g.assert_dish_allowed(dish, user)
    assert_serviceable(s.get(Restaurant, rows[0][1].restaurant_id), user)
    if not open_now(s.get(Restaurant, rows[0][1].restaurant_id)):
        raise g.CommerceError("RESTAURANT_CLOSED", "This restaurant is not taking orders", 409)
    payload = [[i.dish_id, i.quantity, d.price] for i, d in rows] + [user.address, user.lat, user.lng]
    return _cart(s, user), hashlib.sha256(json.dumps(payload).encode()).hexdigest()


def preview_order(user_id: str) -> Preview:
    with session_scope() as s:
        user = _user(s, user_id)
        cart, cart_hash = _checked_cart(s, user)
        _invalidate_confirmations(s, user_id)  # only the newest preview is ever valid
        conf = Confirmation(id="cnf_" + secrets.token_urlsafe(18), user_id=user_id, cart_hash=cart_hash,
                            total=cart.total, expires_at=time.time() + config.CONFIRMATION_TTL)
        s.add(conf)
        return Preview(confirmation_id=conf.id, expires_at=conf.expires_at, cart=cart, delivery_address=user.address)


def _order_out(s, o: Order) -> OrderOut:
    return OrderOut(order_id=o.id, restaurant_id=o.restaurant_id,
                    restaurant_name=clean_text(s.get(Restaurant, o.restaurant_id).name, 100), status=o.status,
                    items=o.items, total=o.total, delivery_address=o.address, eta_mins=o.eta_mins,
                    created_at=o.created_at)


def place_order(user_id: str, confirmation_id: str, confirm_high_value: bool = False) -> OrderOut:
    """Large orders need two different confirmation IDs, whatever the client claims."""
    try:
        return _place(user_id, confirmation_id, confirm_high_value)
    except _SecondStep as step:
        raise g.CommerceError("HIGH_VALUE_CONFIRMATION_REQUIRED",
            f"Total ₹{step.args[1]} is above ₹{config.HIGH_VALUE_LIMIT}. Ask the user again, then call place_order "
            f"with confirmation_id {step.args[0]} and confirm_high_value=true.", 409) from None


class _SecondStep(Exception):
    pass


def _place(user_id: str, confirmation_id: str, confirm_high_value: bool = False) -> OrderOut:
    global _orders_in_flight
    with session_scope() as s:
        user = _user(s, user_id)
        conf = s.get(Confirmation, confirmation_id or "")
        if not conf or conf.user_id != user_id:
            raise g.CommerceError("INVALID_CONFIRMATION", "Unknown confirmation_id. Call preview_order first.", 409)
        if conf.used_at is not None:
            raise g.CommerceError("CONFIRMATION_USED", "This confirmation was already used", 409)
        if conf.expires_at <= time.time():
            raise g.CommerceError("CONFIRMATION_EXPIRED", "Confirmation expired. Preview the order again.", 409)
        cart, cart_hash = _checked_cart(s, user)
        if cart_hash != conf.cart_hash:
            raise g.CommerceError("CART_CHANGED", "Cart or address changed. Preview the order again.", 409)
        second = conf.id.startswith("cnf2_")
        next_id = None
        if cart.total > config.HIGH_VALUE_LIMIT and not (second and confirm_high_value is True):
            next_id = conf.id if second else "cnf2_" + secrets.token_urlsafe(18)
            if not second:
                conf.used_at = time.time()
                s.add(Confirmation(id=next_id, user_id=user_id, cart_hash=cart_hash, total=cart.total,
                                   expires_at=conf.expires_at))
        if next_id:
            s.commit()
            raise _SecondStep(next_id, cart.total)
        claimed = s.execute(update(Confirmation).where(
            Confirmation.id == conf.id, Confirmation.used_at.is_(None)).values(used_at=time.time()))
        if claimed.rowcount != 1:
            raise g.CommerceError("CONFIRMATION_USED", "This confirmation was already used", 409)
        order = Order(id="ord_" + secrets.token_hex(8), user_id=user_id, restaurant_id=cart.restaurant_id,
                      confirmation_id=conf.id, items=[x.model_dump() for x in cart.items], total=cart.total,
                      address=user.address, status=FLOW[0], eta_mins=cart.delivery_eta_mins,
                      created_at=time.time(), updated_at=time.time())
        s.add(order)
        s.execute(delete(CartItem).where(CartItem.user_id == user_id))
        s.flush()
        result = _order_out(s, order)
    _orders_in_flight = True  # again after commit, in case a simulator tick ran in between
    return result


def _own_order(s, user_id: str, order_id: str) -> Order:
    o = s.get(Order, order_id)
    if not o or o.user_id != user_id:  # same answer for both, so ids cannot be probed
        raise g.CommerceError("NOT_FOUND", "Order not found", 404)
    return o


def track_order(user_id: str, order_id: str) -> OrderOut:
    with session_scope() as s:
        return _order_out(s, _own_order(s, user_id, order_id))


def list_orders(user_id: str) -> list[OrderOut]:
    with session_scope() as s:
        rows = s.scalars(select(Order).where(Order.user_id == user_id).order_by(Order.created_at.desc()).limit(50))
        return [_order_out(s, o) for o in rows]


def cancel_order(user_id: str, order_id: str) -> OrderOut:
    with session_scope() as s:
        o = _own_order(s, user_id, order_id)
        changed = s.execute(update(Order).where(Order.id == o.id, Order.status.in_(FLOW[:2]))
                            .values(status="CANCELLED", updated_at=time.time()))
        if changed.rowcount != 1:
            raise g.CommerceError("CANNOT_CANCEL", "Orders can only be cancelled before preparation starts", 409)
        s.refresh(o)
        return _order_out(s, o)


def advance_order(user_id: str, order_id: str, reset: bool = False) -> OrderOut:
    with session_scope() as s:
        o = _own_order(s, user_id, order_id)
        global _orders_in_flight
        _orders_in_flight = True
        if reset:
            o.status = FLOW[0]
        elif o.status in FLOW[:-1]:
            o.status = FLOW[FLOW.index(o.status) + 1]
        o.updated_at = time.time()
        return _order_out(s, o)


def simulator_tick(interval: float) -> int:
    """Advance each active order that has waited at least `interval` seconds."""
    global _orders_in_flight
    if not _orders_in_flight:
        return 0
    moved = 0
    _orders_in_flight = False  # cleared before reading, so an order placed meanwhile sets it again
    with session_scope() as s:
        active = s.scalars(select(Order).where(Order.status.in_(FLOW[:-1]))).all()
        if active:
            _orders_in_flight = True
        due = [o for o in active if o.updated_at <= time.time() - interval]
        for o in due:
            result = s.execute(update(Order).where(Order.id == o.id, Order.status == o.status)
                               .values(status=FLOW[FLOW.index(o.status) + 1], updated_at=time.time()))
            moved += result.rowcount
    return moved


def preferences(user_id: str) -> dict:
    """G2: memory derived from this user's own past orders. Nothing extra is stored."""
    orders = [o for o in list_orders(user_id) if o.status != "CANCELLED"]
    if not orders:
        return {"order_count": 0, "favourite_dishes": [], "average_total": 0, "last_order": None}
    counts: dict[str, int] = {}
    for o in orders:
        for line in o.items:
            name = re.sub(r" \((Combo|Large|Regular|Special)\)$", "", line.name)
            counts[name] = counts.get(name, 0) + line.quantity
    return {"order_count": len(orders), "favourite_dishes": sorted(counts, key=lambda k: -counts[k])[:3],
            "average_total": round(mean(o.total for o in orders)), "last_order": orders[0].model_dump()}
