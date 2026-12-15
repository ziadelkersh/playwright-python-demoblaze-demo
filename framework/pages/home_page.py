"""The Demoblaze store front, expressed as intent.

Locators live here as SelfHealingLocator instances with ordered strategies, so a
renamed id degrades the page instead of breaking the tests.
"""
from __future__ import annotations

from playwright.sync_api import Page

from framework.config import config
from framework.healing import SelfHealingLocator, Strategy
from framework.pages.base_page import BasePage


def standard_locators() -> dict[str, SelfHealingLocator]:
    return {
        "login_link": SelfHealingLocator(
            "home.loginLink",
            [
                Strategy("id", lambda page: page.locator("#login2")),
                Strategy("link text", lambda page: page.get_by_role("link", name="Log in")),
            ],
        ),
        "signup_link": SelfHealingLocator(
            "home.signupLink",
            [
                Strategy("id", lambda page: page.locator("#signin2")),
                Strategy("link text", lambda page: page.get_by_role("link", name="Sign up")),
            ],
        ),
        "login_username": SelfHealingLocator(
            "login.username",
            [
                Strategy("id", lambda page: page.locator("#loginusername")),
                Strategy("name", lambda page: page.locator("input[name='username']")),
                Strategy("modal label", lambda page: page.locator("#logInModal input[type='text']")),
            ],
        ),
        "login_password": SelfHealingLocator(
            "login.password",
            [
                Strategy("id", lambda page: page.locator("#loginpassword")),
                Strategy("name", lambda page: page.locator("input[name='password']")),
                Strategy("modal input", lambda page: page.locator("#logInModal input[type='password']")),
            ],
        ),
        "login_submit": SelfHealingLocator(
            "login.submit",
            [
                Strategy("onclick", lambda page: page.locator("button[onclick='logIn()']")),
                Strategy("button text", lambda page: page.locator("#logInModal").get_by_role("button", name="Log in")),
            ],
        ),
        "signed_in_user": SelfHealingLocator(
            "home.signedInUser",
            [
                Strategy("id", lambda page: page.locator("#nameofuser")),
                Strategy("navbar text", lambda page: page.locator("#navbarExample a").filter(has_text="Welcome")),
            ],
        ),
        "product_cards": SelfHealingLocator(
            "home.productCards",
            [
                Strategy("card title", lambda page: page.locator(".card-title")),
                Strategy("card block", lambda page: page.locator(".card-block .card-title")),
            ],
        ),
        "laptops_category": SelfHealingLocator(
            "home.laptopsCategory",
            [
                Strategy("category link", lambda page: page.get_by_role("link", name="Laptops")),
                Strategy("text", lambda page: page.locator("#itemc", has_text="Laptops")),
            ],
        ),
        "cart_link": SelfHealingLocator(
            "home.cartLink",
            [
                Strategy("id", lambda page: page.locator("#cartur")),
                Strategy("link text", lambda page: page.get_by_role("link", name="Cart")),
            ],
        ),
    }


def after_front_end_change() -> dict[str, SelfHealingLocator]:
    """The same page after somebody renamed the username field on the front end."""
    locators = standard_locators()
    locators["login_username"] = locators["login_username"].with_broken_primary(
        Strategy("old id (no longer in the page)", lambda page: page.locator("#user-name"))
    )
    return locators


class HomePage(BasePage):
    path = "/"

    def __init__(self, page: Page, locators: dict[str, SelfHealingLocator] | None = None) -> None:
        super().__init__(page)
        self.locators = locators or standard_locators()

    def wait_until_loaded(self) -> "HomePage":
        self.locators["product_cards"].resolve(self.page).first.wait_for(
            state="visible", timeout=config.action_timeout_ms
        )
        # This app binds its modals with jQuery through inline onclick handlers. If a
        # test clicks before jQuery is ready, the click lands on nothing, so the page
        # is not "loaded" until the library is.
        self.page.wait_for_function("() => typeof window.jQuery === 'function'")
        return self

    def product_names(self) -> list[str]:
        cards = self.locators["product_cards"].resolve(self.page)
        return [name.strip() for name in cards.all_inner_texts()]

    def open_product(self, name: str) -> "ProductPage":
        self.page.get_by_role("link", name=name, exact=True).click()
        return ProductPage(self.page).wait_until_loaded()

    def filter_by_laptops(self) -> "HomePage":
        self.locators["laptops_category"].resolve(self.page).click()
        # Wait for the filtered list, not for a fixed delay: the category request is
        # asynchronous and the product grid is replaced when it returns.
        self.page.get_by_role("link", name="MacBook air").wait_for(state="visible")
        return self

    def open_login(self) -> "HomePage":
        self.locators["login_link"].resolve(self.page).click()
        self.locators["login_username"].resolve(self.page).wait_for(state="visible")
        return self

    def login(self, username: str, password: str) -> "HomePage":
        self.open_login()
        self.locators["login_username"].resolve(self.page).fill(username)
        self.locators["login_password"].resolve(self.page).fill(password)
        self.locators["login_submit"].resolve(self.page).click()
        self.page.wait_for_timeout(1500)
        return self

    def signed_in_user(self) -> str:
        return self.locators["signed_in_user"].resolve(self.page).inner_text().strip()

    def open_cart(self) -> "CartPage":
        self.locators["cart_link"].resolve(self.page).click()
        return CartPage(self.page).wait_until_loaded()


from framework.pages.cart_page import CartPage  # noqa: E402  (avoids a circular import)
from framework.pages.product_page import ProductPage  # noqa: E402
