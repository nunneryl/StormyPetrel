"""Apply Lukas's cam review (docs/cams/cam_decisions_2026-12-08.csv) to pipeline/data/cam_seed.json.

    python -m pipeline.apply_cam_decisions            # writes pipeline/data/cam_seed.json
    python -m pipeline.apply_cam_decisions --check    # exit 1 if the committed seed differs

Offline and deterministic: it reads three committed files and nothing else.
  docs/cams/cam_decisions_2026-12-08.csv  one line per cam: spot_slug, decision, url, was_url, note
  docs/cams/cams_audit_v2.csv             the audit (PR #412): each cam's owner and name
  pipeline/data/cam_seed.json             the cams before the review (for the kept cams' names)

THE DECISIONS
  remove  the cam comes off the spot (a spot left with none shows no cam block).
  keep    unchanged.
  fix     the old URL (was_url) is replaced by the new one.
  add     a new cam on the spot.
  backup  a backup cam on the spot.
Order on a spot (Lukas, 2026-12-08): a cam the spot already had, marked keep or fix, stays its
main cam; a spot with none has its first add as main; a spot with only backups (El Porto) shows its
first backup as main rather than no cam at all. Then the spot's other keep, fix and add lines in
list order, then its backups in list order. MAIN_CAM names the one exception (Ponce Inlet).
Two lines of one spot that carry the same stream keep one, the cam owner's page (SAME_STREAM).

DISPLAY: links only. No cam is embedded anywhere (no player, no still image, no iframe): every cam
links out to the page Lukas chose (attribution_url), credited to its owner, in a new tab.
The credit (attribution) is the audit's owner trimmed to a name, or, where the audit has no row for
the URL (50 of Lukas's own finds), the page's own site name or YouTube channel, read on 2026-12-08
and written into CREDIT below so the build stays offline.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DECISIONS = ROOT / "docs" / "cams" / "cam_decisions_2026-12-08.csv"
AUDIT = ROOT / "docs" / "cams" / "cams_audit_v2.csv"
SEED = ROOT / "pipeline" / "data" / "cam_seed.json"

DECISION_KINDS = ("remove", "keep", "fix", "add", "backup")
# A spot's main cam where Lukas named it himself, overriding the order rule: at Ponce Inlet the
# Progressive Sports page is main and the YouTube stream (his fix) comes next.
MAIN_CAM = {"ponce-inlet": "https://progressivesports.com/pages/ponce-inlet-surf-cam"}
# One owner spelled two ways in the audit: credited one way.
SAME_OWNER = {"explore.org": "Explore.org"}

# The credit for URLs the audit has no row for, and for audit owners whose text is not a name.
# Read from each page's site name or title, or the YouTube channel (oEmbed author), 2026-12-08.
CREDIT = {
    "https://www.hoteldel.com/live-webcam/": "Hotel del Coronado",
    "https://www.delmar.ca.us/767/Beach-Surf-Cameras": "City of Del Mar",
    "https://samschowderhouse.com/samcams/": "Sam's Chowder House",
    "https://www.webcamtaxi.com/en/usa/california/pacifica-sharp-park-beach.html": "Webcam Taxi",
    "https://www.surfoutlook.com/surfcam/santacruz/steamer-lane": "Surf Outlook",
    "https://www.visitdebeaches.com/webcams/live-boardwalk-cam-atlantic-sands-hotel-in-rehoboth-beach/": "Visit Delaware Beaches",
    "https://www.beachclubs.com/cocoa-beach-surf-cam": "Las Olas Beach Clubs",
    "https://www.visitspacecoast.com/cocoa-beach-best-western-surf-cam/": "Visit Space Coast",
    "https://www.youtube.com/watch?v=3hwTkO_5KXo": "Volusia Beaches",
    "https://www.miamiandbeaches.com/plan-your-trip/miami-webcams?wc=10": "Greater Miami & Miami Beach",
    "https://www.miamiandbeaches.com/plan-your-trip/miami-webcams?wc=13": "Greater Miami & Miami Beach",
    "https://explore.org/livecams/hawaii/hawaii-waimea-bay-cam": "Explore.org",
    "https://oceancitylive.com/ocean-city-webcams/beach-boardwalk-fun-cam/": "Ocean City Live",
    "https://thewedgeoc.com/webcams/": "The Wedge Bar",
    "https://www.pvinn.com/beach-cam": "Pleasant View Inn",
    "https://www.warmwinds.com/surf-cam": "Warm Winds",
    "https://southpadresurfcompany.com/south-padre-surf-cam": "South Padre Surf Company",
    "https://www.portaransas.org/plan/webcam/": "Port Aransas Chamber",
    "https://webcoos.org/cameras/crescent_city": "WebCOOS",
    "https://www.danapoint.org/City-Government/Strands-Surf-Cam": "City of Dana Point",
    "https://www.montereybaykayaks.com/monterey-beach-cam.html": "Monterey Bay Kayaks",
    "https://www.themilo.com/beach-camera.htm": "The Milo Santa Barbara",
    "https://scripps.ucsd.edu/piercam": "Scripps Institution of Oceanography",
    "https://surfguru.com/cocoa-beach-pier-south-surf-cam-and-report/": "SurfGuru",
    "https://www.livebeaches.com/webcams/dania-beach-pier-live-cam/": "Live Beaches",
    "https://delraybeachcam.com/": "DelrayBeachCam.com",
    "https://www.destinchamber.com/destin-beach-web-cams/": "Destin Chamber",
    "https://www.ptztv.live/fort-lauderdale-beach-cam-1/": "PTZtv",
    "https://visitstlucie.com/fort-pierce-inlet-webcam-surf/": "Visit St. Lucie",
    "https://hillsborolighthouse.org/south-cam/": "Hillsboro Lighthouse Preservation Society",
    "https://www.ventusky.com/webcam-760226188": "Ventusky",
    "https://progressivesports.com/pages/ponce-inlet-surf-cam": "Sandy Point Progressive Sports",
    "https://www.seaclubv.com/beach-cam": "Sea Club V",
    "https://www.beachhousedining.com/live-beach-cam": "Beach House Waterfront Restaurant",
    "https://www.scarboroughbeachstatepark.com/live-surf-cam": "Scarborough Beach",
    "https://www.oceanhousesurf.com/surf-cam": "Ocean House Surf",
    "https://njbeachcams.com/northern-new-jersey/deal-live-cam/": "NJ Beach Cams",
    "https://attheshore.com/camera/hotel-icona-beach-looking-north": "AtTheShore",
    "https://www.coastlinerealty.com/area-info/web-cams": "Coastline Realty",
    "https://attheshore.com/city/Margate/NJ": "AtTheShore",
    "https://coastalcameranetwork.com/webcams/sea-girt-beach-patrol/webcam-north.php": "Coastal Camera Network",
    "https://coastalcameranetwork.com/webcams/sea-girt-beach-patrol/webcam-south.php": "Coastal Camera Network",
    "https://exit82.com/beach-cam/": "Seaside Heights Tourism",
    "https://stoneharbornj.org/general-info/95th-street-beach-cam/": "Borough of Stone Harbor",
    "https://nysea.com/live-cam/rockaway-ny/": "NYSEA",
    "https://thesurfersview.com/live-cams/north-carolina/holden-beach-cam-and-surf-report/": "The Surfers View",
    "http://ossiessurfshop.com/pages/agate-beach-surf-cam": "Ossie's Surf Shop",
    "https://www.thebreakhotel.com/#1090855367": "The Break Hotel",
    "https://camstreamer.com/live/stream/32490-surf-station-pier-cam": "Surf Station",
    # audit owners whose text is not a name
    "https://www.ipcamlive.com/573b679f95383": "IPCamLive",
    "https://apboardwalk.click2stream.com/": "Angelcam",
    "https://v.angelcam.com/iframe?v=27l3ed9jyx&autoplay=1": "Angelcam",
    "https://www.luvinlife.me/Beach_Cam.html": "Luvin Life",
    "https://hamptonbeach.org/beach-cam/": "Hampton Beach",
    "https://www.youtube.com/watch?v=XrYV0wKDCMo": "Carolina Webcam Streaming",
}

# Two lines of one spot that carry the same stream: the line dropped, and why. Found 2026-12-08 by
# reading each page's embedded player IDs; the audit names the POA as the cam's owner.
SAME_STREAM = {
    ("stone-harbor", "https://stoneharbornj.org/general-info/95th-street-beach-cam/"):
        "the same two IPCamLive streams (62f7d54b850ef, 62fe39146c821) as the Stone Harbor "
        "Property Owners Association's page, the cam owner's own",
}

PROVIDERS = (("youtube.com", "youtube"), ("youtu.be", "youtube"), ("surfchex.com", "surfchex"),
             ("explore.org", "explore"), ("hdontap.com", "hdontap"), ("nysea.com", "nysea"))


def norm(url: str) -> str:
    """A URL compared loosely: no scheme, no www, no trailing slash, lower case."""
    u = url.strip().lower()
    u = re.sub(r"^https?://", "", u)
    u = re.sub(r"^www\.", "", u)
    return u.rstrip("/")


def provider_for(url: str) -> str:
    host = urlparse(url).netloc.lower()
    for dom, p in PROVIDERS:
        if host == dom or host.endswith("." + dom):
            return p
    return "webcam"


def clean_owner(owner: str | None) -> str | None:
    """The audit's owner text trimmed to a name: the part before ' (', ' via ', ' / ', ' with ',
    ' for ' or ', '."""
    if not owner or not owner.strip():
        return None
    s = re.split(r" \(| via | / |, hosted| with | for |, ", owner.strip())[0].strip()
    return None if s.lower() in ("unknown", "") else s


def load_decisions(path=DECISIONS) -> list[dict]:
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    for r in rows:
        if r["decision"] not in DECISION_KINDS:
            raise ValueError(f"unknown decision {r['decision']!r} for {r['spot_slug']}")
    return rows


def audit_index(path=AUDIT) -> dict:
    """{(spot slug or '*', normalised URL): (audit row, the column it is in)}: a row's own url
    first, then its suggested_fix and backup_url (alternate pages for the same cam, which name its
    owner); a spot's own rows first."""
    out: dict = {}
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    for col in ("url", "suggested_fix", "backup_url"):
        for a in rows:
            if a[col]:
                out.setdefault((a["spot_slug"], norm(a[col])), (a, col))
                out.setdefault(("*", norm(a[col])), (a, col))
    return out


def _audit_row(index, slug, url):
    """(audit row, column) for *url* on *slug*, else on any spot; (None, None) when absent."""
    return index.get((slug, norm(url))) or index.get(("*", norm(url))) or (None, None)


def build(decisions: list[dict], audit: dict, old_seed: list[dict]) -> list[dict]:
    """The new seed entries, spot by spot (spots in first-mention order), each spot's cams in
    display order: main, the others, then the backups."""
    old_name = {}
    for e in old_seed:
        for u in (e.get("attribution_url"), e.get("iframe_url")):
            if u:
                old_name[(e["spot_slug"], norm(u))] = e["cam_name"]
    lines = defaultdict(list)
    order = []
    for d in decisions:
        if d["spot_slug"] not in lines:
            order.append(d["spot_slug"])
        lines[d["spot_slug"]].append(d)
    out = []
    for slug in order:
        kept = [d for d in lines[slug] if d["decision"] in ("keep", "fix", "add", "backup")
                and (slug, d["url"]) not in SAME_STREAM]
        if not kept:
            continue
        had = [d for d in kept if d["decision"] in ("keep", "fix")]
        adds = [d for d in kept if d["decision"] == "add"]
        regular = [d for d in kept if d["decision"] != "backup"]
        backups = [d for d in kept if d["decision"] == "backup"]
        named = [d for d in kept if norm(d["url"]) == norm(MAIN_CAM.get(slug, ""))]
        main = (named or had or adds or [None])[0]
        seq = ([main] if main else []) + [d for d in regular if d is not main] + backups
        seen_urls, names = set(), set()
        for pos, d in enumerate(seq):
            if norm(d["url"]) in seen_urls:
                continue
            seen_urls.add(norm(d["url"]))
            a, _col = _audit_row(audit, slug, d["url"])
            provider = provider_for(d["url"])
            credit = CREDIT.get(d["url"]) or clean_owner(a and a["owner"])
            credit = SAME_OWNER.get(credit, credit)
            if not credit:
                raise ValueError(f"no credit for {slug} {d['url']}")
            name = (old_name.get((slug, norm(d["url"]))) if d["decision"] == "keep" else None) \
                or (a and a["cam_name"].strip()) or f"{credit} cam"
            base, k = name, 2
            while name in names:
                name, k = f"{base} ({k})", k + 1
            names.add(name)
            entry = {"spot_slug": slug, "cam_name": name, "provider": provider,
                     "display_mode": "link",
                     "attribution": credit, "attribution_url": d["url"],
                     "role": "main" if pos == 0 else ("backup" if d["decision"] == "backup" else "more"),
                     "decision": d["decision"]}
            if d.get("note"):
                entry["note"] = d["note"]
            out.append(entry)
    return out


def render(entries: list[dict]) -> str:
    doc = {"_comment": (
        "Built by pipeline/apply_cam_decisions.py from docs/cams/cam_decisions_2026-12-08.csv "
        "(Lukas's review) and docs/cams/cams_audit_v2.csv. Do not hand-edit: rerun the script. "
        "Each spot's cams are in display order (role main, then more, then backup); "
        "pipeline/seed_cams.py --replace loads them in this order."),
        "cams": entries}
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="exit 1 if the committed seed differs")
    a = ap.parse_args(argv)
    old = json.loads(SEED.read_text(encoding="utf-8"))
    old_cams = old["cams"] if isinstance(old, dict) else old
    text = render(build(load_decisions(), audit_index(), old_cams))
    if a.check:
        same = SEED.read_text(encoding="utf-8") == text
        print("cam_seed.json is up to date" if same else "cam_seed.json differs: rerun the script")
        return 0 if same else 1
    SEED.write_text(text, encoding="utf-8")
    n = json.loads(text)["cams"]
    print(f"wrote {len(n)} cams on {len({e['spot_slug'] for e in n})} spots to {SEED}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
