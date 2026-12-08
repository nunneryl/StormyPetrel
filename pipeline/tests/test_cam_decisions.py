"""pipeline/apply_cam_decisions.py and seed_cams --replace: Lukas's cam review (2026-12-08) applied
to the seed and the table. Every expected value is worked by hand from the fixtures."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pytest

from pipeline import apply_cam_decisions as A
from pipeline import seed_cams as SC

ROOT = Path(__file__).resolve().parents[2]


def _d(slug, decision, url, was="", note=""):
    return {"spot_slug": slug, "decision": decision, "url": url, "was_url": was, "note": note}


def _a(slug, url, owner="Owner Co (hosted)", allowed="no", why="", name="Cam", **kw):
    row = {"spot_slug": slug, "url": url, "owner": owner, "embedding_allowed": allowed,
           "embedding_why": why, "cam_name": name, "suggested_fix": "", "backup_url": ""}
    row.update(kw)
    return row


def _index(rows):
    out = {}
    for col in ("url", "suggested_fix", "backup_url"):
        for a in rows:
            if a[col]:
                out.setdefault((a["spot_slug"], A.norm(a[col])), (a, col))
                out.setdefault(("*", A.norm(a[col])), (a, col))
    return out


AUDIT = _index([
    _a("s", "https://old.example/cam", owner="Old Cam LLC", name="Old cam"),
    _a("s", "https://fix.example/cam", owner="Fixer Inn (via X)", name="Fixed cam"),
    _a("s", "https://one.example/a", owner="Playa Bowls / Coastal Camera Network", allowed="yes",
       why="played inside an iframe on a test page in 2.1 s: https://v.angelcam.com/iframe?v=abc&autoplay=1",
       name="One"),
    _a("s", "https://two.example/b", owner="Two Hotel", allowed="yes",
       why="YouTube embed https://www.youtube.com/embed/AAAAAAAAAAA; oEmbed 200", name="Two"),
    _a("s", "https://three.example/c", owner="Three, Ocean Blvd", allowed="yes",
       why="played inside an iframe: https://stage.example/stream/hls.m3u8", name="One"),
    _a("s", "https://row.example/main", owner="Town of Somewhere", allowed="yes",
       why="played inside an iframe on a test page in 3 s: https://player.example/x",
       name="Town cam", backup_url="https://town.example/cams"),
    _a("t", "https://img.example/latest.jpg", owner="USGS (CoastCam)", allowed="yes",
       why="US federal work; a plain image with no framing headers", name="Snapshot"),
    _a("u", "https://www.youtube.com/watch?v=BBBBBBBBBBB", owner="Beach Live Cams", allowed="yes",
       why="YouTube embed URL oEmbed 200", name="Beach Live"),
])
OLD_SEED = [{"spot_slug": "s", "cam_name": "The old name", "provider": "webcam",
             "attribution_url": "https://keep.example/"}]


def test_a_cam_the_spot_had_stays_main_and_the_adds_follow_in_list_order():
    # s: remove old, add one, keep, fix, add two, backup, add three (after the backup in the list).
    # The spot already had the kept cam (keep): it stays main, though an add comes first in the
    # list; then fix, one, two, three in list order; the backup last.
    dec = [_d("s", "remove", "https://old.example/cam"), _d("s", "add", "https://one.example/a"),
           _d("s", "keep", "https://keep.example"),
           _d("s", "fix", "https://fix.example/cam", was="https://gone.example"),
           _d("s", "add", "https://two.example/b"),
           _d("s", "backup", "https://bk.example/"), _d("s", "add", "https://three.example/c")]
    A.CREDIT["https://keep.example"] = "Keeper"
    A.CREDIT["https://bk.example/"] = "Backup Shop"
    try:
        got = A.build(dec, AUDIT, OLD_SEED)
        # a fix (no keep) is main just the same, ahead of an earlier add
        fixed = A.build([_d("t", "add", "https://two.example/b"),
                         _d("t", "fix", "https://fix.example/cam", was="https://gone.example")], AUDIT, [])
        # no keep or fix: the first add is main
        new = A.build([_d("u", "add", "https://two.example/b"), _d("u", "add", "https://one.example/a")], AUDIT, [])
    finally:
        del A.CREDIT["https://keep.example"], A.CREDIT["https://bk.example/"]
    assert [(e["attribution_url"], e["role"]) for e in got] == [
        ("https://keep.example", "main"), ("https://one.example/a", "more"),
        ("https://fix.example/cam", "more"), ("https://two.example/b", "more"),
        ("https://three.example/c", "more"), ("https://bk.example/", "backup")]
    assert [e["attribution_url"] for e in fixed] == ["https://fix.example/cam", "https://two.example/b"]
    assert [e["attribution_url"] for e in new] == ["https://two.example/b", "https://one.example/a"]


def test_main_cam_names_the_exception():
    A.MAIN_CAM["v"] = "https://two.example/b"
    try:
        got = A.build([_d("v", "fix", "https://fix.example/cam", was="https://gone.example"),
                       _d("v", "add", "https://one.example/a"), _d("v", "add", "https://two.example/b")],
                      AUDIT, [])
    finally:
        del A.MAIN_CAM["v"]
    assert [e["attribution_url"] for e in got] == [
        "https://two.example/b", "https://fix.example/cam", "https://one.example/a"]


def test_every_cam_is_a_link_with_its_owner_credited():
    # the audit allows embedding some of these (a player, a YouTube embed, a feed, an image): links all
    dec = [_d("s", "add", "https://one.example/a"), _d("s", "add", "https://two.example/b"),
           _d("s", "add", "https://three.example/c"), _d("s", "fix", "https://fix.example/cam"),
           _d("s", "add", "https://town.example/cams"), _d("t", "keep", "https://img.example/latest.jpg"),
           _d("u", "add", "https://www.youtube.com/watch?v=BBBBBBBBBBB")]
    got = {e["attribution_url"]: e for e in A.build(dec, AUDIT, [])}
    assert {e["display_mode"] for e in got.values()} == {"link"}
    assert not any("iframe_url" in e or "image" in e for e in got.values())
    # the credit: the audit's owner trimmed before " / ", ", ", " (" and " via "; a cam named
    # like another on the spot is numbered
    assert {u: e["attribution"] for u, e in got.items()} == {
        "https://one.example/a": "Playa Bowls", "https://two.example/b": "Two Hotel",
        "https://three.example/c": "Three", "https://fix.example/cam": "Fixer Inn",
        "https://town.example/cams": "Town of Somewhere", "https://img.example/latest.jpg": "USGS",
        "https://www.youtube.com/watch?v=BBBBBBBBBBB": "Beach Live Cams"}
    assert got["https://three.example/c"]["cam_name"] == "One (2)"
    assert got["https://town.example/cams"]["cam_name"] == "Town cam"   # named from its backup_url row
    assert got["https://www.youtube.com/watch?v=BBBBBBBBBBB"]["provider"] == "youtube"


def test_keep_keeps_its_old_name():
    A.CREDIT["https://keep.example"] = "Keeper"
    try:
        got = A.build([_d("s", "keep", "https://keep.example")], AUDIT, OLD_SEED)
    finally:
        del A.CREDIT["https://keep.example"]
    assert got[0]["cam_name"] == "The old name"


def test_same_stream_and_same_url_keep_one_and_a_spot_of_removes_has_none():
    A.SAME_STREAM[("s", "https://dup.example/")] = "test"
    A.CREDIT.update({"https://dup.example/": "Dup", "https://owner.example/": "Owner"})
    try:
        got = A.build([_d("s", "add", "https://dup.example/"), _d("s", "add", "https://owner.example/"),
                       _d("s", "backup", "https://OWNER.example"), _d("r", "remove", "https://old.example/cam")],
                      AUDIT, [])
    finally:
        del A.SAME_STREAM[("s", "https://dup.example/")]
        del A.CREDIT["https://dup.example/"], A.CREDIT["https://owner.example/"]
    # no keep or fix: the dropped line's next add is main; the backup is the same URL: one row; r none
    assert [(e["spot_slug"], e["attribution_url"], e["role"]) for e in got] == [
        ("s", "https://owner.example/", "main")]


def test_a_spot_with_only_backups_shows_the_first_as_main():
    A.CREDIT.update({"https://b1.example/": "B1", "https://b2.example/": "B2"})
    try:
        got = A.build([_d("e", "backup", "https://b1.example/"), _d("e", "backup", "https://b2.example/")], AUDIT, [])
    finally:
        del A.CREDIT["https://b1.example/"], A.CREDIT["https://b2.example/"]
    assert [e["role"] for e in got] == ["main", "backup"]


@pytest.mark.parametrize("owner, want", [
    ("SwellMagnet (HDOnTap-hosted)", "SwellMagnet"), ("Crab's Claw Restaurant / Coastal Camera Network", "Crab's Claw Restaurant"),
    ("Ashworth by the Sea hotel, 295 Ocean Blvd", "Ashworth by the Sea hotel"),
    ("Dave & Kathy (luvinlife.me, private) via IPCamLive", "Dave & Kathy"),
    ("FireIsland.com with Surfline", "FireIsland.com"), ("unknown (IPCamLive alias)", None), ("", None)])
def test_clean_owner(owner, want):
    assert A.clean_owner(owner) == want


# --------------------------------------------------------------------------- #
# The committed files                                                          #
# --------------------------------------------------------------------------- #
def test_the_committed_decisions_are_lukass_list():
    rows = list(csv.DictReader(open(A.DECISIONS, encoding="utf-8")))
    assert list(rows[0]) == ["spot_slug", "decision", "url", "was_url", "note"]
    counts = {k: sum(r["decision"] == k for r in rows) for k in A.DECISION_KINDS}
    assert counts == {"remove": 8, "keep": 20, "fix": 44, "add": 229, "backup": 18}
    assert all(r["was_url"] for r in rows if r["decision"] == "fix")
    roster = {re.sub(r"[^a-z0-9]+", "-", s["name"].lower()).strip("-")
              for s in json.loads((ROOT / "pipeline" / "spots_enriched.json").read_text())}
    assert {r["spot_slug"] for r in rows} <= roster


def test_the_committed_seed_is_what_the_review_builds():
    assert A.main(["--check"]) == 0


def test_every_decision_is_in_the_seed_and_nothing_else():
    seed = json.loads(A.SEED.read_text())["cams"]
    have = {(e["spot_slug"], e["attribution_url"]) for e in seed}
    rows = list(csv.DictReader(open(A.DECISIONS, encoding="utf-8")))
    want = {(r["spot_slug"], r["url"]) for r in rows if r["decision"] != "remove"} - set(A.SAME_STREAM)
    assert have == want
    assert len(seed) == 310 and len({e["spot_slug"] for e in seed}) == 234
    # removed and not re-added: no cam (Mary's was removed and gets Ocean Mist added)
    for slug in ("sunset-cliffs", "diamond-head-cliffs", "kiahuna-beach", "lahaina-breakwall",
                 "ocracoke-beach", "monahans", "mustang-island"):
        assert not any(e["spot_slug"] == slug for e in seed), slug
    assert [e["attribution_url"] for e in seed if e["spot_slug"] == "marys"] == ["https://www.oceanmist.net/surf-cam-1/"]


def test_the_committed_seed_follows_the_display_rules():
    seed = json.loads(A.SEED.read_text())["cams"]
    # links only: nothing embedded
    assert {e["display_mode"] for e in seed} == {"link"}
    assert not any(e.get("iframe_url") or e.get("image") for e in seed)
    assert all(e["attribution"] and e["attribution_url"] for e in seed)
    for e in seed:
        assert SC._validate(e) is None, e
    by = {}
    for e in seed:
        by.setdefault(e["spot_slug"], []).append(e["role"])
    for slug, roles in by.items():
        assert roles[0] == "main" and roles.count("main") == 1, slug
        assert roles == roles[:1] + sorted(roles[1:], key=lambda r: r == "backup"), slug
    # Lukas's notes: Del Mar's city page (people choose the view); Jacksonville's stream linked out
    dm = [e for e in seed if e["spot_slug"] == "del-mar-beach"]
    assert [e["attribution_url"] for e in dm] == ["https://www.delmar.ca.us/767/Beach-Surf-Cameras"]
    jx = [e for e in seed if e["spot_slug"] == "jacksonville-beach-pier"][0]
    assert jx["provider"] == "youtube"


# The 11 spots that had a cam (keep or fix) and got adds: their main cam, by hand from the CSV.
ELEVEN = {
    "cocoa-beach-pier": "https://www.beachclubs.com/cocoa-beach-surf-cam",            # its first fix
    "ponce-inlet": "https://progressivesports.com/pages/ponce-inlet-surf-cam",       # the exception
    "cape-hatteras-lighthouse": "https://surfchex.com/cams/hatteras-web-cam/",
    "carolina-beach": "https://surfchex.com/cams/carolina-beach-web-cam/",
    "kitty-hawk-pier": "https://surfchex.com/cams/kitty-hawk-nc/",
    "kure-beach": "https://surfchex.com/cams/kure-beach-web-cam/",
    "rodanthe": "https://surfchex.com/cams/rodanthe-web-cam/",
    "sunset-beach-nc": "https://surfchex.com/cams/sunset-beach-north-carolina-webcam/",
    "bandon-beach": "https://surfchex.com/cams/bandon-or/",
    "misquamicut-state-beach": "https://www.pvinn.com/beach-cam",
    "south-padre-island": "https://southpadresurfcompany.com/south-padre-surf-cam",
}


def test_the_eleven_spots_that_had_a_cam_keep_it_as_main():
    rows = list(csv.DictReader(open(A.DECISIONS, encoding="utf-8")))
    kinds = {}
    for r in rows:
        kinds.setdefault(r["spot_slug"], set()).add(r["decision"])
    assert {s for s, k in kinds.items() if k & {"keep", "fix"} and "add" in k} == set(ELEVEN)
    seed = json.loads(A.SEED.read_text())["cams"]
    main = {e["spot_slug"]: e["attribution_url"] for e in seed if e["role"] == "main"}
    assert {s: main[s] for s in ELEVEN} == ELEVEN
    # Ponce Inlet: the Progressive Sports page, then the YouTube stream
    assert [e["provider"] for e in seed if e["spot_slug"] == "ponce-inlet"] == ["webcam", "youtube"]


# --------------------------------------------------------------------------- #
# seed_cams --replace                                                          #
# --------------------------------------------------------------------------- #
def _seed(slug, name, url, **kw):
    return {"spot_slug": slug, "cam_name": name, "provider": "webcam", "display_mode": "link",
            "attribution": "X", "attribution_url": url, **kw}


def _stored(i, slug, name, url):
    return {"id": i, "spot_slug": slug, "cam_name": name, "provider": "webcam", "channel_id": None,
            "iframe_url": None, "attribution": "X", "attribution_url": url, "display_mode": "link"}


def test_plan_replace_leaves_matches_rewrites_changes_and_clears_the_rest():
    existing = [_stored(1, "a", "A1", "u1"), _stored(2, "a", "A2", "u2"),   # a: same, same order
                _stored(4, "b", "B1", "v1"), _stored(3, "b", "B2", "v2"),   # b: by id, B2 first
                _stored(5, "c", "C", "w"),                                  # c: not in the seed
                _stored(6, "d", "D", "old")]                                # d: URL changed
    entries = [_seed("a", "A1", "u1"), _seed("a", "A2", "u2"), _seed("b", "B1", "v1"),
               _seed("b", "B2", "v2"), _seed("d", "D", "new"), _seed("e", "E", "x")]
    p = SC.plan_replace(existing, entries)
    assert (p["unchanged"], p["rewritten"], p["cleared"]) == (["a"], ["b", "d", "e"], ["c"])
    assert sorted(p["delete_ids"]) == [3, 4, 5, 6]
    assert [[r["cam_name"] for r in rows] for rows in p["insert"]] == [["B1", "B2"], ["D"], ["E"]]


class _Q:
    def __init__(self, log, table):
        self.log, self.table, self.op = log, table, None

    def delete(self):
        self.op = ["delete"]
        return self

    def in_(self, col, ids):
        self.op.append(list(ids))
        return self

    def insert(self, rows):
        self.op = ["insert", [r["cam_name"] for r in rows]]
        return self

    def execute(self):
        self.log.append(tuple([self.table] + self.op))
        return self


class _C:
    def __init__(self):
        self.log = []

    def table(self, name):
        return _Q(self.log, name)


def test_apply_replace_deletes_first_then_inserts_each_spot_in_order():
    c = _C()
    SC.apply_replace(c, {"delete_ids": [3, 4], "insert": [[{"cam_name": "B1"}, {"cam_name": "B2"}],
                                                          [{"cam_name": "E"}]]})
    assert c.log == [("cams", "delete", [3, 4]), ("cams", "insert", ["B1", "B2"]), ("cams", "insert", ["E"])]


def test_the_seeder_refuses_anything_but_a_link():
    link = {"spot_slug": "s", "cam_name": "c", "provider": "youtube",
            "attribution_url": "https://www.youtube.com/watch?v=x"}
    assert SC._validate(link) is None and SC._validate({**link, "display_mode": "link"}) is None
    assert SC._validate({**link, "display_mode": "embed"}) == "cams are links only, not display_mode 'embed'"
    assert SC._validate({**link, "iframe_url": "https://x.example/p"}) == "cams are links only: no iframe_url"
    assert SC._validate({**link, "attribution_url": ""}) == \
        "a cam needs attribution_url (the owner's page it links to)"
    row = SC._build_row({**link, "iframe_url": "https://x.example/p", "display_mode": "embed"})
    assert (row["display_mode"], row["iframe_url"], row["embed_url"]) == ("link", None, None)


def test_the_seed_workflow_is_a_dry_run_unless_apply_is_ticked():
    text = (ROOT / ".github" / "workflows" / "cams-seed.yml").read_text()
    assert "workflow_dispatch:" in text and "schedule:" not in text
    assert "default: false" in text and "python -m pipeline.apply_cam_decisions --check" in text
    assert 'set -- --replace\n          if [ "$CAMS_APPLY" = "true" ]; then set -- "$@" --apply; fi' in text
    assert "permissions:\n  contents: read" in text


def test_a_spot_description_names_its_main_cam():
    from pipeline import descriptions as D
    ctx = D.Context([], cams=[{"spot_slug": "s", "attribution": "Main Owner"},
                              {"spot_slug": "s", "attribution": "Backup Owner"}])
    assert ctx.cams["s"]["attribution"] == "Main Owner"
