"""Exercise the adapter with SDK v2 values, without the kernel or bridge."""

from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass, replace
from functools import wraps
from typing import Any, Never

import pytest
from blind_fate_sdk.v2 import (
    Decoder,
    Frame,
    Observation,
    Reading,
    RejectError,
    Rules,
    Ruleset,
    Source,
    Update,
)

from blind_fate_compat import Adapter, Reducer

SOURCE = Source("run", "scope", 0, "counter", "synthetic")


@dataclass(frozen=True, slots=True)
class Added:
    amount: int
    total: int


def decode(frame: Frame) -> Reading[int]:
    if frame.content == b"?":
        return Reading(None, ("missing",))
    if frame.content == b"bad":
        raise RejectError
    return Reading(int(frame.content), ("number",))


def initial() -> int:
    return 0


def advance(state: int, previous: Observation[int] | None, current: Observation[int]) -> Update[int, Added]:
    total = state + current.value
    notes = () if previous is None else ("consecutive",)
    return Update(total, (Added(current.value, total),), notes)


def adapter() -> Adapter[int, int, Added]:
    return Adapter[int, int, Added](
        schema="example.counter.v1",
        revision="v1",
        decode=decode,
        initial=initial,
        advance=advance,
        records=(Added,),
    )


def test_adapter_passes_sdk_functions_and_records_through() -> None:
    provider = adapter()
    decoder = provider.decoder()
    ruleset = provider.ruleset()
    assert type(decoder) is Decoder and decoder.decode is decode
    assert type(ruleset) is Ruleset
    assert decoder.schema == ruleset.schema == "example.counter.v1"
    assert decoder.revision == ruleset.revision == "v1"
    assert decoder.records == ruleset.records == (Added,)
    rules: Rules[int, int, Added] = ruleset.rules
    first = Observation(SOURCE, 1, 10, 3)
    second = Observation(SOURCE, 2, 11, 4)
    assert rules.initial() == 0
    assert rules.advance(0, None, first) == Update(3, (Added(3, 3),))
    assert rules.advance(3, first, second) == Update(7, (Added(4, 7),), ("consecutive",))


def test_sdk_readings_rejections_and_unexpected_faults() -> None:
    read = adapter().decoder().decode
    frame = Frame(SOURCE, 1, 10, b"3")
    assert read(frame) == Reading(3, ("number",))
    assert read(replace(frame, content=b"?")) == Reading(None, ("missing",))
    with pytest.raises(RejectError):
        read(replace(frame, content=b"bad"))
    with pytest.raises(ValueError) as fault:
        read(replace(frame, content=b"unexpected"))
    assert type(fault.value) is ValueError


class CallableDecoder:
    def __call__(self, frame: Frame) -> Reading[int]:
        return decode(frame)


class DecoderFactory:
    """A class with a compatible constructor is not an SDK callback function."""

    def __init__(self, frame: Frame) -> None:
        self.frame = frame


async def async_values() -> AsyncIterator[int]:
    yield 0


async def async_decode(frame: Frame) -> Reading[int]:
    return decode(frame)


def generate() -> Iterator[int]:
    yield 0


@pytest.mark.parametrize(
    ("field", "callback"),
    [
        ("decode", CallableDecoder()),
        ("decode", DecoderFactory),
        ("decode", lambda frame: decode(frame)),
        ("decode", async_decode),
        ("initial", generate),
        ("initial", async_values),
        ("initial", None),
        ("initial", lambda: 0),
        ("advance", lambda state, previous, current: advance(state, previous, current)),
    ],
)
def test_reject_unspawnable_or_asynchronous_callbacks(field: str, callback: Any) -> None:
    with pytest.raises(TypeError, match=field):
        replace(adapter(), **{field: callback})


def test_local_functions_cannot_cross_spawn() -> None:
    amount = 3

    def local_decode(frame: Frame) -> Reading[int]:
        return Reading(amount)

    with pytest.raises(TypeError, match="decode"):
        replace(adapter(), decode=local_decode)


def initial_with_default(start: int = 0) -> int:
    return start


def test_accept_optional_parameters_when_sdk_call_binds() -> None:
    rules = replace(adapter(), initial=initial_with_default).ruleset().rules
    assert rules.initial() == 0


def required_keyword(*, start: int) -> int:
    return start


@pytest.mark.parametrize(
    ("field", "callback", "arity"),
    [
        ("decode", initial, 1),
        ("initial", decode, 0),
        ("initial", required_keyword, 0),
        ("advance", decode, 3),
        ("advance", initial, 3),
    ],
)
def test_bind_sdk_positional_arguments(field: str, callback: Any, arity: int) -> None:
    with pytest.raises(TypeError, match=rf"{field}.*{arity}"):
        replace(adapter(), **{field: callback})


def append_digit(state: int, action: str) -> int:
    if action == "reject":
        raise RejectError("invalid_digit")
    return state * 10 + int(action)


def test_reducer_uses_only_state_and_current_value() -> None:
    rules: Rules[int, str, Never] = Reducer(initial=initial, reducer=append_digit)
    first = Observation(SOURCE, 1, 10, "3")
    second = Observation(SOURCE, 2, 20, "4")
    assert rules.initial() == 0
    assert rules.advance(0, None, first) == Update(3)
    assert rules.advance(3, first, second) == rules.advance(3, None, second) == Update(34)


def test_reducer_preserves_rejection_and_unexpected_faults() -> None:
    rules = Reducer(initial=initial, reducer=append_digit)
    with pytest.raises(RejectError, match="invalid_digit"):
        rules.advance(0, None, Observation(SOURCE, 1, 10, "reject"))
    with pytest.raises(ValueError) as fault:
        rules.advance(0, None, Observation(SOURCE, 1, 10, "broken"))
    assert type(fault.value) is ValueError


async def async_reducer(state: int, action: str) -> int:
    return append_digit(state, action)


def keyword_action(state: int, *, action: str) -> int:
    return append_digit(state, action)


def test_reducer_checks_outer_signature(monkeypatch: pytest.MonkeyPatch) -> None:
    @wraps(append_digit)
    def outer(state: int, *, action: str) -> int:
        raise AssertionError("assembly must not call the reducer")

    monkeypatch.setitem(globals(), "append_digit", outer)
    with pytest.raises(TypeError, match="reducer.*2 positional"):
        Reducer(initial=initial, reducer=append_digit)


def test_adapter_checks_outer_signature(monkeypatch: pytest.MonkeyPatch) -> None:
    @wraps(decode)
    def outer(*, frame: Frame) -> Reading[int]:
        raise AssertionError("assembly must not call the decoder")

    monkeypatch.setitem(globals(), "decode", outer)
    with pytest.raises(TypeError, match="decode.*1 positional"):
        adapter()


def test_reducer_still_checks_published_signature(monkeypatch: pytest.MonkeyPatch) -> None:
    @wraps(keyword_action)
    def outer(state: int, action: str) -> int:
        raise AssertionError("assembly must not call the reducer")

    monkeypatch.setitem(globals(), "keyword_action", outer)
    with pytest.raises(TypeError, match="reducer.*2 positional"):
        Reducer(initial=initial, reducer=outer)


def test_adapter_keeps_compatible_wrapper_without_calling_it(monkeypatch: pytest.MonkeyPatch) -> None:
    @wraps(decode)
    def outer(*args: Frame) -> Reading[int]:
        raise AssertionError("assembly must not call the decoder")

    monkeypatch.setitem(globals(), "decode", outer)
    assert adapter().decoder().decode is outer


@pytest.mark.parametrize(
    ("field", "callback", "reason"),
    [
        ("initial", required_keyword, "0 positional"),
        ("initial", generate, "synchronous"),
        ("initial", lambda: 0, "module level"),
        ("reducer", decode, "2 positional"),
        ("reducer", advance, "2 positional"),
        ("reducer", keyword_action, "2 positional"),
        ("reducer", async_reducer, "synchronous"),
        ("reducer", lambda state, action: state, "module level"),
    ],
)
def test_reducer_checks_both_callbacks(field: str, callback: Any, reason: str) -> None:
    rules = Reducer(initial=initial, reducer=append_digit)
    with pytest.raises(TypeError, match=rf"{field}.*{reason}"):
        replace(rules, **{field: callback})


def test_reducer_rejects_closures() -> None:
    base = 10

    def local(state: int, action: str) -> int:
        return state * base + int(action)

    with pytest.raises(TypeError, match="reducer.*module level"):
        Reducer(initial=initial, reducer=local)
