"""Test data helpers. The only place that invents values."""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from playwright.sync_api import Page


@dataclass(frozen=True)
class User:
    username: str
    password: str


def new_user() -> User:
    """A fresh account per run, so a repeated run never collides with the last one."""
    return User(username=f"ziadtest{uuid.uuid4().hex[:8]}", password="Passw0rd!")


def sign_up(page: Page, user: User) -> str:
    """Creates the account through the UI and returns the dialog message."""
    messages: list[str] = []
    page.once("dialog", lambda dialog: (messages.append(dialog.message), dialog.accept()))
    page.locator("#signin2").click()
    page.locator("#sign-username").wait_for(state="visible")
    page.locator("#sign-username").fill(user.username)
    page.locator("#sign-password").fill(user.password)
    page.locator("button[onclick='register()']").click()
    page.wait_for_timeout(1500)
    return messages[0] if messages else ""
