"""Product page, cart and checkout."""
import pytest

from framework.pages.home_page import HomePage


@pytest.mark.cart
def test_product_page_shows_name_and_price(home_page: HomePage) -> None:
    product = home_page.open_product("Samsung galaxy s6")

    assert product.product_name() == "Samsung galaxy s6"
    assert product.price_value() == 360


@pytest.mark.cart
def test_add_to_cart_shows_the_item_and_the_total(home_page: HomePage) -> None:
    product = home_page.open_product("Samsung galaxy s6")
    price = product.price_value()
    product.add_product_to_cart()

    cart = home_page.open_cart()

    assert "Samsung galaxy s6" in cart.item_names()
    assert cart.total_value() == price


@pytest.mark.cart
def test_checkout_places_an_order(home_page: HomePage) -> None:
    product = home_page.open_product("Nokia lumia 1520")
    product.add_product_to_cart()
    cart = home_page.open_cart()

    cart.checkout(
        {
            "name": "Ziad Tester",
            "country": "Egypt",
            "city": "Alexandria",
            "card": "4111111111111111",
            "month": "12",
            "year": "2026",
        }
    )

    assert "Thank you for your purchase" in cart.confirmation_text()
