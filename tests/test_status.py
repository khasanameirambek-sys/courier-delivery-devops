import pytest

from app.status import InvalidTransition, can_transition, validate_transition


@pytest.mark.parametrize("cur,new", [
    ("created", "assigned"),
    ("assigned", "picked_up"),
    ("picked_up", "in_transit"),
    ("in_transit", "delivered"),
    ("in_transit", "failed"),
    ("failed", "assigned"),
    ("created", "cancelled"),
])
def test_allowed_transitions(cur, new):
    assert can_transition(cur, new)


@pytest.mark.parametrize("cur,new", [
    ("created", "delivered"),
    ("assigned", "in_transit"),
    ("delivered", "cancelled"),
    ("cancelled", "assigned"),
    ("picked_up", "cancelled"),
])
def test_forbidden_transitions(cur, new):
    assert not can_transition(cur, new)


def test_unknown_status_raises():
    with pytest.raises(InvalidTransition):
        validate_transition("created", "lost")
