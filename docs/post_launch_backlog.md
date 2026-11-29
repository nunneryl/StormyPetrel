# Post-launch backlog

Work agreed to wait until after launch. Each item names where its detail lives. Nothing here
changes what visitors see today; it is accuracy and housekeeping.

## NWPS direction trust labels (#192)

The trust job (reverify-trust-accumulate, issue #192) compares the nearshore model's swell
direction with each zone's buoy and settles a zone as PASS or FAIL. A PASS tag
(`trust_by_zone` in `scripts/nwps_okx_assignments.json`) only changes one stored label,
`nwps_direction_status`, from "pending" to "verified". No page reads that label, and the
ratings use WW3's swell direction, not the nearshore model's, so tagging changes no stars,
heights or copy.

To do, in one PR:

1. **Tag the 8 newly passing zones:** pqr/46278 (Oregon, 10 spots), crp/42092 (Texas, 6),
   jax/41112 and jax/41117 (northeast Florida, 4 and 9), mlb/41113 (Space Coast, 8),
   mhx/44056, mhx/44086 and mhx/44095 (Outer Banks, 7, 4 and 5). akq/44099 and phi/44091
   passed too and are already tagged.
2. **Move okx/44025 (Long Island, 30 spots), phi/44065 (north New Jersey, 14) and box/44097
   (Rhode Island, 27) from PASS to pending.** They were tagged earlier and have since settled
   FAIL. Add each to `buoy_reference.pending[]` in the same change: a zone that is neither
   PASS nor pending is HELD by `apply_nwps_assignments`, which would take its spots off NWPS
   height altogether.
3. **Preview:** `apply_nwps_assignments` dry run, then a star preview showing no rating
   changes (only `nwps_direction_status` should differ), before `--apply`.

Decided 2026-11-29: after launch.

## NWPS sample points

- **New Jersey whole-coast sample-point review.** The unmoved New Jersey points read 0.53 to
  0.76 of NWPS at buoys 44091 and 44065, so Long Beach Township's new cell reads 1.26 of them
  while 0.84 of its buoy. Detail: the `_comment` in `pipeline/data/nwps_node_overrides.json`
  and `docs/face_validation/run-83/README.md`.
- **South Carolina and Georgia whole-coast review.** Dewees Island, Fripp Island, Hunting
  Island, Berts Bar, Isle of Palms and Windjammer were held from the 2026-11-23 review: their
  10 m cells, 6 to 11 km out, read 1.7 to 2.0 of neighbours whose own cells are close in and
  low. Detail: the same `_comment`.
- **Surfers Beach Aguadilla**, held from node-preview run 83: its own point already read 1.07
  of buoy 41121. Detail: `docs/face_validation/run-83/README.md`.

## Spot descriptions

- **Best months, around April 2027**, once the forecast archive covers a full year (it starts
  in April 2026, so no northern-winter month can rank yet). Run sw1-raycast mode
  `best-months`, commit `pipeline/data/spot_best_months.json`, and add the sentence as a new
  template version. Detail: `pipeline/best_months.py` and the `pipeline/descriptions.py`
  docstring.
