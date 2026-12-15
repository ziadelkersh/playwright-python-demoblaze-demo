# Notes to myself: how this Python project works

The third Playwright repo in this account. The JavaScript one has no type system and no
healing layer, the TypeScript one added both; this one is the same design expressed the
way Python and pytest want it. The healing layer gets the most space, because it is the
part worth understanding.

## The layout, and what each part owns

```
framework/config.py            every setting, read from env vars, with defaults
framework/healing.py           Strategy, HealingEvent, HealingReport, SelfHealingLocator
framework/users.py             test data: a fresh account per run, created through the UI
framework/pages/base_page.py   the base URL and navigation
framework/pages/home_page.py   the store front, its locator sets, the login flow
framework/pages/product_page.py
framework/pages/cart_page.py
conftest.py                    fixtures: page objects, the user, the healing report
tests/*.py                     catalog, login, cart, healing
scripts/mcp_explore.py         drives the real MCP server over stdio
docs/mcp-session.md            what the server actually returned
```

Dependency direction: tests use fixtures, fixtures build pages, pages use `BasePage`, the
healing layer and `config`. No test reads `os.environ` or a raw selector.

## The self-healing layer, in detail

### The data

```python
@dataclass(frozen=True)
class Strategy:
    description: str                      # "id", "name", "modal label"
    locate: Callable[[Page], Locator]     # the Playwright locator for it

@dataclass
class SelfHealingLocator:
    name: str
    strategies: Sequence[Strategy]        # priority order
    timeout_ms: int = 10_000
```

`HealingEvent` has five fields: `locator`, `broken_strategy`, `used_strategy`,
`fallback_index` and `count`.

### The algorithm

`resolve(page)`:

1. Split the budget: `per_strategy = max(timeout_ms // len(strategies), 2000)`. Three
   strategies with a 10 second budget gives 3.3 seconds each, so a completely broken
   locator fails in 10 seconds rather than 30.
2. For each strategy, `locator.first.wait_for(state="visible", timeout=per_strategy)`.
   Playwright does the polling; this layer adds no timing logic of its own.
3. The first strategy that finds a visible element wins. If it was not the primary, record
   a healing event (or increment the existing one's count).
4. If none works, raise `LookupError` naming the locator and every strategy tried, in
   order.

### Why one event per locator, with a count

A page that fills a healed field and then reads it back resolves the locator twice. The
first version recorded two identical events, and the test that asserts "one locator
healed" failed. One event per locator, with a `count`, is the honest shape: resolving the
same healed locator five times is one problem to fix, not five. The count is also what a
"fail after N healings" policy would use later.

### Why the report is an object, not a global dict

`framework/healing.py` exposes a module-level `report = HealingReport()`. `conftest.py`
clears it in an `autouse=True` fixture before every test and prints the summary after.
That is the pytest equivalent of the TypeScript repo's auto fixture: a test that asserts
"nothing healed" cannot be fooled by the test that ran before it.

### The two directions of assertion

```python
# the healing test: it happened, and here is exactly how
assert report.is_healed("login.username")
assert event.broken_strategy.startswith("old id")
assert event.used_strategy == "id"
assert event.fallback_index == 1

# the clean test: it did not happen
assert report.events() == []
```

The second is what keeps the layer honest. Without it, self-healing becomes a way to
never notice that the application changed.

### How the healing test simulates a change

`after_front_end_change()` returns the standard locator set with one locator's primary
strategy replaced by `#user-name`, which is not in the page. The real strategies stay as
fallbacks. The test builds `HomePage(page, after_front_end_change())` and logs in
normally. Nothing is mocked: the primary selector genuinely is not there, so the healing
is real.

### What it costs

- **Time.** Every failed strategy burns its slice. A healed locator is slower than a
  correct one, which is another reason to fix it.
- **Silence, if you let it.** Every healing must be recorded and asserted somewhere.
- **Wrong-element risk.** A fallback that is a guess can heal onto the wrong element, and
  a test that passes against the wrong element is worse than one that fails. Every
  strategy here is an honest alternative description: an id, a name attribute, a label.

What I will not do: invent a strategy for a locator that has no honest alternative, let a
locator heal on every run without fixing it, or heal without a report.

## One test, end to end

`tests/test_healing.py::test_a_renamed_id_is_healed_and_recorded`:

1. pytest starts, and the `healing_report` autouse fixture clears the report.
2. The `home_page_after_front_end_change` fixture builds `HomePage(page,
   after_front_end_change())`, opens `config.base_url`, waits for the product grid and
   for jQuery to be ready.
3. The `user` fixture depends on `home_page`, so the site is already open; it creates a
   fresh account through the sign-up modal and asserts the dialog said "successful".
4. `login(username, password)` opens the login modal, then fills the username through the
   locator: strategy 1 (`#user-name`) waits 3.3s and finds nothing, strategy 2
   (`#loginusername`) wins and records the healing. Then the password and the submit.
5. The assertion checks the header says "Welcome <user>".
6. The test asserts the healing: one event, broken strategy starts with "old id", used
   strategy is "id", fallback index 1.
7. Teardown prints the healing summary; a failure would keep Playwright's trace and
   screenshot if those options were enabled.

## The CLI

```bash
pytest                        # everything
pytest -m cart                # one marker
pytest -k "healed"            # by name
pytest -n 4                   # four xdist workers
pytest --splits 3 --group 2   # one shard of three (pytest-split)
pytest --headed               # watch it
pytest --browser firefox
playwright codegen https://www.demoblaze.com
playwright show-trace <trace.zip>
```

`pytest.ini` sets `testpaths`, the default browser and the markers, so a bare `pytest`
does the right thing.

## The MCP server

`scripts/mcp_explore.py` starts `npx @playwright/mcp@0.0.87 --headless --isolated` with
`subprocess`, writes JSON-RPC lines to its stdin and reads its stdout:

1. `initialize`, then `notifications/initialized`
2. `tools/list` → 25 tools
3. `browser_navigate` to the store
4. `browser_snapshot` → the accessibility tree
5. `browser_click` on `.card-title a`
6. `browser_wait_for` (two seconds, because the navigation is asynchronous)
7. `browser_snapshot` → the product page, with `prod.html` and a price
8. `browser_take_screenshot`

Transcript in `docs/mcp-session.md`.

Where it helps: exploring an unfamiliar page, getting a verified locator without
guessing, watching the app while an agent drafts a test, one-off checks. Where the CLI
wins: running, filtering, parallelising, sharding, reporting, traces, and the exit code
CI gates on. Rule: explore with MCP, commit a spec.

## Parallel execution

- **Workers**: `pytest -n N` (pytest-xdist). Each worker is a process with its own
  browser; `-n auto` uses the CPU count.
- **Shards**: `pytest --splits 3 --group N` (pytest-split). CI runs three jobs, two
  workers each.

Measured here (1 vCPU):

| Run | Wall clock |
| --- | --- |
| `pytest` | 36s |
| `pytest -n 4` | 28s |
| shard 1/3 | 8s |
| shard 2/3 | 15s |
| shard 3/3 | 11s |

Workers help because these tests are slow (real sign-ups, AJAX grids, modals). Sharding
is the bigger lever: three machines finish in about 15 seconds.

## Python compared with TypeScript and JavaScript

What is the same in all three: Playwright's API, the config shape, the CLI concepts, the
MCP server, and the parallelism ideas (workers plus shards). The language changes the
guardrails and the idioms, not the model.

What is different here:

- **Test framework.** pytest, not a Playwright test runner. Fixtures replace `test.extend`
  and are more flexible (scope, autouse, dependencies between fixtures), but there is no
  built-in `expect` with retries. The equivalent is Playwright's own
  `expect(locator).to_have_text(...)`, imported from `playwright.sync_api`.
- **Parallelism is a plugin.** `pytest-xdist` for workers, `pytest-split` for shards, and
  both are flags rather than config keys.
- **Reporting.** pytest's own output and JUnit XML instead of the HTML report and the
  trace viewer UI, though Playwright's tracing is still available through pytest-playwright.
- **The healing layer is smaller.** Dataclasses and a module-level report do what a class
  hierarchy and a fixture do in TypeScript, with less code and no `this`.
- **Type safety is optional.** No compiler in the loop, so the equivalent guardrail is
  readable dataclasses and type hints, checked only if someone runs a type checker.

## Where to add things

### A new test

```python
import pytest
from framework.pages.home_page import HomePage

@pytest.mark.catalog
def test_something(home_page: HomePage) -> None:
    assert home_page.product_names()
```

Nothing to register: pytest finds `test_*.py`.

### A new page

1. `framework/pages/my_page.py`, a class extending `BasePage`, with its locators as
   `SelfHealingLocator`s built in `__init__` or in a locator-set function.
2. A fixture in `conftest.py`:

```python
@pytest.fixture
def my_page(page) -> MyPage:
    return MyPage(page).open()
```

3. Use it by name in a test.

### A new config value

One line in `framework/config.py`:

```python
retry_count: int = _int("RETRY_COUNT", 0)
```

Then `config.retry_count`. Nothing else reads `os.environ`.

### A new locator strategy

Another `Strategy(...)` in that locator's list. Order is priority, and every strategy
must be an honest way of describing the same control.
