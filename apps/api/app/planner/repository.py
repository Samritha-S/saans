from dataclasses import dataclass, field
from datetime import date
from typing import Literal, Protocol
from uuid import uuid4

ActionStatus = Literal["pending", "done", "skipped"]


@dataclass
class StoredPlanAction:
    id: str
    rule_id: str
    time_slot: str
    title: str
    category: str
    why_calc_id: str | None
    status: ActionStatus = "pending"


@dataclass
class StoredPlan:
    plan_id: str
    user_key: str
    plan_date: date
    city: str
    rules_version: str
    actions: list[StoredPlanAction] = field(default_factory=list)


class PlanRepository(Protocol):
    """Persistence interface for daily plans and action statuses."""

    def get_plan(
        self, user_key: str, plan_date: date, city: str
    ) -> StoredPlan | None: ...
    def save_plan(self, plan: StoredPlan) -> StoredPlan: ...
    def update_action_status(
        self, action_id: str, status: ActionStatus
    ) -> StoredPlanAction | None: ...
    def get_action_owner(self, action_id: str) -> str | None: ...


class InMemoryPlanRepository:
    """In-memory implementation of PlanRepository (SQL comes after Postgres)."""

    def __init__(self) -> None:
        self._plans: dict[tuple[str, date, str], StoredPlan] = {}
        self._actions_by_id: dict[str, StoredPlanAction] = {}
        self._action_owner: dict[str, str] = {}

    def get_plan(self, user_key: str, plan_date: date, city: str) -> StoredPlan | None:
        return self._plans.get((user_key, plan_date, city.lower()))

    def save_plan(self, plan: StoredPlan) -> StoredPlan:
        self._plans[(plan.user_key, plan.plan_date, plan.city.lower())] = plan
        for a in plan.actions:
            self._actions_by_id[a.id] = a
            self._action_owner[a.id] = plan.user_key
        return plan

    def get_action_owner(self, action_id: str) -> str | None:
        return self._action_owner.get(action_id)

    def update_action_status(
        self, action_id: str, status: ActionStatus
    ) -> StoredPlanAction | None:
        action = self._actions_by_id.get(action_id)
        if action is None:
            return None
        action.status = status
        return action


def new_plan_id() -> str:
    return f"plan_{uuid4().hex[:10]}"


def new_action_id() -> str:
    return f"act_{uuid4().hex[:10]}"
