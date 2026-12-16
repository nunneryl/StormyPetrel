"""A short, facts-only intro for the region pages that were thin (frontend/app/region/[state]).

THE RULE IS THE SPOT DESCRIPTIONS' (pipeline/descriptions.py): a region's intro may state only
what its facts hold, and its facts are built from the spots' own description facts, so every break
type, place and buoy was already gated there (a break type only from a reviewed, researched or
scraped source; a place only from the Census lists in data/spot_towns.json). An intro is written
once from its facts and stored with them in data/region_intros.json; check_region_text holds the
text to the facts, and pipeline/tests/test_region_intros.py fails when a state's facts change
(its signature no longer matches), so the text is rewritten only then.

The frontend reads frontend/data/region_intros.json, the texts alone, which write_frontend copies
out of the store.

    python -m pipeline.region_intros            # print each state's facts and check its text
    python -m pipeline.region_intros --write    # and copy the texts to frontend/data
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from .descriptions import (_DIR, _INTERNAL, _MARKETING, _UNSOURCED, _BREAK_WORDS, _BOTTOM_WORDS,
                           default_context, description_payload, spot_fields)

ROOT = Path(__file__).resolve().parent
STORED = ROOT / "data" / "region_intros.json"
FRONTEND = ROOT.parent / "frontend" / "data" / "region_intros.json"
ROSTER = ROOT / "spots_enriched.json"
FACTS_VERSION = "r1"
MAX_WORDS = 70
NUMBER_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven",
                8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve", 13: "thirteen",
                14: "fourteen", 15: "fifteen", 16: "sixteen", 17: "seventeen", 18: "eighteen",
                19: "nineteen", 20: "twenty"}
# Words that may open a sentence, beyond the facts' own names.
STARTERS = frozenset("""a all and as at between both every five four from half in its it most nine
of on one seven six some ten that the their there these they three two wave each eight""".split())


def _places(slug, ctx):
    t = ctx.towns.get(slug) or {}
    return t.get("place") or t.get("name_place")


def region_facts(state, roster=None, ctx=None):
    """What a region's intro may state: its spots (as the site names them, north to south), the
    Census places they are in, the ways they face, their stated break types, the buoys they read
    and how many have a cam. Counts are of the state's active spots."""
    ctx = ctx or default_context()
    roster = roster if roster is not None else json.loads(ROSTER.read_text())
    spots = sorted((s for s in roster if s.get("region_hint") == state
                    and s.get("is_valid_surf_spot") is not False), key=lambda s: -float(s["lat"]))
    pays, places = [], []
    for s in spots:
        rec = spot_fields(s)
        p = description_payload(rec, ctx)
        pays.append(p)
        slug = rec.get("slug") or re.sub(r"^-+|-+$", "", re.sub(r"[^a-z0-9]+", "-", s["name"].lower()))
        pl = _places(slug, ctx)
        if pl and pl not in places:
            places.append(pl)
    buoys = Counter(p["buoy"][1] for p in pays if p.get("buoy") and p["buoy"][1])
    return {
        "state": state,
        "spots": len(pays),
        "names": [p["name"] for p in pays],
        "places": places,
        "facing": dict(Counter(p["facing"] for p in pays if p.get("facing")).most_common()),
        "breaks": dict(Counter(p["break_type"] for p in pays if p.get("break_type")).most_common()),
        "buoys": dict(buoys.most_common()),
        "buoy_count": len(buoys),
        "cams": sum(1 for p in pays if p.get("cam")),
    }


def signature(facts):
    blob = json.dumps({"v": FACTS_VERSION, "facts": facts}, sort_keys=True, separators=(",", ":"))
    return "r1:" + hashlib.sha1(blob.encode()).hexdigest()[:16]


def _allowed_numbers(f):
    counts = {f["spots"], f["cams"], f["buoy_count"], *f["facing"].values(), *f["breaks"].values(),
              *f["buoys"].values()}
    out = set()
    for n in counts:
        out |= {str(n), NUMBER_WORDS.get(n, str(n))}
    # "all", "most", "half" and the like say counts in words and need no allowance.
    return out


def _allowed_names(f):
    names = [f["state"], *f["names"], *f["places"]]
    # A spot name without the state code the roster appends ("Assateague Island MD").
    names += [re.sub(r"\s+(?:MD|VB|WA|NH|DE|GA|VA)$", "", n) for n in f["names"]]
    for b in f["buoys"]:
        names += [b, f"{b} buoy"]
    return sorted({n for n in names if n}, key=len, reverse=True)


def check_region_text(text, f):
    """Every way *text* says something its facts *f* do not ([] passes): a name, number or
    direction not in them, a break type no spot has, a bottom (the facts hold none), an internal
    or marketing word, a claim no fact holds, or more than three sentences or MAX_WORDS words."""
    problems = []
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if s]
    if not 2 <= len(sentences) <= 3:
        problems.append(f"{len(sentences)} sentences, not 2 or 3")
    words = len(re.findall(r"[A-Za-z0-9'’-]+", text or ""))
    if words > MAX_WORDS:
        problems.append(f"{words} words, over {MAX_WORDS}")
    masked = text or ""
    for n in _allowed_names(f):
        masked = re.sub(r"(?<!\w)" + re.escape(n) + r"(?!\w)", "§", masked)
    if f["state"] not in (text or ""):
        problems.append("the state is not named")
    for m in re.finditer(r"\d[\d.,]*", masked):
        if m.group(0).rstrip(".,") not in _allowed_numbers(f):
            problems.append(f"a number not in its facts: {m.group(0)}")
    for word, n in NUMBER_WORDS.items():
        if re.search(r"\b" + n + r"\b", masked, re.I) and n not in _allowed_numbers(f):
            problems.append(f"a number not in its facts: {n}")
    for m in _DIR.finditer(masked):
        word = (m.group(1) + (m.group(2) or "")).lower()
        if word not in f["facing"]:
            problems.append(f"a direction not in its facts: {m.group(0)}")
    for m in re.finditer(r"(^|[.!?:;]\s+)?\b([A-Z][\w'’-]*)", masked):
        start = m.group(1) is not None or m.start(2) == 0
        if start and m.group(2).lower() in STARTERS:
            continue
        problems.append(f"a name not in its facts: {m.group(2)}")
    for pat, label in ((_INTERNAL, "an internal term"), (_MARKETING, "a marketing word"),
                       (_UNSOURCED, "a claim no fact holds")):
        for m in pat.finditer(masked):
            problems.append(f"{label}: {m.group(0)}")
    for kind, pat in _BREAK_WORDS.items():
        if re.search(pat, masked, re.I) and kind not in f["breaks"]:
            problems.append(f"a {kind} break no spot has")
    for kind, pat in _BOTTOM_WORDS.items():
        if re.search(pat, masked, re.I):
            problems.append(f"a bottom ({kind}): the facts hold none")
    if re.search(r"\bcams?\b", masked, re.I) and not f["cams"]:
        problems.append("a cam, but no spot has one")
    return problems


def stored():
    return json.loads(STORED.read_text()) if STORED.exists() else {}


def write_frontend(store=None):
    store = store if store is not None else stored()
    texts = {k: v["text"] for k, v in sorted(store.items()) if not k.startswith("_")}
    FRONTEND.write_text(json.dumps(texts, indent=2, ensure_ascii=False) + "\n")
    return texts


def main(argv):
    store = stored()
    ok = True
    for state, rec in store.items():
        if state.startswith("_"):
            continue
        f = region_facts(state)
        print(f"== {state}\n{json.dumps(f, ensure_ascii=False)}")
        if rec.get("signature") != signature(f):
            ok = False
            print("  STALE: its facts changed; rewrite the text")
        for p in check_region_text(rec.get("text", ""), f):
            ok = False
            print("  PROBLEM:", p)
    if "--write" in argv and ok:
        write_frontend(store)
        print(f"wrote {FRONTEND}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
