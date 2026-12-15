"""Self-healing locators.

A locator is a named, ordered list of strategies. Each strategy is a different,
honest way of describing the same control (its id, its name attribute, its label).
Resolution tries them in order, gives each one a slice of the total wait, and records
an event when a fallback was the one that worked.

The rule this layer exists to keep: healing is never silent. A test that expects a
healing asserts on it; a test that does not asserts the report is empty.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, List, Sequence

from playwright.sync_api import Locator, Page


@dataclass(frozen=True)
class Strategy:
    """One way of finding a control, with a description for the report."""

    description: str
    locate: Callable[[Page], Locator]


@dataclass
class HealingEvent:
    locator: str
    broken_strategy: str
    used_strategy: str
    fallback_index: int
    count: int = 1

    def __str__(self) -> str:  # pragma: no cover - used in the console summary
        return (
            f"{self.locator}: primary '{self.broken_strategy}' failed, "
            f"healed with '{self.used_strategy}' (fallback {self.fallback_index}, {self.count}x)"
        )


class HealingReport:
    """Every healing in the current test. Reset by an autouse fixture in conftest.py."""

    def __init__(self) -> None:
        self._events: List[HealingEvent] = []

    def reset(self) -> None:
        self._events.clear()

    def events(self) -> List[HealingEvent]:
        return list(self._events)

    def is_healed(self, locator_name: str) -> bool:
        return any(event.locator == locator_name for event in self._events)

    def record(self, event: HealingEvent) -> None:
        # One event per locator per test, with a count: resolving the same healed
        # locator five times is one problem to fix, not five.
        for existing in self._events:
            if existing.locator == event.locator:
                existing.count += 1
                return
        self._events.append(event)

    def summary(self) -> str:
        if not self._events:
            return "Self-healing report: every locator resolved on its primary strategy."
        lines = [f"Self-healing report: {len(self._events)} locator(s) needed a fallback"]
        lines.extend(f"  - {event}" for event in self._events)
        return "\n".join(lines)


# One report per process; the autouse fixture clears it between tests.
report = HealingReport()


@dataclass
class SelfHealingLocator:
    """A named locator with ordered strategies."""

    name: str
    strategies: Sequence[Strategy]
    timeout_ms: int = 10_000
    _broken_primary: Strategy | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if not self.strategies:
            raise ValueError(f"A locator needs at least one strategy: {self.name}")

    def with_broken_primary(self, broken: Strategy) -> "SelfHealingLocator":
        """A copy whose primary strategy is broken on purpose, keeping the real ones
        as fallbacks. Used by the healing test to simulate a front-end change."""
        return SelfHealingLocator(
            name=self.name,
            strategies=[broken, *self.strategies],
            timeout_ms=self.timeout_ms,
        )

    def resolve(self, page: Page) -> Locator:
        per_strategy = max(self.timeout_ms // len(self.strategies), 2_000)

        for index, strategy in enumerate(self.strategies):
            locator = strategy.locate(page)
            try:
                locator.first.wait_for(state="visible", timeout=per_strategy)
            except Exception:
                continue

            if index > 0:
                report.record(
                    HealingEvent(
                        locator=self.name,
                        broken_strategy=self.strategies[0].description,
                        used_strategy=strategy.description,
                        fallback_index=index,
                    )
                )
            return locator

        tried = " -> ".join(strategy.description for strategy in self.strategies)
        raise LookupError(f"Locator '{self.name}' did not resolve. Strategies tried, in order: {tried}")
