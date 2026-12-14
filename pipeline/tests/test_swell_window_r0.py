"""R0 (2026-12-14): land under SWELL_SMALL_ISLAND_KM2 (1 km2) whose nearest point is more than
SWELL_SMALL_ISLAND_MIN_KM (1 km) from the spot never blocks or shadows a ray; swell wraps round it.

Synthetic geometry on the equator, built with test_swell_window's helpers: the spot at (0, 0),
rays every SWELL_RAY_STEP_DEG (2 deg) from SWELL_LOCAL_COAST_EXCLUSION_KM (2 km) out.
"""
from __future__ import annotations

from shapely.geometry import Polygon

from pipeline.config import SWELL_SMALL_ISLAND_KM2, SWELL_SMALL_ISLAND_MIN_KM
from pipeline.tests.test_swell_window import KM_PER_DEG, _debug_cast, _debug_cast_partial, _open, _square


def _strip_east(x0_km, x1_km, width_km):
    """A strip along the equator from x0_km to x1_km east of the spot, width_km wide."""
    h = width_km / 2.0 / KM_PER_DEG
    return Polygon([(x0_km / KM_PER_DEG, -h), (x1_km / KM_PER_DEG, -h),
                    (x1_km / KM_PER_DEG, h), (x0_km / KM_PER_DEG, h)])


def test_the_thresholds():
    assert (SWELL_SMALL_ISLAND_KM2, SWELL_SMALL_ISLAND_MIN_KM) == (1.0, 1.0)


def test_a_rock_away_from_the_spot_no_longer_blocks():
    """A 0.08 km2 rock (Bodega Rock's size), centred 3 km due east: side 0.283 km, nearest point
    3 - 0.141 = 2.86 km out. Within SWELL_OWN_COAST_KM (5 km), so R1 used to wall bearing 90 as
    the spot's own coast; under R0 it is skipped, and with nothing else the whole circle is open."""
    rock = _square(0.08, 3.0)
    open_b, r = _open([rock])
    assert 90 in open_b and len(open_b) == 180, sorted(set(range(0, 360, 2)) - open_b)
    dr, _, hard, blocked = _debug_cast([rock])
    assert not hard and not blocked
    assert any(p.get("rule") == "small_island" for p in dr[90]["passed"])


def test_land_within_1_km_of_the_spot_still_blocks():
    """A 0.5 km2 strip from 0.5 to 3.0 km east, 0.2 km wide: under 1 km2, but its nearest point is
    0.5 km from the spot, so R0 leaves it to R1, which walls the rays it meets as the spot's own coast."""
    strip = _strip_east(0.5, 3.0, 0.2)
    assert abs(strip.area * KM_PER_DEG ** 2 - 0.5) < 1e-9
    open_b, _ = _open([strip])
    assert 90 not in open_b


def test_an_island_of_1_km2_or_more_still_blocks():
    """The same place, a 1.2 km2 island (side 1.095 km, nearest point 2.45 km): not small, so R1
    walls bearing 90 as before."""
    open_b, _ = _open([_square(1.2, 3.0)])
    assert 90 not in open_b


def test_a_small_island_far_out_casts_no_shadow():
    """A 0.9 km2 island 40 km out: R3 used to keep it as a partial hit for the shadow pass; R0 skips
    it before, so no bearing carries it."""
    dr, _chains, hard, blocked, partials = _debug_cast_partial([_square(0.9, 40.0)])
    assert not hard and not blocked and not partials
    assert dr[90]["result"] == "open"
