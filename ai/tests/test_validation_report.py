"""Check the published tables without requiring the local dataset or a GPU."""

import csv
from collections import Counter
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "documentation"


def read(name):
    with (DOC / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def test_validation_totals():
    rows = read("validation_results.csv")
    samu = read("samu_v0_v1_results.csv")
    other = read("bytetrack_v0_v1_results.csv")
    assert len(rows) == len({r["sequence"] for r in rows}) == 10
    assert len(samu) == 5 and len(other) == 10
    for r in rows:
        seq = r["sequence"]
        for v in ("v0", "v1"):
            if r["owner"] == "Samu":
                (src,) = [s for s in samu if s["sequence"] == seq]
                keys = [v + "_" + k for k in ("ids", "observations", "empty")]
            else:
                assert r["owner"] == "Bendegúz"
                (src,) = [
                    s
                    for s in other
                    if s["sequence"] == seq and s["version"] == v.upper()
                ]
                keys = ["distinct_ids", "observations", "empty_frames"]
            assert r["frames"] == src["frames"]
            for key, field in zip(keys, ("ids", "observations", "empty"), strict=True):
                assert r[v + "_" + field] == src[key]
    keys = (
        "frames",
        "v0_ids",
        "v1_ids",
        "v0_observations",
        "v1_observations",
        "v0_empty",
        "v1_empty",
    )
    assert [sum(int(r[k]) for r in rows) for k in keys] == [
        11060,
        1447,
        1432,
        85799,
        85833,
        265,
        265,
    ]


def test_published_cases():
    cases = read("samu_v0_v1_cases.csv")
    assert Counter(r["endpoint_result"] for r in cases) == {
        "same_id": 1,
        "different_ids": 22,
        "unresolved": 19,
    }
    (case,) = [r for r in cases if r["case_id"] == "S41"]
    assert case["v1_id_a"] == case["v1_id_b"] == "134"
    assert case["v1_next_frame"] == "1549"
    assert case["v1_initial_gap"] == "41"
