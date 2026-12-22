"""Booking state machine and cancellation rules (pure).

  pending --confirm--> confirmed --complete--> completed
     |  \\                  |
     |   reject            |
     v      v              v
  cancelled rejected    cancelled          (pending requests that nobody answers before the start time become expired)
"""
from __future__ import annotations

from datetime import date

from ..errors import AppError, bad_request, conflict, forbidden
from .clock import Now

LIVE = ("pending", "confirmed", "completed")  # statuses that hold the provider's hours
ACTIONS = {
    "confirm": {"role": "provider", "from": ("pending",), "to": "confirmed"},
    "reject": {"role": "provider", "from": ("pending",), "to": "rejected"},
    "complete": {"role": "provider", "from": ("confirmed",), "to": "completed"},
    "cancel": {"role": "any", "from": ("pending", "confirmed"), "to": "cancelled"},
}
ACTION_NAMES = tuple(ACTIONS)


def next_status(current: str, action: str, role: str) -> str:
    rule = ACTIONS.get(action)
    if rule is None:
        raise bad_request(f'Unknown action "{action}"')
    if rule["role"] not in ("any", role):
        raise forbidden(f"Only a {rule['role']} can {action} a booking")
    if current not in rule["from"]:
        raise conflict(f"Cannot {action} a booking that is {current}")
    return rule["to"]


def check_timing(action: str, role: str, status: str, day: date, hour: int, now: Now, cutoff_hours: int) -> None:
    """Time-based rules on top of the state machine. Raises 409 with a message people can act on."""
    until = now.hours_until(day, hour)
    if action in ("confirm", "reject") and until <= 0:
        raise conflict("This request has expired because its start time has passed")
    if action == "complete" and until > 0:
        raise conflict("A job can be marked completed only after its start time")
    if action == "cancel":
        if until <= 0:
            raise conflict("This job has already started. The provider can mark it completed instead")
        if role == "customer" and status == "confirmed" and until < cutoff_hours:
            raise conflict(f"A confirmed booking can be cancelled up to {cutoff_hours} hours before it starts. Please call the provider")


def can_cancel(role: str, status: str, day: date, hour: int, now: Now, cutoff_hours: int) -> bool:
    try:
        next_status(status, "cancel", role)
        check_timing("cancel", role, status, day, hour, now, cutoff_hours)
        return True
    except AppError:
        return False
