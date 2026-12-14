"""geodata.repair_polygon: the one invalid GSHHG L1 polygon (a self-crossing ring at the Kennebec
mouth, Maine) made every ray-cast that reached it raise, so 78 East Coast spots kept fallback
windows. The loader now repairs invalid polygons with buffer(0)."""
from __future__ import annotations

import pytest
from shapely.geometry import Polygon

from pipeline.enrichment import geodata as G


def test_a_valid_polygon_is_returned_as_is():
    sq = Polygon([(0, 0), (1, 0), (1, 1), (0, 1)])
    assert G.repair_polygon(sq) is sq


def test_a_self_crossing_ring_is_repaired_to_valid_land():
    """A ring that doubles back on itself: the square (0,0)-(2,2) with a spike along y = 1 from
    x = 2 out to x = 3 and back. Its area is the square's, 4.0; it is invalid (the ring touches
    itself along the spike), and buffer(0) returns the square: valid, area 4.0."""
    ring = Polygon([(0, 0), (2, 0), (2, 1), (3, 1), (2, 1), (2, 2), (0, 2)])
    assert not ring.is_valid
    fixed = G.repair_polygon(ring)
    assert fixed is not ring and fixed.is_valid and fixed.geom_type == "Polygon"
    assert fixed.area == pytest.approx(4.0)


def test_a_polygon_buffer_cannot_repair_stops_the_load(monkeypatch):
    class Bad:
        is_valid = False

        def buffer(self, d):
            return Polygon()                                   # empty

        def representative_point(self):
            return "here"
    with pytest.raises(ValueError, match="did not repair"):
        G.repair_polygon(Bad())


@pytest.mark.skipif(not G.GSHHG_L1_SHP.exists(), reason="no GSHHG shapefile")
def test_the_loaded_land_has_no_invalid_polygon():
    land = G.load_land_index()
    assert all(p.is_valid for p in land.polygons)
