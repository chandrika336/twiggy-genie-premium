"""Full-catalogue restriction checks, chat phrasing, delivery ETA and closing hours."""
from datetime import datetime
from types import SimpleNamespace as NS

import pytest

from twiggy import config, guardrails, services
from twiggy.genie.language import stated_allergens, stated_diet


@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
def test_every_dish_against_every_diet(dishes, diet):
    for d in dishes:
        allowed = not guardrails.dish_violations(NS(**d), diet, [])
        expected = {"veg": d["veg_type"] == "veg", "jain": d["veg_type"] == "veg" and d["jain_friendly"],
                    "eggetarian": d["veg_type"] != "nonveg", "nonveg": True}[diet]
        assert allowed == expected, d["id"]


@pytest.mark.parametrize("allergen", guardrails.ALLERGENS)
def test_every_dish_against_every_allergen(dishes, allergen):
    for d in dishes:
        assert bool(guardrails.dish_violations(NS(**d), "nonveg", [allergen])) == (allergen in d["allergens"])


@pytest.mark.parametrize("text,expected", [
    ("I am allergic to peanuts, soy and milk", {"peanut", "soy", "dairy"}),
    ("allergic to dairy, gluten", {"dairy", "gluten"}),
    ("peanut and soy allergy", {"peanut", "soy"}),
    ("I'm allergic to prawns", {"shellfish"}),
    ("allergic to cashews", {"tree_nut"}),
    ("allergy: peanut", {"peanut"}),
    ("doodh se allergy hai", {"dairy"}),
    ("mujhe moongphali se allergy hai", {"peanut"}),
    ("peanuts make me sick", {"peanut"}),
    ("milk doesn't suit me", {"dairy"}),
    ("I can't digest lactose", {"dairy"}),
    ("prawns give me a rash", {"shellfish"}),
    ("I react badly to soy and eggs", {"soy", "egg"}),
    ("doodh suit nahi karta", {"dairy"}),
    ("peanut chikki please", set()),
])
def test_allergy_lists_and_synonyms(text, expected):
    assert set(stated_allergens(text)) == expected


def test_diet_phrasing():
    assert stated_diet("I am jain") == "jain" and stated_diet("eggetarian lunch please") == "eggetarian"
    assert stated_diet("non-jain food is fine") is None and stated_diet("Jain Sweets 4 please") is None


@pytest.mark.parametrize("message,diet", [("jain food please", "jain"), ("eggetarian lunch please", "eggetarian")])
def test_chat_diet_restricts_the_cart(http, make_user, chat, dishes, message, diet):
    user = make_user()
    chat(user, message)
    assert http.get("/api/me", headers=user).json()["diet"] == diet
    by_id = {d["id"]: d for d in dishes}
    for item in http.get("/api/cart", headers=user).json()["items"]:
        assert not guardrails.dish_violations(NS(**by_id[item["dish_id"]]), diet, [])


def test_cart_eta_is_slowest_prep_plus_travel(http, make_user, dishes):
    user = make_user()
    both = [d for d in dishes if d["restaurant_id"] == "R001"][:2]
    travel = http.get("/api/restaurants/R001/menu", headers=user).json()["dishes"][0]
    travel = travel["delivery_eta_mins"] - travel["prep_minutes"]
    for d in both:
        cart = http.post("/api/cart/items", headers=user, json={"dish_id": d["id"]}).json()
    assert cart["delivery_eta_mins"] == max(d["prep_minutes"] for d in both) + travel


def test_other_city_is_not_deliverable(http, make_user):
    response = http.post("/api/cart/items", headers=make_user(city="Chennai"), json={"dish_id": "D0001"})
    assert response.json()["error"]["code"] == "NOT_SERVICEABLE"


@pytest.mark.parametrize("hours,clock,is_open", [
    ("10:00-23:00", "09:59", False), ("10:00-23:00", "10:00", True), ("10:00-23:00", "23:00", False),
    ("18:00-02:00", "17:59", False), ("18:00-02:00", "00:00", True), ("18:00-02:00", "02:00", False),
])
def test_opening_hour_boundaries(monkeypatch, hours, clock, is_open):
    monkeypatch.setattr(config, "ENFORCE_OPEN_HOURS", True)
    now = datetime(2026, 1, 1, *map(int, clock.split(":")), tzinfo=services.IST)
    assert services.open_now(NS(is_open=True, open_hours=hours), now) is is_open


def test_veg_request_is_honoured_for_nonveg_profile(http, make_user, chat, dishes):
    user = make_user()
    chat(user, "veg food please")
    by_id = {d["id"]: d for d in dishes}
    items = http.get("/api/cart", headers=user).json()["items"]
    assert items and all(by_id[i["dish_id"]]["veg_type"] == "veg" for i in items)
