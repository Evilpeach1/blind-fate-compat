"""Legacy business logic: a rolling median of three consecutive readings."""

from statistics import median_low

type State = tuple[tuple[int, ...], int | None]


def initial() -> State:
    return (), None


def push(state: State, latency_ms: int) -> State:
    window = (*state[0][-2:], latency_ms)
    return window, median_low(window) if len(window) == 3 else None


def accepts(value: object) -> bool:
    return type(value) is int and 0 <= value <= 999_999
