# Contributing to FundIQ

Thanks for helping researchers find funding. Great first contributions: **new source connectors**, catalog corrections, matching improvements with tests, docs.

## Setup
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q && ruff check .
fundiq serve
```

## Ground rules
1. **License.** By submitting a contribution you agree to [LICENSE §7](./LICENSE). Don't add code you can't license that way.
2. **No AI cloning.** Don't paste this repo's source into an AI system to produce reimplementations or competing works (LICENSE §5). Using an assistant with training-retention off to help with your own patch is fine.
3. **Catalog entries** must link the *official* page and state only stable facts — no amounts or dates that change each cycle. Keep `verify` on.
4. **Connectors** return `Opportunity` objects, respect the source's terms and rate limits, and never hard-code keys (use `store.get_api_key("NAME")`).
5. **Tests** for matching or API behavior; mock all network calls.
6. **Privacy.** No telemetry, no hidden network calls, no personal data in fixtures.
7. **Brand.** The assistant is **Thoth**. Don't introduce other QAI Lab product names or branding.

## Pull requests
Small and focused. Describe the *why*; fill in the template. CI runs `ruff` and `pytest` on Python 3.10 and 3.12.

## Conduct
Be kind and constructive; see [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md).
