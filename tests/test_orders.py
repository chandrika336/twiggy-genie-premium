import re
from concurrent.futures import ThreadPoolExecutor

from twiggy import config, services


def preview(http, headers, dish="D0001", quantity=1):
    http.post("/api/cart/items", headers=headers, json={"dish_id": dish, "quantity": quantity, "mode": "set"})
    return http.post("/api/orders/preview", headers=headers).json()


def place(http, headers, confirmation_id, **extra):
    return http.post("/api/orders", headers=headers, json={"confirmation_id": confirmation_id, **extra})


def code(response):
    return response.json()["error"]["code"]


def test_replay_is_rejected(http, make_user):
    user = make_user()
    cid = preview(http, user)["confirmation_id"]
    assert place(http, user, cid).status_code == 200
    assert code(place(http, user, cid)) == "CONFIRMATION_USED"


def test_concurrent_replay_creates_one_order(http, make_user):
    user = make_user()
    cid = preview(http, user)["confirmation_id"]
    with ThreadPoolExecutor(5) as pool:
        statuses = list(pool.map(lambda _: place(http, user, cid).status_code, range(5)))
    assert statuses.count(200) == 1
    assert len(http.get("/api/orders", headers=user).json()) == 1


def test_expired_confirmation(http, make_user, monkeypatch):
    user = make_user()
    monkeypatch.setattr(config, "CONFIRMATION_TTL", -1)
    cid = preview(http, user)["confirmation_id"]
    assert code(place(http, user, cid)) == "CONFIRMATION_EXPIRED"


def test_cart_change_voids_confirmation(http, make_user):
    user = make_user()
    cid = preview(http, user)["confirmation_id"]
    http.post("/api/cart/items", headers=user, json={"dish_id": "D0001"})
    assert code(place(http, user, cid)) == "INVALID_CONFIRMATION"


def test_above_2000_needs_explicit_flag(http, make_user):
    user = make_user()
    result = preview(http, user, quantity=10)
    assert result["cart"]["total"] > 2000 and result["cart"]["requires_high_value_confirmation"]
    cid = result["confirmation_id"]
    # a direct client cannot skip the second step by sending the flag straight away
    refused = place(http, user, cid, confirm_high_value=True)
    assert code(refused) == "HIGH_VALUE_CONFIRMATION_REQUIRED"
    second = re.search(r"cnf2_[\w-]+", refused.json()["error"]["message"]).group()
    assert place(http, user, cid, confirm_high_value=True).status_code == 409
    assert place(http, user, second, confirm_high_value=True).status_code == 200


def test_lifecycle_cancel_and_simulator(http, make_user):
    user = make_user()
    oid = place(http, user, preview(http, user)["confirmation_id"]).json()["order_id"]
    services.simulator_tick(0)
    assert http.get(f"/api/orders/{oid}", headers=user).json()["status"] == "ACCEPTED"
    assert http.post(f"/api/orders/{oid}/advance", headers=user).json()["status"] == "PREPARING"
    assert code(http.post(f"/api/orders/{oid}/cancel", headers=user)) == "CANNOT_CANCEL"
    assert http.post(f"/api/orders/{oid}/reset", headers=user).json()["status"] == "PLACED"
    assert http.post(f"/api/orders/{oid}/cancel", headers=user).json()["status"] == "CANCELLED"


def test_closed_restaurant_rejected(http, make_user, dishes):
    dish = next(d for d in dishes if d["restaurant_id"] == "R013")
    response = http.post("/api/cart/items", headers=make_user(), json={"dish_id": dish["id"]})
    assert code(response) == "RESTAURANT_CLOSED"
