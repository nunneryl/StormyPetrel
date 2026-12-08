"""Seed the cams table from pipeline/data/cam_seed.json.

Idempotent: re-running upserts on (spot_slug, cam_name) so re-seeding
after editing the JSON updates the existing row instead of inserting a
duplicate.

Every cam is a link-out to its owner's page (attribution_url): since Lukas's
review (2026-12-08) no cam is embedded, so an entry with an iframe_url or a
display_mode other than "link" is refused.

CLI:
    python -m pipeline.seed_cams [--input pipeline/data/cam_seed.json] [-v]
    python -m pipeline.seed_cams --replace [--apply]

--replace makes the table match the seed exactly, which a plain upsert cannot: a cam the seed no
longer lists is deleted, and the spot page shows a spot's cams in id order (lib/cams.ts), so a
spot whose cams changed has its rows deleted and re-inserted in the seed's order (main cam first,
backups last). A spot whose rows already match is left alone. A dry run (the plan, nothing
written) unless --apply is given. Run by .github/workflows/cams-seed.yml.

Env:
    SUPABASE_URL, SUPABASE_SERVICE_KEY — required.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from .db_import import get_client

log = logging.getLogger("pipeline.seed_cams")

DEFAULT_INPUT = Path(__file__).parent / "data" / "cam_seed.json"

REQUIRED_FIELDS = ("spot_slug", "cam_name", "provider")


def _validate(entry: dict) -> str | None:
    """Return None if the entry is well-formed; an error string otherwise."""
    for f in REQUIRED_FIELDS:
        if not entry.get(f):
            return f"missing required field {f!r}"
    display_mode = entry.get("display_mode") or "link"
    # Links only (Lukas, 2026-12-08): no cam is embedded anywhere, so a seed entry that asks for a
    # player, a still image or an iframe is refused rather than loaded.
    if display_mode != "link":
        return f"cams are links only, not display_mode {display_mode!r}"
    if entry.get("iframe_url"):
        return "cams are links only: no iframe_url"
    if not entry.get("attribution_url"):
        return "a cam needs attribution_url (the owner's page it links to)"
    return None


def _build_row(entry: dict) -> dict:
    """Translate one seed entry into the DB row shape: a link-out, nothing to embed."""
    provider = entry["provider"]
    iframe_url = embed_url = None
    display_mode = "link"
    # Every cam seeds as 'active'; the check_cams health script flips a
    # row to 'offline' when its page actually goes away.
    status = "active"
    return {
        "spot_slug": entry["spot_slug"],
        "cam_name": entry["cam_name"],
        "provider": provider,
        "channel_id": entry.get("channel_id"),
        "iframe_url": iframe_url,
        "embed_url": embed_url,
        "attribution": entry.get("attribution"),
        "attribution_url": entry.get("attribution_url"),
        "display_mode": display_mode,
        "status": status,
        "last_checked_at": datetime.now(timezone.utc).isoformat(),
    }


def seed(client, entries: list[dict]) -> tuple[int, int]:
    """Upsert each entry. Returns (written, failed)."""
    written = 0
    failed = 0
    for entry in entries:
        problem = _validate(entry)
        if problem:
            log.error("skipping %s/%s: %s",
                      entry.get("spot_slug"), entry.get("cam_name"), problem)
            failed += 1
            continue
        row = _build_row(entry)
        try:
            client.table("cams").upsert(
                row, on_conflict="spot_slug,cam_name"
            ).execute()
            written += 1
        except Exception:  # noqa: BLE001
            log.exception(
                "upsert failed for %s/%s",
                row["spot_slug"], row["cam_name"],
            )
            failed += 1
    return written, failed


# The fields that say a stored row is the seed's (its status and times are the checkers').
COMPARED = ("cam_name", "provider", "channel_id", "iframe_url", "attribution", "attribution_url",
            "display_mode")


def plan_replace(existing: list[dict], entries: list[dict]) -> dict:
    """What --replace does to the table: {"delete_ids", "insert" (rows, a spot's in seed order),
    "rewritten", "cleared", "unchanged"} (spot slugs). *existing*: the table's rows with id and
    the COMPARED fields; *entries*: the validated seed entries in order."""
    target: dict[str, list[dict]] = {}
    for e in entries:
        target.setdefault(e["spot_slug"], []).append(_build_row(e))
    stored: dict[str, list[dict]] = {}
    for r in sorted(existing, key=lambda r: r["id"]):
        stored.setdefault(r.get("spot_slug"), []).append(r)
    plan = {"delete_ids": [], "insert": [], "rewritten": [], "cleared": [], "unchanged": []}
    for slug, rows in target.items():
        have = stored.get(slug, [])
        if [tuple(h.get(k) for k in COMPARED) for h in have] == \
                [tuple(r.get(k) for k in COMPARED) for r in rows]:
            plan["unchanged"].append(slug)
            continue
        plan["delete_ids"] += [h["id"] for h in have]
        plan["insert"].append(rows)
        plan["rewritten"].append(slug)
    for slug, have in stored.items():
        if slug not in target:
            plan["delete_ids"] += [h["id"] for h in have]
            plan["cleared"].append(slug)
    return plan


def apply_replace(client, plan: dict) -> None:
    """Delete, then insert each spot's rows in one call so their ids follow the seed's order."""
    ids = plan["delete_ids"]
    for i in range(0, len(ids), 200):
        client.table("cams").delete().in_("id", ids[i:i + 200]).execute()
    for rows in plan["insert"]:
        client.table("cams").insert(rows).execute()


def replace(client, entries: list[dict], apply: bool) -> int:
    bad = [(e.get("spot_slug"), e.get("cam_name"), _validate(e)) for e in entries if _validate(e)]
    for slug, name, why in bad:
        log.error("invalid seed entry %s/%s: %s", slug, name, why)
    if bad:
        return 1
    existing = (client.table("cams").select("id, spot_slug, " + ", ".join(COMPARED))
                .order("id").execute().data or [])
    plan = plan_replace(existing, entries)
    log.info("replace plan: %d cams in the table, %d in the seed; %d spots unchanged, %d "
             "rewritten, %d cleared; %d rows deleted, %d inserted",
             len(existing), len(entries), len(plan["unchanged"]), len(plan["rewritten"]),
             len(plan["cleared"]), len(plan["delete_ids"]), sum(len(r) for r in plan["insert"]))
    for slug in plan["cleared"]:
        log.info("  cleared  %s", slug)
    for slug in plan["rewritten"]:
        log.info("  rewrite  %s", slug)
    if not apply:
        log.info("dry run: nothing written (--apply to write)")
        return 0
    apply_replace(client, plan)
    log.info("applied")
    return 0


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Seed the cams table from JSON.")
    p.add_argument("--input", type=Path, default=DEFAULT_INPUT,
                   help="Path to cam_seed.json")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--replace", action="store_true",
                   help="make the table match the seed exactly (dry run unless --apply)")
    p.add_argument("--apply", action="store_true", help="with --replace: write the changes")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    if not args.input.exists():
        log.error("seed file not found: %s", args.input)
        return 2

    payload = json.loads(args.input.read_text())
    entries = payload.get("cams") if isinstance(payload, dict) else payload
    if not isinstance(entries, list):
        log.error("expected a JSON array (or {cams: [...]})")
        return 2

    client = get_client()
    if args.replace:
        return replace(client, entries, args.apply)
    written, failed = seed(client, entries)
    log.info("done. wrote=%d, failed=%d", written, failed)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
