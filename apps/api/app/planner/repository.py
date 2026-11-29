"""In-memory repository and models for daily plans and action completion statuses."""

from dataclasses import dataclass, field
from datetime import date
from typing import Literal, Protocol
from uuid import uuid4

ActionStatus = Literal["pending", "done", "skipped"]


@dataclass
class StoredPlanAction:
    """Persisted daily plan action with status and calculator reference."""

    id: str
    rule_id: str
    time_slot: str
    title: str
    category: str
    why_calc_id: str | None
    status: ActionStatus = "pending"


@dataclass
class StoredPlan:
    """Persisted daily plan for a user, date, and city."""

    plan_id: str
    user_key: str
    plan_date: date
    city: str
    rules_version: str
    actions: list[StoredPlanAction] = field(default_factory=list)


class PlanRepository(Protocol):
    """Persistence interface for daily plans and action statuses."""

    def get_plan(self, user_key: str, plan_date: date, city: str) -> StoredPlan | None:
        """Look up a stored daily plan for (user_key, plan_date, city)."""
        ...

    def save_plan(self, plan: StoredPlan) -> StoredPlan:
        """Persist a daily plan and index its actions by id."""
        ...

    def update_action_status(self, action_id: str, status: ActionStatus) -> StoredPlanAction | None:
        """Update the completion status of an action by id."""
        ...

    def get_action_owner(self, action_id: str) -> str | None:
        """Return the user_key that owns action_id, if found."""
        ...


class InMemoryPlanRepository:
    """In-memory implementation of PlanRepository (SQL comes after Postgres)."""

    def __init__(self) -> None:
        """Initialize empty plan and action dictionaries."""
        self._plans: dict[tuple[str, date, str], StoredPlan] = {}
        self._actions_by_id: dict[str, StoredPlanAction] = {}
        self._action_owner: dict[str, str] = {}

    def get_plan(self, user_key: str, plan_date: date, city: str) -> StoredPlan | None:
        """Return stored plan for (user_key, plan_date, city) if present."""
        return self._plans.get((user_key, plan_date, city.lower()))

    def save_plan(self, plan: StoredPlan) -> StoredPlan:
        """Store plan and register each action's owner."""
        self._plans[(plan.user_key, plan.plan_date, plan.city.lower())] = plan
        for a in plan.actions:
            self._actions_by_id[a.id] = a
            self._action_owner[a.id] = plan.user_key
        return plan

    def get_action_owner(self, action_id: str) -> str | None:
        """Return owner user_key for action_id."""
        return self._action_owner.get(action_id)

    def update_action_status(self, action_id: str, status: ActionStatus) -> StoredPlanAction | None:
        """Set action status to 'pending', 'done', or 'skipped'."""
        action = self._actions_by_id.get(action_id)
        if action is None:
            return None
        action.status = status
        return action


def new_plan_id() -> str:
    """Generate a unique plan identifier."""
    return f"plan_{uuid4().hex[:10]}"


def new_action_id() -> str:
    """Generate a unique plan action identifier."""
    return f"act_{uuid4().hex[:10]}"
