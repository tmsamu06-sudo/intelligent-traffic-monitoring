from copy import deepcopy

import pytest

from tracker.compare_profiles import check_pair, match, screen


def test_pair_allows_preview_but_rejects_confounded_parameters():
    a = dict(
        source={},
        environment={},
        model={"sha256": "abc"},
        settings={"device": "cpu"},
        options={"show": True},
        tracker={"parameters": {"tracker_type": "bytetrack", "track_buffer": 30}},
    )
    b = deepcopy(a)
    b["options"]["show"] = False
    b["tracker"]["parameters"]["track_buffer"] = 60
    check_pair(a, b)
    b["tracker"]["parameters"]["match_thresh"] = 0.5
    with pytest.raises(ValueError, match="buffer"):
        check_pair(a, b)


def test_match_threshold_and_duplicate_boxes():
    box = (0, 0, 10, 10)
    assert match(box, {9: (0, 0, 5, 10)}) == 9
    assert match(box, {9: (10, 10, 20, 20)}) == "missing"
    assert match(box, {9: box, 10: box}) == "ambiguous"


@pytest.mark.parametrize(
    "end,expected", [(7, "same_id"), (8, "different_ids"), (None, "unresolved")]
)
def test_endpoint_ids_are_compared_within_v1(end, expected):
    case = dict(
        case_id="example", run_id="v0", last_frame=1, first_frame=5, old_id=1, new_id=2
    )
    box = (0, 0, 20, 20)
    old = {1: {1: box}, 5: {2: box}}
    new = {1: {7: box}, 2: {}, 3: {}, 4: {7: box}, 5: {end: box} if end else {}}
    result = screen(case, old, new)
    assert result["endpoint_result"] == expected
    assert result["v1_initial_gap"] == (2 if end == 7 else "")
