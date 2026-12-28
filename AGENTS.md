# Repository development contract

- Read `README.md` and the affected tests before changing behavior.
- Keep this package dependent on the Blind Fate SDK contract only. Do not import Blind Fate runtime, bridge, hooks, plugin discovery, or private modules here.
- Preserve the public names `Adapter` and `Reducer`, signatures, deterministic callback rules, and SDK v2 return values. Contract changes need compatibility tests and documentation.
- Callbacks passed to the adapter must stay top-level, synchronous, and deterministic. Do not perform I/O or external effects in rules.
- Run `pytest -q tests`, Ruff check/format, and strict mypy before merging.
- Report changed files, checks, and unverified behavior. Do not claim perfection.
