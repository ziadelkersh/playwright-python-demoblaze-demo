"""Fixtures: the seam where a new page and its test data are wired in."""
from __future__ import annotations

import pytest
from playwright.sync_api import Page

from framework.config import config
from framework.healing import report
from framework.pages.home_page import HomePage, after_front_end_change
from framework.users import User, new_user, sign_up


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args: dict) -> dict:
    """Headless by default, from the single config seam."""
    return {**browser_type_launch_args, "headless": config.headless}


@pytest.fixture(autouse=True)
def healing_report():
    """Clears the healing report before every test and prints it afterwards."""
    report.reset()
    yield report
    print("\n" + report.summary())


@pytest.fixture
def home_page(page: Page) -> HomePage:
    return HomePage(page).open().wait_until_loaded()


@pytest.fixture
def home_page_after_front_end_change(page: Page) -> HomePage:
    """The same page, with the username locator's primary strategy broken on purpose."""
    return HomePage(page, after_front_end_change()).open().wait_until_loaded()


@pytest.fixture
def user(home_page: HomePage) -> User:
    """A brand new account, created through the UI on the page that is already open."""
    created = new_user()
    message = sign_up(home_page.page, created)
    assert "successful" in message.lower(), f"signup failed: {message}"
    return created
