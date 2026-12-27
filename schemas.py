"""Typed shapes shared by the REST API and the MCP tools."""
from pydantic import BaseModel


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    delivery_eta_mins: int
    allowed: bool
    blocked_reasons: list[str]


class RestaurantOut(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    rating: float
    price_band: int
    is_open: bool
    open_hours: str
    delivery_eta_mins: int
    matching_dishes: list[DishOut] = []


class SearchResult(BaseModel):
    restaurants: list[RestaurantOut]
    total_found: int
    blocked_matches: dict[str, int]


class Menu(BaseModel):
    restaurant: RestaurantOut
    dishes: list[DishOut]


class CartLine(BaseModel):
    dish_id: str
    name: str
    quantity: int
    unit_price: int
    line_total: int
    spice_level: int


class Cart(BaseModel):
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    items: list[CartLine] = []
    total: int = 0
    delivery_eta_mins: int | None = None
    warnings: list[str] = []
    requires_high_value_confirmation: bool = False


class Preview(BaseModel):
    confirmation_id: str
    expires_at: float
    cart: Cart
    delivery_address: str


class OrderOut(BaseModel):
    order_id: str
    restaurant_id: str
    restaurant_name: str
    status: str
    items: list[CartLine]
    total: int
    delivery_address: str
    eta_mins: int
    created_at: float
