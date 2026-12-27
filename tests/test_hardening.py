import pytest
from twiggy import config, services
from twiggy.genie.language import stated_allergens


def buy(http, user):
    http.post("/api/cart/items", headers=user, json={"dish_id": "D0001"})
    return http.post("/api/orders/preview", headers=user).json()["confirmation_id"]


def place(http, user, cid):
    return http.post("/api/orders", headers=user, json={"confirmation_id": cid})


def test_replay_and_other_users_are_refused(http, make_user):
    one, two = make_user(), make_user()
    cid = buy(http, one)
    assert place(http, two, cid).status_code == 409
    assert http.get("/api/cart", headers=two).json()["items"] == []
    order = place(http, one, cid).json()
    assert place(http, one, cid).status_code == 409
    assert http.get(f"/api/orders/{order['order_id']}", headers=two).status_code == 404


def test_expired_confirmation(http, make_user, monkeypatch):
    monkeypatch.setattr(config, "CONFIRMATION_TTL", -1)
    user = make_user()
    assert place(http, user, buy(http, user)).json()["error"]["code"] == "CONFIRMATION_EXPIRED"


def test_restaurant_closing_after_preview(http, make_user, monkeypatch):
    user = make_user()
    cid = buy(http, user)
    monkeypatch.setattr(services, "open_now", lambda *a, **k: False)
    assert place(http, user, cid).json()["error"]["code"] == "RESTAURANT_CLOSED"


@pytest.mark.parametrize("text,expected", [
    ("I am allergic to peanuts", "peanut"), ("I can't eat peanuts", "peanut"),
    ("I'm intolerant to dairy", "dairy"), ("peanut se allergy hai", "peanut"),
    ("no soy and peanuts please", "peanut")])
def test_allergy_phrasings(text, expected):
    assert expected in stated_allergens(text)
