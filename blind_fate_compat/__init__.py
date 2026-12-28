"""Assemble SDK v2 providers from importable, synchronous functions."""

import sys
from collections.abc import Callable
from dataclasses import dataclass
from inspect import isasyncgenfunction, iscoroutinefunction, isfunction, isgeneratorfunction, signature
from typing import Never

from blind_fate_sdk.v2 import Decoder, Frame, Observation, Reading, Ruleset, Update

__all__ = ("Adapter", "Reducer")


def _check_callback(name: str, fn: object, arity: int) -> None:
    """The bridge checks the rules class, but spawn must also resolve its fields."""
    if not isfunction(fn):
        raise TypeError(f"{name} must be a top-level function")
    if any(
        iscoroutinefunction(obj) or isgeneratorfunction(obj) or isasyncgenfunction(obj)
        for obj in (fn, type(fn).__call__)
    ):
        raise TypeError(f"{name} must be synchronous")
    try:
        args = (None,) * arity
        signature(fn).bind(*args)
        signature(fn, follow_wrapped=False).bind(*args)
    except (TypeError, ValueError) as exc:
        raise TypeError(f"{name} must accept {arity} positional arguments") from exc
    module = sys.modules.get(fn.__module__)
    if (
        module is None
        or fn.__module__ in ("__main__", "__mp_main__")
        or fn.__name__ != fn.__qualname__
        or fn is not vars(module).get(fn.__name__)
        or (isfunction(fn) and fn.__closure__ is not None)
    ):
        raise TypeError(f"{name} must be importable at module level")


@dataclass(frozen=True, kw_only=True)
class Adapter[S, V, E]:
    """Share one schema, revision and record set across two SDK factories."""

    schema: str
    revision: str
    decode: Callable[[Frame], Reading[V]]
    initial: Callable[[], S]
    advance: Callable[[S, Observation[V] | None, Observation[V]], Update[S, E]]
    records: tuple[type[object], ...] = ()

    def __post_init__(self) -> None:
        _check_callback("decode", self.decode, 1)
        _check_callback("initial", self.initial, 0)
        _check_callback("advance", self.advance, 3)

    def decoder(self) -> Decoder[V]:
        return Decoder(schema=self.schema, revision=self.revision, decode=self.decode, records=self.records)

    def ruleset(self) -> Ruleset[S, V, E]:
        return Ruleset(schema=self.schema, revision=self.revision, rules=self, records=self.records)


@dataclass(frozen=True, kw_only=True)
class Reducer[S, V]:
    """Apply a pure (state, action) -> state function as event-free SDK v2 rules."""

    initial: Callable[[], S]
    reducer: Callable[[S, V], S]

    def __post_init__(self) -> None:
        _check_callback("initial", self.initial, 0)
        _check_callback("reducer", self.reducer, 2)

    def advance(
        self, state: S, previous: Observation[V] | None, current: Observation[V]
    ) -> Update[S, Never]:
        return Update(self.reducer(state, current.value))
