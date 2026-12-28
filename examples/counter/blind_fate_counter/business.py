"""Pure counter logic. No dependency on a host, SDK or plugin system."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Added:
    amount: int
    total: int


def accepts(value: object) -> bool:
    return type(value) is int and 0 <= value < 2**128


def decode(content: bytes) -> int | None:
    """Return an unsigned decimal amount, or None if the bytes are invalid."""
    if len(content) > 39 or not content.isdigit():
        return None
    amount = int(content)
    return amount if accepts(amount) else None


def initial() -> int:
    return 0


def advance(state: int, value: int) -> int:
    return state + value
