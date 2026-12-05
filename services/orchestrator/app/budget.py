from __future__ import annotations

from .models import BudgetConfig, BudgetUsage


class BudgetExceeded(RuntimeError):
    def __init__(self, reason: str, additional_cost: float = 0) -> None:
        super().__init__(reason)
        self.reason = reason
        self.additional_cost = additional_cost


class BudgetTracker:
    def __init__(self, config: BudgetConfig) -> None:
        self.config = config
        self.usage = BudgetUsage()

    def charge(self, *, cost: float = 0, retrieved_items: int = 0) -> None:
        if self.usage.steps + 1 > self.config.max_steps:
            raise BudgetExceeded("Step budget would be exceeded")
        if self.usage.cost_usd + cost > self.config.max_cost_usd:
            raise BudgetExceeded(
                "Cost budget would be exceeded",
                round(self.usage.cost_usd + cost - self.config.max_cost_usd, 4),
            )
        if (
            self.usage.retrieved_items + retrieved_items
            > self.config.max_retrieved_items
        ):
            raise BudgetExceeded("Retrieval item budget would be exceeded")
        self.usage.steps += 1
        self.usage.cost_usd = round(self.usage.cost_usd + cost, 6)
        self.usage.retrieved_items += retrieved_items
