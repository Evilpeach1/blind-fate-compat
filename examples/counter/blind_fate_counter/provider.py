"""Expose the counter through SDK v2 factories and a hooks v1 contract."""

from typing import Never

from blind_fate_compat import Adapter, Reducer
from blind_fate_hooks.v1 import Contract, hookimpl
from blind_fate_sdk.v2 import Decoder, Frame, Observation, Reading, RejectError, Ruleset, Update

from . import business
from .business import Added, accepts

SCHEMA = "counter.v1"


def decode(frame: Frame) -> Reading[int]:
    if frame.content == b"?":
        return Reading(None, ("missing",))
    amount = business.decode(frame.content)
    if amount is None:
        raise RejectError
    return Reading(amount)


def advance(state: int, previous: Observation[int] | None, current: Observation[int]) -> Update[int, Added]:
    total = business.advance(state, current.value)
    if not accepts(total):
        raise RejectError
    notes = () if previous is None else ("consecutive",)
    return Update(total, (Added(current.value, total),), notes)


_ADAPTER = Adapter(
    schema=SCHEMA, revision="v1", decode=decode, initial=business.initial, advance=advance, records=(Added,)
)


def decoder() -> Decoder[int]:
    return _ADAPTER.decoder()


def ruleset() -> Ruleset[int, int, Added]:
    return _ADAPTER.ruleset()


def plain_ruleset() -> Ruleset[int, int, Never]:
    return Ruleset(
        schema=SCHEMA,
        revision="plain.v1",
        rules=Reducer(initial=business.initial, reducer=business.advance),
    )


@hookimpl
def get_contract(schema: str) -> Contract:
    return Contract(schema=SCHEMA, accepts=accepts)
