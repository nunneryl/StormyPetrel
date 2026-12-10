"""What a spot description may say, the stored descriptions, and the check every one must pass.

STORED, NOT TEMPLATED (descriptions v3, 2026-12-10). Each spot's description is written once from its
facts (pipeline/generate_descriptions.py, through pipeline/description_writer.py) and stored with
those facts and their signature in pipeline/data/spot_descriptions.json. It is rewritten only when a
fact changes: the signature is 'v3:' plus a hash of FACTS_VERSION and the facts, so any change to a
fact (a researched break type, a moved buoy, a new cam, a new neighbour) makes the stored text stale,
and tests/test_descriptions_current.py fails until it is rewritten. pipeline/db_import.py writes the
stored text and its signature to spots.description on every run (description_columns).

THE FACTS (description_payload), from committed inputs only, never model recall:
  - the spot's shown name and state, and its town: GeoNames' nearest place within 5 km
    (pipeline/data/spot_towns.json, pipeline/build_spot_towns.py), left out when the name already
    holds it;
  - its break type and bottom, each only from a reviewed, researched or scraped source
    (STATED_SOURCES), and from that research's own words only whether the wave is a left, a right or
    both and whether the spot is exposed or sheltered (evidence_traits), never its other details;
  - its tide preference, from a stated source only;
  - our own data: which way the beach faces, its swell window, its best swell direction and its
    offshore wind, as 16-point compass words (never degrees);
  - its nearest buoy within BUOY_MAX_KM, its NOAA tide station, its live cam (the main cam's owner),
    and up to NEARBY_N other spots within NEARBY_MAX_KM.
Left out entirely: hazards, crowds, localism, parking, history, seasons, wave quality, and any field
with no value. A missing fact is left out, never hedged.

THE CHECK (check_text) fails a text that states a direction, number, name or claim not in its spot's
facts, uses a degree, an internal term (NWPS, CDIP, MOP, model) or a marketing word, or leaves out
the "Nearby spots" line the page links (frontend/lib/spotDescription.ts). See check_text.

WHY STORED. A template states facts in a fixed order and every page read alike; a model writing on
every run was tried (2026-10-13) and produced self-talk at the thinnest spots. Written once, checked
against its facts and stored, a description can read like a person wrote it and still never say
anything its facts do not.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from functools import lru_cache
from pathlib import Path

FACTS_VERSION = "f1"       # bump when what the facts hold changes (every stored text goes stale)
SIGNATURE_PREFIX = "v3:"
STORED = Path(__file__).resolve().parent / "data" / "spot_descriptions.json"
TOWNS = Path(__file__).resolve().parent / "data" / "spot_towns.json"
STATED_SOURCES = ("reviewed", "researched", "scraped")
GATED_FIELDS = ("break_type", "bottom", "tide_preference")  # each stated only from STATED_SOURCES

DATA = Path(__file__).resolve().parent / "data"
BUOY_MAX_KM = 150          # the page's own rule: no buoy is named beyond it (lib/buoyDisplay)
NEARBY_MAX_KM = 25
NEARBY_N = 3

_CARDINALS_8 = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def deg_to_cardinal(deg):
    if deg is None:
        return None
    return _CARDINALS_8[round((float(deg) % 360) / 45) % 8]


_WORDS_16 = ["north", "north-northeast", "northeast", "east-northeast", "east", "east-southeast",
             "southeast", "south-southeast", "south", "south-southwest", "southwest",
             "west-southwest", "west", "west-northwest", "northwest", "north-northwest"]


def deg_to_word(deg):
    """The 16-point compass word for *deg* ("east-southeast"), or None."""
    if deg is None:
        return None
    return _WORDS_16[round((float(deg) % 360) / 22.5) % 16]


def stated(value, source):
    """The value when its source may be stated plainly, else None."""
    if value in (None, "", "unknown"):
        return None
    return value if source in STATED_SOURCES else None


def _slug(name):
    from .db_import import _slugify       # lazily: db_import imports this module
    return _slugify(name or "")


def display_name(name, state):
    """The name the site shows (frontend/lib/spotName.ts): a trailing state, after a comma or a
    space, dropped; the name as it is when nothing would be left."""
    name = name or ""
    if not state:
        return name
    shown = re.sub(r"(?:,\s*|\s+)" + re.escape(state) + r"$", "", name, flags=re.I).strip()
    return shown or name


def _km(a_lat, a_lng, b_lat, b_lng):
    p = math.radians
    h = (math.sin(p(b_lat - a_lat) / 2) ** 2
         + math.cos(p(a_lat)) * math.cos(p(b_lat)) * math.sin(p(b_lng - a_lng) / 2) ** 2)
    return 2 * 6371.0 * math.asin(math.sqrt(h))


# --------------------------------------------------------------------------- #
# What research says, re-said                                                  #
# --------------------------------------------------------------------------- #
_LEFT = re.compile(r"\bleft[- ]?hand(?:er|ed)?\b|\blefthanders?\b", re.I)
_RIGHT = re.compile(r"\bright[- ]?hand(?:er|ed)?\b|\brighthanders?\b", re.I)
_BOTH = re.compile(r"\blefts? and rights?\b|\brights? and lefts?\b|\bboth (?:a )?left and right\b|"
                   r"\bboth left and right\b", re.I)
_EXPOSED = re.compile(r"\bexposed\b", re.I)
_SHELTERED = re.compile(r"\bsheltered\b", re.I)


def evidence_traits(evidence):
    """(hand, exposure) a research quote states plainly, each None when it does not.

    hand: 'left' or 'right' when the text calls the wave left-hand or right-hand and not the other;
    'both' when it speaks of lefts and rights (or calls it both). exposure: 'exposed' or 'sheltered'
    when the text uses exactly one of the two words. Only these phrases count: the description
    re-says what the source says in our words, and says nothing when the source is not plain."""
    text = evidence or ""
    left, right, both = bool(_LEFT.search(text)), bool(_RIGHT.search(text)), bool(_BOTH.search(text))
    hand = "both" if both or (left and right) else "left" if left else "right" if right else None
    exp, shel = bool(_EXPOSED.search(text)), bool(_SHELTERED.search(text))
    exposure = "exposed" if exp and not shel else "sheltered" if shel and not exp else None
    return hand, exposure


# --------------------------------------------------------------------------- #
# The facts beyond the spot's own row                                          #
# --------------------------------------------------------------------------- #
class Context:
    """Everything a description states that is not on the spot's own row: the other spots (for the
    nearby ones), the cams, the tide station names and the buoy names. Built from committed files
    only, so db_import and generate_descriptions build the same one."""

    def __init__(self, roster, cams=None, station_names=None, buoy_names=None, towns=None):
        self.spots = []
        for s in roster:
            if s.get("is_valid_surf_spot") is False or s.get("lat") is None or s.get("lng") is None:
                continue
            self.spots.append((_slug(s.get("name")), display_name(s.get("name"), s.get("region_hint")),
                               float(s["lat"]), float(s["lng"])))
        # A spot's main cam: the seed lists each spot's cams main first (apply_cam_decisions.py).
        self.cams = {}
        for c in cams or []:
            self.cams.setdefault(c["spot_slug"], c)
        self.station_names = station_names or {}
        self.buoy_names = buoy_names or {}
        self.towns = towns or {}

    def nearby(self, slug, lat, lng):
        if lat is None or lng is None:
            return []
        near = sorted((_km(float(lat), float(lng), la, lo), name) for s, name, la, lo in self.spots
                      if s != slug)
        return [[name, max(1, int(d + 0.5))] for d, name in near if d <= NEARBY_MAX_KM][:NEARBY_N]


def _read(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def context_for(roster):
    """The Context of *roster* (spots_enriched.json's spots) and the committed data files."""
    return Context(list(roster),
                   _read(DATA / "cam_seed.json", {}).get("cams", []),
                   _read(DATA / "tide_station_names.json", {}).get("stations", {}),
                   _read(DATA / "buoy_names.json", {}).get("stations", {}),
                   _read(TOWNS, {}).get("spots", {}))


@lru_cache(maxsize=1)
def default_context():
    """The Context of the committed roster and data files (what db_import imports)."""
    from .config import DEFAULT_ENRICHED_OUTPUT
    return context_for(_read(DEFAULT_ENRICHED_OUTPUT, []))


# --------------------------------------------------------------------------- #
# The payload                                                                  #
# --------------------------------------------------------------------------- #
def description_payload(rec, ctx=None):
    """What a description may state about one spot. `rec` uses the spots-table names (state, not
    region_hint): db_import's record, or a roster spot through spot_fields(). *ctx* defaults to the
    committed files' Context. Absent facts are absent, never null."""
    ctx = ctx or default_context()
    name, state = rec.get("name"), rec.get("state")
    slug = rec.get("slug") or _slug(name)
    break_type = stated(rec.get("break_type"), rec.get("break_type_source"))
    hand, exposure = (evidence_traits(rec.get("break_type_evidence")) if break_type
                      else (None, None))
    buoy_id, buoy_km = rec.get("nearest_buoy_id"), rec.get("nearest_buoy_dist_km")
    buoy = None
    if buoy_id and buoy_km is not None and float(buoy_km) <= BUOY_MAX_KM:
        known = ctx.buoy_names.get(str(buoy_id).lower()) or {}
        buoy = [str(buoy_id), known.get("name"), max(1, int(float(buoy_km) + 0.5)),
                "station" if known and "buoy" not in (known.get("type") or "").lower() else "buoy"]
    tide_id, tide_km = rec.get("nearest_tide_station_id"), rec.get("nearest_tide_station_dist_km")
    tide = ([tide_id, ctx.station_names.get(str(tide_id)), max(1, int(float(tide_km) + 0.5)),
             bool(rec.get("tide_height_suppressed"))]
            if tide_id and tide_km is not None else None)
    cam = ctx.cams.get(slug)
    shown = display_name(name, state)
    place = (ctx.towns.get(slug) or {}).get("place")
    town = place if place and not re.search(r"(?<!\w)" + re.escape(place) + r"(?!\w)", shown, re.I) else None
    # In compass order from north, so a window in two parts reads "from north to south-southeast
    # and from south-southwest round to southwest", whatever order the arcs are stored in.
    arcs = sorted((a for a in (rec.get("swell_window_arcs") or []) if isinstance(a, dict)
                   and a.get("min") is not None and a.get("max") is not None),
                  key=lambda a: float(a["min"]) % 360)
    window = [[deg_to_word(a["min"]), deg_to_word(a["max"])] for a in arcs]
    payload = {
        "name": shown,
        "state": state,
        "town": town,
        "break_type": break_type,
        "hand": hand,
        "exposure": exposure,
        "bottom": stated(rec.get("bottom"), rec.get("bottom_source")),
        "tide_preference": stated(rec.get("tide_preference"), rec.get("tide_preference_source")),
        "buoy": buoy,
        "tide_station": tide,
        "cam": (cam.get("attribution") or cam.get("cam_name")) if cam else None,
        "nearby": ctx.nearby(slug, rec.get("lat"), rec.get("lng")) or None,
        "facing": deg_to_word(rec.get("orientation_deg")),
        "window": window or None,
        "best_swell": deg_to_word(rec.get("optimal_swell_dir")),
        "offshore_wind": deg_to_word(rec.get("offshore_wind_deg")),
    }
    return {k: v for k, v in payload.items() if v not in (None, "", [])}


PAYLOAD_INPUTS = ("name", "lat", "lng", "break_type", "break_type_source", "break_type_evidence",
                  "bottom", "bottom_source", "tide_preference", "tide_preference_source",
                  "nearest_buoy_id", "nearest_buoy_dist_km", "nearest_tide_station_id",
                  "nearest_tide_station_dist_km", "tide_height_suppressed", "orientation_deg",
                  "swell_window_arcs", "optimal_swell_dir", "offshore_wind_deg")


def spot_fields(spot):
    """A roster spot (spots_enriched.json) under the spots-table names, exactly as db_import's
    _spot_record maps it: state from region_hint, every other input only when the key is present."""
    rec = {"state": spot.get("region_hint")}
    for k in PAYLOAD_INPUTS:
        if k in spot:
            rec[k] = spot[k]
    return rec


def canonical(payload):
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def description_signature(payload):
    """'v3:' + 16 hex of sha1(FACTS_VERSION, the facts). Stable across key order."""
    digest = hashlib.sha1(f"{FACTS_VERSION}\n{canonical(payload)}".encode("utf-8")).hexdigest()
    return SIGNATURE_PREFIX + digest[:16]


def is_current(signature):
    """A signature of this version (v3): a stored description written from facts."""
    return isinstance(signature, str) and signature.startswith(SIGNATURE_PREFIX)


def is_full(payload):
    """Enough sourced facts to say what the break is: a break type plus a bottom or a trait."""
    return bool(payload.get("break_type")) and bool(
        payload.get("bottom") or payload.get("hand") or payload.get("exposure"))


@lru_cache(maxsize=1)
def stored_descriptions():
    """{slug: {description, facts, signature, written}} from pipeline/data/spot_descriptions.json."""
    data = _read(STORED, {})
    return data if isinstance(data, dict) else {}


def stored_for(slug, payload, store=None):
    """(text, signature) of the stored description when it was written from exactly these facts,
    else (None, current signature)."""
    sig = description_signature(payload)
    entry = (store if store is not None else stored_descriptions()).get(slug) or {}
    if entry.get("signature") == sig and entry.get("description"):
        return entry["description"], sig
    return None, sig



# --------------------------------------------------------------------------- #
# The nearby line the page links                                               #
# --------------------------------------------------------------------------- #
NEARBY_LEAD = "Nearby spots: "


def _list(items):
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def nearby_line(payload):
    """'Nearby spots: A (2 km), B (3 km) and C (5 km).', the line frontend/lib/spotDescription.ts
    turns into links, or None for a spot with no neighbour within NEARBY_MAX_KM."""
    near = payload.get("nearby")
    if not near:
        return None
    return NEARBY_LEAD + _list([f"{n} ({km} km)" for n, km in near]) + "."


# --------------------------------------------------------------------------- #
# The check                                                                    #
# --------------------------------------------------------------------------- #
FULL_MAX_WORDS = 140
SHORT_MAX_WORDS = 100
BUOY_FAR_KM = 50          # a buoy's distance is stated only beyond this...
BUOY_OWN_KM = 5           # ...or within this, where it reads as the spot's own

# Words that may open a sentence (the rest of a sentence's capitals must be the facts' names).
STARTERS = frozenset("""a aim an and any as at best between but closest facing for from given here
high in it its look low mid nearest on once open pair plan swell that the then there this tide tides
wait watch when where whatever wind with without your""".split())

_DIR = re.compile(r"\b((?:north|south)(?:east|west)?|east|west)((?:-(?:(?:north|south)(?:east|west)?|east|west))*)"
                  r"(?:erly|ern|ward|wards)?\b", re.I)
_INTERNAL = re.compile(r"\b(NWPS|CDIP|MOP|WAVEWATCH|WW3|ECMWF|HRRR|GFS|models?|modell?ed|algorithms?|"
                       r"roster|payload|dataset)\b", re.I)
_MARKETING = re.compile(r"\b(nestled|gem|paradise|world[- ]class|hidden|stunning|breathtaking|iconic|"
                        r"epic|legendary|famous|best[- ]kept|must[- ]surf|idyllic|picturesque|scenic|"
                        r"pristine|perfect|premier|renowned|beloved|favou?rite)\b", re.I)
_UNSOURCED = re.compile(r"\b(hazards?|hazardous|danger\w*|rip currents?|rips?|currents?|sharks?|"
                        r"urchins?|crowd\w*|locals?|localism|parking|lots?|histor\w*|seasons?|seasonal|"
                        r"winter|summer|autumn|year[- ]round|consistent\w*|beginners?|experts?|"
                        r"advanced|intermediate|novices?|barrel\w*|hollow|powerful|mellow|gentle|"
                        r"mushy|long rides?|fun|heavy|fickle|reliable|quality|swimmers?|lifeguards?|"
                        r"pier|piers|inlet|harbou?r|cove|bay|headland|cliffs?|sandbars?|banks?|"
                        r"peaks?|closeouts?|close[- ]outs?)\b", re.I)
_BREAK_WORDS = {"beach": r"\bbeach break", "point": r"\bpoint\b", "reef": r"\breef\b",
                "jetty": r"\bjett(?:y|ies)\b", "rivermouth": r"\briver ?mouth\b"}
_BOTTOM_WORDS = {"sand": r"\bsand(?:y)?\b", "rock": r"\brock(?:s|y)?\b", "mixed": r"\bmixed\b",
                 "coral": r"\bcoral\b", "cobble": r"\bcobbles?(?:tones?)?\b"}
_OTHER_BOTTOMS = r"\b(boulders?|stones?|gravel|shingle|pebbles?|lava)\b"
_TIDE_WORDS = {"low": r"\blow\b", "mid": r"\b(?:mid|middle|half)\b", "high": r"\bhigh\b",
               "all": r"\b(?:all|every|any) (?:stages?|states?) of the tide\b|\bany tide\b|"
                      r"\bwhatever the tide\b|\ball tides\b"}
_TIDE_ALLOWED = {"low": {"low"}, "low_mid": {"low", "mid"}, "mid": {"mid"}, "mid_high": {"mid", "high"},
                 "high": {"high"}, "all": {"all"}}


def allowed_names(p):
    """Every name the facts hold, longest first: what the text may capitalise mid-sentence."""
    names = [p.get("name"), p.get("state"), p.get("town"), p.get("cam"), "NOAA", "NDBC"]
    buoy, tide = p.get("buoy"), p.get("tide_station")
    if buoy and buoy[1]:
        names += [buoy[1], f"{buoy[1]} {buoy[3]}"]       # "the Bethany Beach buoy" is the buoy's name
    if tide and tide[1]:
        names.append(tide[1])
    names += [n for n, _km in (p.get("nearby") or [])]
    return sorted({n for n in names if n}, key=len, reverse=True)


def allowed_directions(p):
    words = {p.get("facing"), p.get("best_swell"), p.get("offshore_wind")}
    for a, b in p.get("window") or []:
        words |= {a, b}
    return {w for w in words if w}


def allowed_numbers(p):
    buoy = p.get("buoy")
    nums = set()
    if buoy:
        bid, name, km, _kind = buoy
        if km > BUOY_FAR_KM or km <= BUOY_OWN_KM:
            nums.add(str(km))
        if not name:
            nums.add(str(bid).upper())
    return nums


def _has(text, word):
    return re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text) is not None


def word_count(text):
    return len(re.findall(r"[A-Za-z0-9'’-]+", text))


def check_text(text, p):
    """Every way *text* says something its facts *p* (description_payload) do not, or breaks the
    shape the page needs ([] passes). Names are taken out first, so 'Deerfield Beach Pier' is a name
    and not a claim that the spot is a pier; what is left may hold only the facts' own directions,
    numbers, breaks, bottoms, sides, exposure, tide, buoy, tide station and cam."""
    problems = []
    parts = (text or "").split("\n\n")
    near = nearby_line(p)
    if near:
        if parts[-1] != near:
            problems.append("the last line is not the 'Nearby spots' line its facts give")
        body_parts = parts[:-1]
    else:
        if any(x.startswith(NEARBY_LEAD) for x in parts):
            problems.append("a 'Nearby spots' line, but no nearby spot in its facts")
        body_parts = parts
    if len(body_parts) != 2:
        problems.append(f"{len(body_parts)} paragraphs before the nearby line, not 2")
    body = "\n\n".join(body_parts)
    limit = FULL_MAX_WORDS if is_full(p) else SHORT_MAX_WORDS
    if word_count(body) > limit:
        problems.append(f"{word_count(body)} words, over {limit}")
    name = p.get("name") or ""

    def times(word):
        """How often *word* stands on its own: not inside a longer name of the facts (the cam's
        owner "City of Dana Point", the buoy "East Santa Barbara") that holds it."""
        t = body
        for n in allowed_names(p):
            if n != word and len(n) > len(word) and _has(n, word):
                t = re.sub(r"(?<!\w)" + re.escape(n) + r"(?!\w)", "§", t)
        return len(re.findall(r"(?<!\w)" + re.escape(word) + r"(?!\w)", t))
    if times(name) != 1:
        problems.append(f"the spot's name appears {times(name)} times, not once")
    if p.get("town") and times(p["town"]) > 1:
        problems.append("the town appears more than once")
    masked = body
    for n in allowed_names(p):
        masked = re.sub(r"(?<!\w)" + re.escape(n) + r"(?!\w)", "§", masked)
    if "°" in masked or re.search(r"\bdegrees?\b", masked, re.I):
        problems.append("a degree")
    for m in re.finditer(r"\d[\d.,]*", masked):
        if m.group(0).rstrip(".,") not in allowed_numbers(p):
            problems.append(f"a number not in its facts: {m.group(0)}")
    dirs = allowed_directions(p)
    for m in _DIR.finditer(masked):
        word = (m.group(1) + (m.group(2) or "")).lower()
        if word not in dirs:
            problems.append(f"a direction not in its facts: {m.group(0)}")
    for m in re.finditer(r"(^|[.!?:;]\s+|\n)?\b([A-Z][\w'’-]*)", masked):
        word = m.group(2)
        start = m.group(1) is not None or m.start(2) == 0
        if start and word.lower() in STARTERS:
            continue
        problems.append(f"a name not in its facts: {word}")
    for pat, label in ((_INTERNAL, "an internal term"), (_MARKETING, "a marketing word"),
                       (_UNSOURCED, "a claim no fact holds")):
        for m in pat.finditer(masked):
            problems.append(f"{label}: {m.group(0)}")
    for kind, pat in _BREAK_WORDS.items():
        if re.search(pat, masked, re.I) and p.get("break_type") != kind:
            problems.append(f"a break type not in its facts: {kind}")
    if re.search(r"\bbreak\b", masked, re.I) and not p.get("break_type"):
        problems.append("calls it a break of some kind with no sourced break type")
    for kind, pat in _BOTTOM_WORDS.items():
        if re.search(pat, masked, re.I) and p.get("bottom") != kind:
            problems.append(f"a bottom not in its facts: {kind}")
    if re.search(_OTHER_BOTTOMS, masked, re.I):
        problems.append("a bottom no fact holds")
    hand = p.get("hand")
    if re.search(r"\blefts?\b|\bleft-hand", masked, re.I) and hand not in ("left", "both"):
        problems.append("a left not in its facts")
    if re.search(r"\brights?\b|\bright-hand", masked, re.I) and hand not in ("right", "both"):
        problems.append("a right not in its facts")
    if re.search(r"\bexposed\b", masked, re.I) and p.get("exposure") != "exposed":
        problems.append("'exposed' not in its facts")
    if re.search(r"\bsheltered\b|\bprotected\b", masked, re.I) and p.get("exposure") != "sheltered":
        problems.append("'sheltered' not in its facts")
    said = {k for k, pat in _TIDE_WORDS.items() if re.search(pat, masked, re.I)}
    allowed = _TIDE_ALLOWED.get(p.get("tide_preference"), set())
    if said - allowed:
        problems.append(f"a tide not in its facts: {', '.join(sorted(said - allowed))}")
    if re.search(r"\b(?:cam|camera|webcam)s?\b", masked, re.I) and not p.get("cam"):
        problems.append("a cam not in its facts")
    if re.search(r"\bbuoys?\b", masked, re.I) and not p.get("buoy"):
        problems.append("a buoy not in its facts")
    if re.search(r"\btide (?:station|times)\b", masked, re.I) and not p.get("tide_station"):
        problems.append("a tide station not in its facts")
    return problems
