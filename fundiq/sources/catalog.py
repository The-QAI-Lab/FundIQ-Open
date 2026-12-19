"""Curated catalog of long-running fellowships, scholarships and grant programs shipped with FundIQ.

Entries deliberately omit deadlines and award sizes (they change every cycle): each links to the official
site, and every entry is flagged `verify` so the UI reminds you to confirm details at the source.
"""
from __future__ import annotations

import json
from importlib import resources

from ..schemas import Opportunity


def load() -> list[Opportunity]:
    raw = json.loads(resources.files("fundiq.data").joinpath("catalog.json").read_text(encoding="utf-8"))
    return [Opportunity(source="catalog", verify=True, **item) for item in raw]
