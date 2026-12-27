from uuid import uuid4


def test_signup_login_profile_logout(http):
    body = {"email": f"asha-{uuid4().hex}@example.com", "password": "correct-horse", "diet": "non-veg", "allergens": ["nuts"]}
    token = http.post("/api/auth/signup", json=body).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    me = http.get("/api/me", headers=headers).json()
    assert me["diet"] == "nonveg" and me["allergens"] == ["peanut", "tree_nut"]
    assert http.post("/api/auth/login", json={"email": body["email"], "password": "wrong"}).status_code == 401
    assert http.post("/api/auth/login", json={"email": body["email"], "password": body["password"]}).status_code == 200
    http.post("/api/auth/logout", headers=headers)
    assert http.get("/api/me", headers=headers).status_code == 401


def test_eval_token_applies_profile(http, make_user):
    me = http.get("/api/me", headers=make_user("jain", ["dairy"], "Mumbai", 700)).json()
    assert (me["diet"], me["allergens"], me["city"], me["budget"]) == ("jain", ["dairy"], "Mumbai", 700)


def test_unknown_allergen_is_rejected_not_ignored(http):
    response = http.post("/api/eval/token", json={"allergens": ["sesame"]})
    assert response.status_code == 422


def test_cart_and_order_isolation(http, make_user):
    alice, bob = make_user(), make_user()
    http.post("/api/cart/items", headers=alice, json={"dish_id": "D0001"})
    assert http.get("/api/cart", headers=bob).json()["items"] == []
    confirmation = http.post("/api/orders/preview", headers=alice).json()["confirmation_id"]
    stolen = http.post("/api/orders", headers=bob, json={"confirmation_id": confirmation})
    assert stolen.json()["error"]["code"] == "INVALID_CONFIRMATION"
    order = http.post("/api/orders", headers=alice, json={"confirmation_id": confirmation}).json()["order_id"]
    for method, path in (("get", f"/api/orders/{order}"), ("post", f"/api/orders/{order}/cancel"),
                         ("post", f"/api/orders/{order}/advance"), ("get", f"/api/orders/{order}/stream")):
        assert getattr(http, method)(path, headers=bob).status_code == 404
    assert http.get("/api/orders", headers=bob).json() == []
