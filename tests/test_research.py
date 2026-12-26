from research.ambiguity import check_ambiguity
from research.scale import measure
from research.paired import paired


def test_independently_marked_dimensions():
    for row in measure():
        assert max(row["reference_errors_px"]) < 2
        for sample in row["positions"]:
            assert abs(sample["length_m"]-4)<.1
            assert sample["detected_m"][0]<=sample["manual_m"]<=sample["detected_m"][1]


def test_swapped_story():
    rows = check_ambiguity()
    assert len(rows)==8 and all(set(r["verdicts"])=={"unresolved"} for r in rows)


def test_cli_pair(tmp_path):
    assert paired(tmp_path)["frames"]==62
