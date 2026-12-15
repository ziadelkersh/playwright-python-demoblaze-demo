# Playwright (Python): CLI, MCP server, xdist parallelism, self-healing locators

The Python version of the same Playwright project: pytest-playwright instead of the
Node test runner, xdist for workers, pytest-split for shards, and the same
self-healing locator layer, written the way Python does it.

Nine tests against [Demoblaze](https://www.demoblaze.com), a public demo store with a
sign-up, a login, product pages, a cart and an order form. All nine pass.

## Stack

| Piece | Version |
| --- | --- |
| Python | 3.10+ (CI uses 3.12) |
| Playwright | 1.56 |
| pytest | 8.3 |
| pytest-playwright | 0.7 |
| pytest-xdist | 3.6 (workers) |
| pytest-split | 0.10 (shards) |
| Playwright MCP | 0.0.87 (needs Node for the MCP session only) |
| CI | GitHub Actions, 3 shards |

## Quick start

```bash
pip install -r requirements.txt
python -m playwright install chromium

pytest                 # nine tests
pytest -n 4            # four xdist workers
pytest -q --splits 3 --group 1   # one shard of three
pytest -m cart         # one area
python scripts/mcp_explore.py    # drive the MCP server, write docs/mcp-session.md
```

## The self-healing layer

A locator is a named list of strategies, in priority order:

```python
"login_username": SelfHealingLocator(
    "login.username",
    [
        Strategy("id", lambda page: page.locator("#loginusername")),
        Strategy("name", lambda page: page.locator("input[name='username']")),
        Strategy("modal label", lambda page: page.locator("#logInModal input[type='text']")),
    ],
),
```

`resolve(page)` tries each strategy, gives each one a slice of the total wait, returns
the first locator that finds a visible element, and records a `HealingEvent` when a
fallback was the one that worked. If nothing resolves it raises with every strategy
listed.

The tests assert it in both directions:

- `test_healing.py::test_a_renamed_id_is_healed_and_recorded` builds the home page with
  `after_front_end_change()`, where the username locator's primary strategy points at an
  id that is not in the page. The login still works, the healing is recorded, and the
  event names the broken strategy, the strategy that worked and the fallback index.
- `test_healing.py::test_a_clean_run_reports_no_healing` asserts the report is empty on
  a normal run.

An autouse fixture in `conftest.py` clears the report before every test and prints the
summary after it, so healing is visible in the pytest output even when a test passes.

## The three tool pillars

- **CLI**: `pytest` with markers (`-m catalog`, `-m login`, `-m cart`, `-m healing`),
  `-n` workers, `--splits/--group` shards, `--headed`, `--browser firefox`, `-k`
  filtering, plus Playwright's own `playwright codegen` and `playwright show-trace`.
- **MCP**: `scripts/mcp_explore.py` starts the real `@playwright/mcp` server over stdio,
  speaks JSON-RPC to it, lists its 25 tools, navigates to the store, snapshots it, opens
  the first product and confirms the product page. The session is in
  `docs/mcp-session.md`.
- **Parallel**: xdist workers (`-n`) and pytest-split shards, with a 3-shard CI matrix
  running `pytest -n 2 --splits 3 --group N`. Measured numbers in `LOG.md`.

## Project structure

```
framework/config.py           every setting, from env vars with defaults
framework/healing.py          Strategy, HealingEvent, HealingReport, SelfHealingLocator
framework/users.py            test data: a fresh account per run, created through the UI
framework/pages/base_page.py  the base URL and navigation
framework/pages/home_page.py  the store front, its locator sets and the login flow
framework/pages/product_page.py
framework/pages/cart_page.py
conftest.py                   fixtures: the page objects, the user, the healing report
tests/                        catalog, login, cart, healing
scripts/mcp_explore.py        the real MCP session
docs/mcp-session.md           what the server actually returned
```

## Tests

| Test | What it covers |
| --- | --- |
| `test_catalog.py::test_home_lists_products` | the store front lists its products |
| `test_catalog.py::test_laptops_category_filters_the_list` | the Laptops category replaces the grid |
| `test_login.py::test_a_new_user_can_sign_up_and_log_in` | sign up through the UI, then log in |
| `test_login.py::test_a_wrong_password_is_rejected` | the error dialog says the password is wrong |
| `test_cart.py::test_product_page_shows_name_and_price` | product page name and price |
| `test_cart.py::test_add_to_cart_shows_the_item_and_the_total` | the item reaches the cart and the total matches |
| `test_cart.py::test_checkout_places_an_order` | the order form and the confirmation |
| `test_healing.py::test_a_renamed_id_is_healed_and_recorded` | a broken primary strategy is healed and reported |
| `test_healing.py::test_a_clean_run_reports_no_healing` | a clean run reports nothing |

## Where to add things

- **A test**: a file in `tests/`, taking the page fixture it needs by name.
- **A page**: a class in `framework/pages/` extending `BasePage`, with its locators as
  `SelfHealingLocator`s, then a fixture in `conftest.py`.
- **A config value**: one line in `framework/config.py`. Nothing else reads `os.environ`.
- **A locator strategy**: another `Strategy` in that locator's list. Order is priority,
  and every strategy must be an honest way of describing the same control.

## What I would add next

- A per-run healing summary written to a file, and a failure when a locator heals more
  than N times.
- Screenshots and Playwright traces attached to failed tests (pytest-playwright already
  supports both; they are a flag away).
- A browser matrix (Chromium, Firefox, WebKit) using pytest-playwright's `--browser`.
- API-level setup for the account, so the sign-up flow is tested once and reused.
