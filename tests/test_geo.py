from chicago_income_moe.geo import (
    Area,
    assign,
    contains,
    parse_multipolygon,
    read_areas,
    read_gazetteer,
)
from chicago_income_moe.io import rows_from_summary_file
from chicago_income_moe.method import BRACKETS

SQUARE_WITH_HOLE = (
    "MULTIPOLYGON (((0 0, 10 0, 10 10, 0 10, 0 0), (4 4, 6 4, 6 6, 4 6, 4 4)),"
    " ((20 20, 30 20, 30 30, 20 20)))"
)


def test_parse_multipolygon_keeps_rings_and_polygons() -> None:
    polys = parse_multipolygon(SQUARE_WITH_HOLE)
    assert len(polys) == 2 and len(polys[0]) == 2 and polys[0][0][1] == (10.0, 0.0)


def test_contains_respects_holes() -> None:
    polys = parse_multipolygon(SQUARE_WITH_HOLE)
    assert contains(polys, 2, 2)
    assert not contains(polys, 5, 5)
    assert contains(polys, 28, 25)
    assert not contains(polys, 15, 15)


def test_read_areas_from_city_csv() -> None:
    text = (
        'the_geom,AREA_NUMBE,COMMUNITY\n"MULTIPOLYGON (((0 0, 1 0, 1 1, 0 0)))",8,NEAR NORTH SIDE\n'
    )
    (a,) = read_areas(text)
    assert a.number == 8 and a.name == "Near North Side"


def test_gazetteer_tab_and_pipe() -> None:
    tab = (
        "USPS\tGEOID\tALAND\tINTPTLAT\tINTPTLONG   \n"
        "IL\t17031010100\t1\t42.02\t-87.67\nIL\t17043000100\t1\t41.9\t-88.0\n"
    )
    pipe = "USPS|GEOID|INTPTLAT|INTPTLONG\nIL|17031010100|42.02|-87.67\n"
    assert read_gazetteer(tab) == {"17031010100": (-87.67, 42.02)}
    assert read_gazetteer(pipe) == {"17031010100": (-87.67, 42.02)}


def test_assign_by_internal_point() -> None:
    area = Area(1, "A", parse_multipolygon(SQUARE_WITH_HOLE))
    got = assign({"t1": (2.0, 2.0), "t2": (5.0, 5.0), "t3": (50.0, 50.0)}, [area])
    assert list(got) == ["t1"]


def test_summary_file_rows_and_clamped_codes() -> None:
    cols = ["GEO_ID", "B19001_E001", "B19001_M001"]
    for s, _, _ in BRACKETS:
        cols += [f"B19001_E{s}", f"B19001_M{s}"]
    values = ["10", "5"] + ["1", "2"] * 15 + ["1", "-555555555"]
    lines = [
        "|".join(cols),
        "|".join(["1400000US17031010100", *values]),
        "|".join(["1400000US17043000100", *values]),
    ]
    tracts, clamped = rows_from_summary_file(lines)
    assert list(tracts) == ["17031010100"] and clamped == 1
    assert tracts["17031010100"].moes[-1] == 0.0 and tracts["17031010100"].counts[0] == 1.0
