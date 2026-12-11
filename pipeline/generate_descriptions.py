"""Write, store and check the spot descriptions (descriptions v3: written once from facts, stored).

Each roster spot's description is written once from its facts (pipeline/descriptions.py
description_payload) by pipeline/description_writer.py, checked against those facts
(descriptions.check_text), and stored in pipeline/data/spot_descriptions.json with the facts it was
written from and their signature:

    {"<slug>": {"description": "...", "facts": {...}, "signature": "v3:...", "written": "2026-12-10"}}

A stored text is kept for as long as its facts are unchanged and rewritten only when one changes (a
researched break type, a moved buoy, a new cam, a new neighbour). db_import writes the stored text
to spots.description on every pipeline run (db_import.description_columns); nothing here touches the
database. tests/test_descriptions_current.py fails while any spot's stored text is stale, so a PR that
changes a fact must rewrite the affected texts in the same PR:

    python -m pipeline.generate_descriptions            # write the missing and stale ones
    python -m pipeline.generate_descriptions --check    # list them, write nothing (exit 1 if any)
    python -m pipeline.generate_descriptions --sample 20 [--seed N]   # print a random 20

A text the writer produces that fails the check is never stored: the run lists it and exits 1, and the
spot keeps its previous entry until the writer is fixed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import sys
from pathlib import Path

from .config import DEFAULT_ENRICHED_OUTPUT
from .db_import import _excluded_slugs, _slugify
from . import descriptions as Dn
from .description_writer import write

OUTPUT_FILE = Dn.STORED

WRITE, KEEP = "write", "keep"


def roster_spots(spots):
    """{slug: spot} for the spots db_import would upsert: named, with coordinates, not marked invalid,
    not excluded, first occurrence of each slug."""
    excluded = _excluded_slugs()
    out = {}
    for s in spots:
        if not s.get("name") or s.get("lat") is None or s.get("lng") is None:
            continue
        if s.get("is_valid_surf_spot") is False:
            continue
        slug = _slugify(s["name"])
        if slug and slug not in out and slug not in excluded:
            out[slug] = s
    return out


def plan(spots, store):
    """[(slug, payload, signature, action, reason)] in roster order. The context (neighbours, cams,
    towns) is this roster's, so a spot moved or added changes its neighbours' facts too."""
    roster = roster_spots(spots)
    ctx = Dn.context_for(roster.values())
    items = []
    for slug, spot in roster.items():
        payload = Dn.description_payload(Dn.spot_fields(spot), ctx)
        sig = Dn.description_signature(payload)
        entry = store.get(slug) if isinstance(store.get(slug), dict) else None
        if entry is None or not entry.get("description"):
            action, reason = WRITE, "no description yet"
        elif entry.get("signature") == sig:
            action, reason = KEEP, "current"
        elif not Dn.is_current(entry.get("signature")):
            action, reason = WRITE, "written before v3"
        else:
            action, reason = WRITE, "a fact it was written from has changed"
        items.append((slug, payload, sig, action, reason))
    return items


def stale(spots, store):
    """THE CI CHECK (tests/test_descriptions_current.py): [(slug, reason)] for every roster spot
    whose stored description is missing or was written from facts that have since changed."""
    return [(slug, reason) for slug, _p, _sig, action, reason in plan(spots, store) if action == WRITE]


def failing(spots, store):
    """[(slug, problems)] for every current stored text that fails the check against its facts."""
    out = []
    for slug, payload, _sig, action, _r in plan(spots, store):
        if action == KEEP:
            problems = Dn.check_text(store[slug]["description"], payload)
            if problems:
                out.append((slug, problems))
    return out


def orphans(spots, store):
    """Stored entries whose spot is no longer in the roster file at all. A spot still listed but
    skipped (marked invalid, or excluded) keeps its entry."""
    named = {_slugify(s["name"]) for s in spots if s.get("name")}
    return sorted(k for k in store if k not in named)


def entry_for(slug, payload, sig, today):
    """(entry, problems): the stored entry the writer gives for these facts, and its check."""
    text = write(payload, slug)
    return ({"description": text, "facts": payload, "signature": sig, "written": today},
            Dn.check_text(text, payload))


def load(path: Path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save(path: Path, store: dict) -> None:
    ordered = {k: store[k] for k in sorted(store)}
    Path(path).write_text(json.dumps(ordered, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run_write(spots, path: Path, today: str) -> int:
    store = load(path)
    written, rejected = 0, []
    for slug, payload, sig, action, reason in plan(spots, store):
        if action != WRITE:
            continue
        entry, problems = entry_for(slug, payload, sig, today)
        if problems:
            rejected.append((slug, problems))
            continue
        store[slug] = entry
        written += 1
        print(f"wrote {slug} ({reason})")
    gone = orphans(spots, store)
    for slug in gone:
        del store[slug]
    save(path, store)
    print(f"{written} written, {len(gone)} pruned, {len(rejected)} rejected by the check")
    for slug, problems in rejected:
        print(f"  REJECTED {slug}: {'; '.join(problems)}")
    return 1 if rejected else 0


def run_check(spots, path: Path) -> int:
    store = load(path)
    st, bad, gone = stale(spots, store), failing(spots, store), orphans(spots, store)
    for slug, reason in st:
        print(f"STALE {slug}: {reason}")
    for slug, problems in bad:
        print(f"FAILS {slug}: {'; '.join(problems)}")
    for slug in gone:
        print(f"ORPHAN {slug}")
    print(f"{len(st)} stale, {len(bad)} failing the check, {len(gone)} orphaned")
    return 1 if st or bad or gone else 0


def run_sample(spots, path: Path, n: int, seed: int) -> int:
    store = load(path)
    items = [(slug, p) for slug, p, _s, action, _r in plan(spots, store) if action == KEEP]
    for slug, payload in sorted(random.Random(seed).sample(items, min(n, len(items)))):
        kind = "full" if Dn.is_full(payload) else "short"
        text = store[slug]["description"]
        print(f"== {slug} ({payload.get('state')}, {kind}, {Dn.word_count(text.rsplit(chr(10)*2, 1)[0])} words)")
        print(text)
        print("facts:", json.dumps(payload, ensure_ascii=False))
        print()
    return 0


def _parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="List stale, failing and orphaned; write nothing.")
    mode.add_argument("--sample", type=int, metavar="N", help="Print N random stored descriptions.")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--input", type=Path, default=DEFAULT_ENRICHED_OUTPUT, help="spots_enriched.json")
    p.add_argument("--output", type=Path, default=OUTPUT_FILE, help="the stored descriptions")
    p.add_argument("--today", default=None, help="The 'written' date (default: today, UTC).")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = _parse_args(argv)
    spots = json.loads(Path(args.input).read_text(encoding="utf-8"))
    if args.check:
        return run_check(spots, args.output)
    if args.sample:
        return run_sample(spots, args.output, args.sample, args.seed)
    today = args.today or dt.datetime.now(dt.timezone.utc).date().isoformat()
    return run_write(spots, args.output, today)


if __name__ == "__main__":
    sys.exit(main())
