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
])
OLD_SEED = [{"spot_slug": "s", "cam_name": "The old name", "provider": "webcam",
             "attribution_url": "https://keep.example/"}]


def test_order_main_first_then_list_order_then_backups():
    # s: keep, fix, add one, add two, backup, add three (after the backup in the list), remove old.
    # The first add (one) is main; then keep, fix, two, three in list order; the backup last.
    dec = [_d("s", "remove", "https://old.example/cam"), _d("s", "keep", "https://keep.example"),
           _d("s", "fix", "https://fix.example/cam", was="https://gone.example"),
           _d("s", "add", "https://one.example/a"), _d("s", "add", "https://two.example/b"),
           _d("s", "backup", "https://bk.example/"), _d("s", "add", "https://three.example/c")]
    A.CREDIT["https://keep.example"] = "Keeper"
    A.CREDIT["https://bk.example/"] = "Backup Shop"
    try:
        got = A.build(dec, AUDIT, OLD_SEED)
    finally:
        del A.CREDIT["https://keep.example"], A.CREDIT["https://bk.example/"]
    assert [(e["attribution_url"], e["role"]) for e in got] == [
        ("https://one.example/a", "main"), ("https://keep.example", "more"),
        ("https://fix.example/cam", "more"), ("https://two.example/b", "more"),
        ("https://three.example/c", "more"), ("https://bk.example/", "backup")]


def test_display_rules_and_credits():
    dec = [_d("s", "add", "https://one.example/a"), _d("s", "add", "https://two.example/b"),
           _d("s", "add", "https://three.example/c"), _d("s", "fix", "https://fix.example/cam")]
    got = {e["attribution_url"]: e for e in A.build(dec, AUDIT, [])}
    one = got["https://one.example/a"]
    # allowed, a non-YouTube player: embedded with that player; credit before " / "
    assert (one["display_mode"], one["iframe_url"], one["attribution"]) == (
        "embed", "https://v.angelcam.com/iframe?v=abc&autoplay=1", "Playa Bowls")
    # allowed but the stream is YouTube: a link-out
    assert (got["https://two.example/b"]["display_mode"], got["https://two.example/b"].get("iframe_url")) == ("link", None)
    # allowed but a bare .m3u8 feed: a link-out; credit before ", "; its name clashes with One's
    three = got["https://three.example/c"]
    assert (three["display_mode"], three["attribution"], three["cam_name"]) == ("link", "Three", "One (2)")
    # not allowed: a link-out; credit before " (" and " via "
    assert (got["https://fix.example/cam"]["display_mode"], got["https://fix.example/cam"]["attribution"]) == ("link", "Fixer Inn")
    assert {e["provider"] for e in got.values()} == {"webcam"}


def test_an_alternate_page_is_credited_but_linked_and_an_image_url_is_embedded():
    got = A.build([_d("s", "add", "https://town.example/cams"),
                   _d("t", "keep", "https://img.example/latest.jpg")], AUDIT, [])
    town, img = got
    # the row's backup_url: its owner, but the verdict is about the row's own player
    assert (town["attribution"], town["display_mode"], town["cam_name"]) == ("Town of Somewhere", "link", "Town cam")
    # allowed, no player named, the URL itself an image: embedded as an image
    assert (img["display_mode"], img["iframe_url"], img.get("image"), img["attribution"]) == (
        "embed", "https://img.example/latest.jpg", True, "USGS")


def test_keep_keeps_its_old_name_and_youtube_is_never_embedded():
    A.CREDIT["https://keep.example"] = "Keeper"
    try:
        got = A.build([_d("s", "keep", "https://keep.example"),
                       _d("u", "add", "https://www.youtube.com/watch?v=BBBBBBBBBBB")],
                      _index([_a("u", "https://www.youtube.com/watch?v=BBBBBBBBBBB", owner="Beach Live Cams",
                                 allowed="yes", why="YouTube embed URL oEmbed 200")]), OLD_SEED)
    finally:
        del A.CREDIT["https://keep.example"]
    assert got[0]["cam_name"] == "The old name"
    assert (got[1]["provider"], got[1]["display_mode"], got[1]["attribution"]) == ("youtube", "link", "Beach Live Cams")
    # a YouTube cam whose verdict names some other page is still a link-out
    yt = "https://www.youtube.com/watch?v=CCCCCCCCCCC"
    got = A.build([_d("u", "add", yt)], _index([_a("u", yt, owner="Pier Cam", allowed="yes",
                                                   why="played on https://test.example/page in 2 s")]), [])
    assert (got[0]["provider"], got[0]["display_mode"], got[0].get("iframe_url")) == ("youtube", "link", None)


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
    # the dropped line's next add becomes main; the backup is the same URL as it: one row; r none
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
    assert not any(e["provider"] == "youtube" and e["display_mode"] == "embed" for e in seed)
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
    assert [(e["attribution_url"], e["display_mode"]) for e in dm] == [
        ("https://www.delmar.ca.us/767/Beach-Surf-Cameras", "link")]
    jx = [e for e in seed if e["spot_slug"] == "jacksonville-beach-pier"][0]
    assert (jx["provider"], jx["display_mode"]) == ("youtube", "link")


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


def test_a_youtube_link_needs_no_channel_but_an_embed_does():
    assert SC._validate({"spot_slug": "s", "cam_name": "c", "provider": "youtube",
                         "display_mode": "link", "attribution_url": "https://www.youtube.com/watch?v=x"}) is None
    assert SC._validate({"spot_slug": "s", "cam_name": "c", "provider": "youtube",
                         "display_mode": "embed", "iframe_url": "https://www.youtube.com/embed/x"}) == \
        "embedded youtube provider requires channel_id"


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


def test_point_lookout_embeds_the_south_view_of_the_beach():
    seed = json.loads(A.SEED.read_text())["cams"]
    pl = [e for e in seed if e["spot_slug"] == "point-lookout"]
    assert [(e["attribution_url"], e["display_mode"], e["iframe_url"]) for e in pl] == [
        ("https://lishore.org/jones/latest.php", "embed", "https://lishore.org/data/L5BBlatest.jpg")]
