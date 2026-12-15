"""Signing in."""
import pytest

from framework.pages.home_page import HomePage
from framework.users import User


@pytest.mark.login
def test_a_new_user_can_sign_up_and_log_in(home_page: HomePage, user: User) -> None:
    home_page.login(user.username, user.password)

    assert user.username in home_page.signed_in_user()


@pytest.mark.login
def test_a_wrong_password_is_rejected(page, home_page: HomePage, user: User) -> None:
    messages: list[str] = []
    page.once("dialog", lambda dialog: (messages.append(dialog.message), dialog.accept()))

    home_page.login(user.username, "not-the-password")

    assert messages, "expected an error dialog"
    assert "wrong password" in messages[0].lower()
