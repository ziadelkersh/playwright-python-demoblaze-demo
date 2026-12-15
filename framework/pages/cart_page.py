from __future__ import annotations

from playwright.sync_api import Page

from framework.healing import SelfHealingLocator, Strategy
from framework.pages.base_page import BasePage


class CartPage(BasePage):
    path = "/cart.html"

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.rows = SelfHealingLocator(
            "cart.rows",
            [
                Strategy("table body rows", lambda page: page.locator("#tbodyid tr")),
                Strategy("table rows", lambda page: page.locator("table tbody tr")),
            ],
        )
        self.total = SelfHealingLocator(
            "cart.total",
            [
                Strategy("id", lambda page: page.locator("#totalp")),
                Strategy("heading", lambda page: page.get_by_role("heading", name="$")),
            ],
        )
        self.place_order = SelfHealingLocator(
            "cart.placeOrder",
            [
                Strategy("button text", lambda page: page.get_by_role("button", name="Place Order")),
                Strategy("class", lambda page: page.locator("button.btn-success")),
            ],
        )
        self.order_name = SelfHealingLocator(
            "order.name",
            [
                Strategy("id", lambda page: page.locator("#name")),
                Strategy("modal label", lambda page: page.locator("#orderModal input[type='text']").first),
            ],
        )
        self.order_country = SelfHealingLocator(
            "order.country",
            [Strategy("id", lambda page: page.locator("#country"))],
        )
        self.order_city = SelfHealingLocator(
            "order.city",
            [Strategy("id", lambda page: page.locator("#city"))],
        )
        self.order_card = SelfHealingLocator(
            "order.card",
            [Strategy("id", lambda page: page.locator("#card"))],
        )
        self.order_month = SelfHealingLocator(
            "order.month",
            [Strategy("id", lambda page: page.locator("#month"))],
        )
        self.order_year = SelfHealingLocator(
            "order.year",
            [Strategy("id", lambda page: page.locator("#year"))],
        )
        self.purchase = SelfHealingLocator(
            "order.purchase",
            [
                Strategy("onclick", lambda page: page.locator("button[onclick='purchaseOrder()']")),
                Strategy("button text", lambda page: page.get_by_role("button", name="Purchase")),
            ],
        )
        self.confirmation = SelfHealingLocator(
            "order.confirmation",
            [
                Strategy("sweet alert heading", lambda page: page.locator(".sweet-alert h2")),
                Strategy("dialog heading", lambda page: page.get_by_role("heading")),
            ],
        )

    def wait_until_loaded(self) -> "CartPage":
        self.place_order.resolve(self.page).wait_for(state="visible")
        return self

    def item_names(self) -> list[str]:
        cells = self.rows.resolve(self.page).locator("td:nth-child(2)")
        return [name.strip() for name in cells.all_inner_texts()]

    def total_value(self) -> int:
        return int(self.total.resolve(self.page).inner_text().strip())

    def checkout(self, details: dict[str, str]) -> "CartPage":
        self.place_order.resolve(self.page).click()
        self.page.locator("#orderModal").wait_for(state="visible")
        self.order_name.resolve(self.page).fill(details["name"])
        self.order_country.resolve(self.page).fill(details["country"])
        self.order_city.resolve(self.page).fill(details["city"])
        self.order_card.resolve(self.page).fill(details["card"])
        self.order_month.resolve(self.page).fill(details["month"])
        self.order_year.resolve(self.page).fill(details["year"])
        self.purchase.resolve(self.page).click()
        self.confirmation.resolve(self.page).wait_for(state="visible")
        return self

    def confirmation_text(self) -> str:
        return self.confirmation.resolve(self.page).inner_text().strip()
