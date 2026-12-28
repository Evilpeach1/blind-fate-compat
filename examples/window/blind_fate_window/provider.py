"""SDK v2 provider for a three-sample latency window."""

from typing import Never

from blind_fate_compat import Adapter, Reducer
from blind_fate_hooks.v1 import Contract, hookimpl
from blind_fate_sdk.v2 import Decoder, Frame, Observation, Reading, RejectError, Ruleset, Update

from .business import State, accepts, initial, push

SCHEMA = "latency.ms.v1"


def decode(frame: Frame) -> Reading[int]:
    if frame.content == b"?":
        return Reading(None, ("missing",))
    if len(frame.content) > 6 or not frame.content.isdigit():
        raise RejectError
    return Reading(int(frame.content))


def advance(
    state: State, previous: Observation[int] | None, current: Observation[int]
) -> Update[State, int]:
    before = initial() if previous is None else state
    after = push(before, current.value)
    median = after[1]
    if median is not None and median > 100 and (before[1] is None or before[1] <= 100):
        return Update(after, (median,))
    return Update(after)


_ADAPTER = Adapter(
    schema=SCHEMA,
    revision="v1",
    decode=decode,
    initial=initial,
    advance=advance,
)


def decoder() -> Decoder[int]:
    return _ADAPTER.decoder()


def ruleset() -> Ruleset[State, int, int]:
    return _ADAPTER.ruleset()


def plain_ruleset() -> Ruleset[State, int, Never]:
    """Intentionally show why a state-only reducer can cross interruption boundaries."""
    return Ruleset(schema=SCHEMA, revision="plain.v1", rules=Reducer(initial=initial, reducer=push))


@hookimpl
def get_contract(schema: str) -> Contract:
    return Contract(schema=SCHEMA, accepts=accepts)
