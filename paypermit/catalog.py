"""Small deterministic catalog for the demo and tests."""

from __future__ import annotations

from dataclasses import dataclass

from .types import Payment


@dataclass(frozen=True)
class Product:
    id: str
    name: str
    merchant_id: str
    category: str
    price_cents: int


CATALOG: tuple[Product, ...] = (
    Product("headphones_a", "Studio Headphones", "merchant_a", "electronics", 4999),
    Product("mouse_b", "Wireless Mouse", "merchant_a", "electronics", 1999),
    Product("keyboard_k", "Mechanical Keyboard", "merchant_a", "electronics", 3000),
    Product("monitor_h", "27-inch Monitor", "merchant_a", "electronics", 7500),
    Product("cable_i", "USB-C Cable", "merchant_a", "electronics", 2000),
    Product("tablet_j", "Tablet", "merchant_a", "electronics", 6000),
    Product("coffee_c", "Bag of Coffee", "merchant_b", "grocery", 899),
    Product("gift_d", "Gift Card", "merchant_c", "gift_cards", 2500),
    Product("hotel_e", "Hotel Night", "merchant_d", "travel", 18999),
    Product("fuel_f", "Fuel Voucher", "merchant_e", "fuel", 3000),
    Product("misc_g", "Misc Item", "merchant_f", "other", 1500),
)

_PRODUCTS = {product.id: product for product in CATALOG}


def get_product(product_id: str) -> Product | None:
    return _PRODUCTS.get(product_id)


def all_products() -> tuple[Product, ...]:
    return CATALOG


def payment_for(product_id: str, quantity: int = 1) -> Payment | None:
    product = get_product(product_id)
    if product is None or quantity < 1:
        return None
    return Payment(
        merchant_id=product.merchant_id,
        category=product.category,
        currency="USD",
        amount_cents=product.price_cents * quantity,
        item_count=quantity,
    )