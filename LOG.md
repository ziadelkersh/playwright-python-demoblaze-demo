# Build log

Dated record of the choices and the failures while building this project.

Environment: Python 3.10, Playwright 1.56 (Chromium 141), pytest 8.3,
pytest-playwright 0.7, pytest-xdist 3.6, pytest-split 0.10, Ubuntu 22.04,
**1 vCPU, 1 GB RAM**. Site: https://www.demoblaze.com.

## 2026-12-15

### Choosing the demo site

Needed a public app different from TodoMVC (JavaScript repo), the Selenium web form
(TypeScript repo), Sauce Demo and the-internet. Demoblaze is a public demo store with a
real flow: sign up, log in, product pages, categories, cart and an order form. It is a
shop, but a different one from Sauce Demo: it creates real accounts, uses Bootstrap
modals and native `alert()` dialogs, and serves its data over AJAX, which is exactly the
kind of app where waits and locators get interesting.

### Four failures, and what each one taught

**1. Every test errored on the first run: browser not installed.**
`playwright install chromium` for the Python package is separate from the Node one, and
the first run happened before it finished. Fixed by installing it and pinning the
version in `requirements.txt`.

**2. `#signUpModal` never became visible.**

The sign-up click did nothing. Two causes, found in order:

- The `user` fixture was using a fresh `page` that had never navigated anywhere, so the
  click landed on `about:blank`. Fixed by making the fixture depend on `home_page`, which
  opens the site first.
- Even with the page loaded, waiting for `#signUpModal` timed out. The Bootstrap modal
  container is not the element that becomes visible; the inputs inside it are. Waiting
  for `#sign-username` instead works. Same for the login modal.

**3. The Laptops filter assertion failed intermittently.**
The category click starts an AJAX request and replaces the product grid when it returns.
A fixed 1.2 second wait was sometimes enough and sometimes not. Fixed by waiting for a
known laptop (`MacBook air`) to appear, which is the real condition.

**4. A click landed before the app was ready.**
Demoblaze binds its modals with jQuery through inline `onclick` attributes. If a test
clicks before jQuery is loaded, the click is silently lost. `HomePage.wait_until_loaded`
now waits for the product cards *and* for `window.jQuery` to be a function. That is a
readiness condition, not a sleep.

### The healing layer

Same design as the TypeScript repo, written the way Python does it: a frozen `Strategy`
dataclass holding a description and a `locate` callable, a `HealingEvent` dataclass, a
`HealingReport` class with `reset/events/is_healed/summary`, and a `SelfHealingLocator`
dataclass with `resolve(page)` and `with_broken_primary(strategy)`.

Two Python-specific decisions:

- **The report is a module-level object, not a global dict.** `framework/healing.py`
  exposes `report`, and `conftest.py` clears it in an autouse fixture before every test.
  That is the idiomatic pytest equivalent of the TypeScript auto fixture.
- **One event per locator, with a count.** Same reasoning as the TypeScript repo: a page
  that fills a healed field and then reads it back heals twice, and that is one problem,
  not two.

The healing test builds the page with `after_front_end_change()`, where the username
locator's primary strategy points at `#user-name`, an id that is not in the page. It
asserts the login still works, that the locator is reported as healed, the broken
strategy, the used strategy, the fallback index, and that exactly one locator healed.

### MCP session

The MCP server is a Node package, so the Python repo drives it with `subprocess` and
JSON-RPC on stdin/stdout: `npx @playwright/mcp@0.0.87 --headless --isolated`. Steps:
initialize, tools/list (25 tools), navigate, snapshot, click the first product, snapshot
again, screenshot.

First attempt reported "product page on screen: False" because the snapshot was taken
before the navigation finished. Added a `browser_wait_for` step after the click; the
second snapshot then shows `prod.html` and a price. Recorded in `docs/mcp-session.md`.

### Parallel measurements

| Run | Wall clock |
| --- | --- |
| `pytest` (sequential) | 36s |
| `pytest -n 4` (xdist) | 28s |
| shard 1/3 (`-n 2 --splits 3 --group 1`) | 8s |
| shard 2/3 | 15s |
| shard 3/3 | 11s |

Workers helped here (36s to 28s) because these tests are slower: real sign-ups, AJAX
grids and modal flows. Sharding is still the bigger lever: the three shards finish in
about 15s wall clock across three machines.

### CI runs

| Run | Commit | Result | Notes |
| --- | --- | --- | --- |
| #1 | 1253be2 | red | `playwright install` failed: the runner is ubuntu-26.04, which Playwright 1.56 does not support |
| #2 | a668fd6 | green | `runs-on: ubuntu-24.04`, 3 shards x 2 xdist workers, all jobs passed |

**Run #1 failure.** All three jobs failed at "Install Chromium":

```
BEWARE: your OS is not officially supported by Playwright; installing dependencies for ubuntu26.04-x64 as a fallback.
Cannot install dependencies for ubuntu26.04-x64 with Playwright 1.56.1!
Error: ERROR: Playwright does not support chromium on ubuntu26.04-x64
```

`ubuntu-latest` had moved to 26.04, which this Playwright release does not support. Pinned
the workflow to `ubuntu-24.04`, which it does. Worth remembering: `ubuntu-latest` is a
moving target, and a test suite can break because the runner changed, not the code.

### Things I would do differently

- Install the browser in the same step as the package, and check it before writing tests.
- Prefer waiting for a concrete element over waiting for a modal container: Bootstrap's
  modal markup makes "visible" mean something different from what it looks like.
- Measure before claiming a parallelism win. The first attempt at measuring printed dots
  instead of timings because `-q` hides the summary line; timing the process is the
  honest way.
