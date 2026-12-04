"""Тапсырыс мәртебелерінің өтуі (state machine).

created -> assigned -> picked_up -> in_transit -> delivered
created/assigned -> cancelled
in_transit -> failed -> assigned (қайта жеткізу)
"""

STATUSES = (
    "created",
    "assigned",
    "picked_up",
    "in_transit",
    "delivered",
    "failed",
    "cancelled",
)

TRANSITIONS = {
    "created": {"assigned", "cancelled"},
    "assigned": {"picked_up", "cancelled"},
    "picked_up": {"in_transit"},
    "in_transit": {"delivered", "failed"},
    "failed": {"assigned", "cancelled"},
    "delivered": set(),
    "cancelled": set(),
}

FINAL_STATUSES = {"delivered", "cancelled"}


class InvalidTransition(ValueError):
    """Рұқсат етілмеген мәртебе өтуі."""


def can_transition(current: str, new: str) -> bool:
    if current not in TRANSITIONS or new not in STATUSES:
        return False
    return new in TRANSITIONS[current]


def validate_transition(current: str, new: str) -> None:
    if new not in STATUSES:
        raise InvalidTransition(f"Белгісіз мәртебе: {new}")
    if not can_transition(current, new):
        raise InvalidTransition(f"'{current}' -> '{new}' өтуіне рұқсат жоқ")
