from __future__ import annotations

from playwright.sync_api import Page

from framework.healing import SelfHealingLocator, Strategy
from framework.pages.base_page import BasePage


class ProductPage(BasePage):
    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.name = SelfHealingLocator(
            "product.name",
            [
                Strategy("page heading", lambda page: page.locator("h2")),
                Strategy("product title", lambda page: page.locator(".name")),
            ],
        )
        self.price = SelfHealingLocator(
            "product.price",
            [
                Strategy("price container", lambda page: page.locator(".price-container")),
                Strategy("heading text", lambda page: page.locator("h3.price-container")),
            ],
        )
        self.add_to_cart = SelfHealingLocator(
            "product.addToCart",
            [
                Strategy("onclick", lambda page: page.locator("a[onclick^='addToCart']")),
                Strategy("link text", lambda page: page.get_by_role("link", name="Add to cart")),
            ],
        )

    def wait_until_loaded(self) -> "ProductPage":
        self.name.resolve(self.page).wait_for(state="visible")
        return self

    def product_name(self) -> str:
        return self.name.resolve(self.page).inner_text().strip()

    def product_price(self) -> str:
        return self.price.resolve(self.page).inner_text().strip()

    def price_value(self) -> int:
        text = self.product_price()
        digits = "".join(character for character in text.split("*")[0] if character.isdigit())
        return int(digits)

    def add_product_to_cart(self) -> "ProductPage":
        self.add_to_cart.resolve(self.page).click()
        return self
