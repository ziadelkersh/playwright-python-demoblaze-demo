"""What every page shares: the page handle, the base URL and navigation."""
from __future__ import annotations

from playwright.sync_api import Page

from framework.config import config


class BasePage:
    path = "/"

    def __init__(self, page: Page) -> None:
        self.page = page

    def open(self) -> "BasePage":
        self.page.goto(f"{config.base_url}{self.path}")
        return self

    def title(self) -> str:
        return self.page.title()
