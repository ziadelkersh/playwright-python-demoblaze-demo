"""The self-healing layer, asserted in both directions."""
import pytest

from framework.healing import report
from framework.pages.home_page import HomePage
from framework.users import User


@pytest.mark.healing
def test_a_renamed_id_is_healed_and_recorded(home_page_after_front_end_change: HomePage, user: User) -> None:
    # The username field's primary strategy points at an id that is not in the page.
    home_page_after_front_end_change.login(user.username, user.password)

    assert user.username in home_page_after_front_end_change.signed_in_user()

    assert report.is_healed("login.username"), report.summary()
    event = next(event for event in report.events() if event.locator == "login.username")
    assert event.broken_strategy.startswith("old id")
    assert event.used_strategy == "id"
    assert event.fallback_index == 1
    assert len(report.events()) == 1, report.summary()


@pytest.mark.healing
def test_a_clean_run_reports_no_healing(home_page: HomePage) -> None:
    home_page.product_names()

    assert report.events() == [], report.summary()
    assert report.is_healed("home.productCards") is False
