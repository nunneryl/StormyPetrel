"""Write the web research's break types and bottoms into the roster, each with its page and quote.

Reads pipeline/data/spot_facts_web_research.json (committed: every value is on its cited page word
for word, from a surf site, about the spot, within 5 km, naming no other state; reviewed by Lukas
before import) and writes each value into pipeline/spots_enriched.json as source 'researched',
with the page as its source URL and the sentence as its evidence, through config.break_type_fields
and config.bottom_fields: value, source, confidence and citation in one statement.

A value is written only where the ladder allows it (config.break_type_may_overwrite): over
model_recall, unattributed or nothing, and over an earlier 'researched' value; never over a
'reviewed' one. A spot the record names that is not exactly one roster spot stops the import
before anything is written.

Running it again writes nothing new: the roster already holds every value. After it, the
descriptions of the spots it changed are stale (tests/test_descriptions_current.py) until

    python -m pipeline.generate_descriptions

rewrites them.

    python -m pipeline.import_web_research --dry-run    # what would change
    python -m pipeline.import_web_research              # write the roster
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import (DEFAULT_ENRICHED_OUTPUT, bottom_fields, bottom_may_overwrite,
                     break_type_fields, break_type_may_overwrite, break_type_quote)
from .db_import import _slugify

RECORD = Path(__file__).resolve().parent / "data" / "spot_facts_web_research.json"
SOURCE = "researched"
WRITERS = {"break_type": (break_type_fields, break_type_may_overwrite),
           "bottom": (bottom_fields, bottom_may_overwrite)}


def plan(roster, record):
    """[(slug, field, old (value, source), new value, written?)] for every value the record holds."""
    by_slug = {}
    for s in roster:
        if s.get("name") and s.get("is_valid_surf_spot") is not False:
            by_slug.setdefault(_slugify(s["name"]), []).append(s)
    out = []
    for slug, entry in record["spots"].items():
        found = by_slug.get(slug, [])
        if len(found) != 1:
            raise SystemExit(f"{slug}: {len(found)} roster spots, not 1; nothing written")
        spot = found[0]
        for field, (_fields, may) in WRITERS.items():
            fact = entry.get(field)
            if not fact:
                continue
            old = (spot.get(field), spot.get(f"{field}_source"))
            same = (old == (fact["value"], SOURCE) and spot.get(f"{field}_source_url") == fact["url"])
            out.append((slug, field, old, fact["value"], may(old[1], SOURCE) and not same))
    return out


def apply(roster, record):
    """Write the record into *roster* (in place). The number of values written."""
    by_slug = {_slugify(s["name"]): s for s in roster
               if s.get("name") and s.get("is_valid_surf_spot") is not False}
    n = 0
    for slug, field, _old, value, write in plan(roster, record):
        if not write:
            continue
        fact = record["spots"][slug][field]
        by_slug[slug].update(WRITERS[field][0](value, SOURCE, fact["url"], break_type_quote(fact["quote"])))
        n += 1
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--roster", type=Path, default=DEFAULT_ENRICHED_OUTPUT)
    a = ap.parse_args(argv)
    record = json.loads(RECORD.read_text(encoding="utf-8"))
    text = Path(a.roster).read_text(encoding="utf-8")
    roster = json.loads(text)
    for slug, field, old, value, write in plan(roster, record):
        if write:
            print(f"{slug} {field}: {old[0]} ({old[1]}) -> {value} (researched)")
    if a.dry_run:
        return 0
    n = apply(roster, record)
    from .import_break_type_research import roster_text      # the roster's one format
    Path(a.roster).write_text(roster_text(roster), encoding="utf-8")
    print(f"{n} value(s) written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
