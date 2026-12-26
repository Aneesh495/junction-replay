import numpy as np
import pytest

from junction.errors import JunctionError
from junction.geometry import Ground
from junction.interval import Span, crossing
from junction.scene import View


def test_generated_oblique_survey_has_fixed_precision():
    view = View(scale=1, angle=-.28, lens=.05)
    points = view.camera["control"]
    assert points[0] == [42.877382950, 83.177598788, -10, -5]
    assert all(round(n, 9) == n for point in points for n in point)
    assert Ground(view.camera).rms < .001


def test_crossing_bounds():
    t = crossing(Span(-2, -1), Span(1, 3), Span(0, 1), Span(4, 5))
    assert t.lo == 1 and t.hi == pytest.approx(11 / 3)


def test_rectangle_and_degenerate_survey():
    camera = dict(intrinsics=np.eye(3), distortion=[0]*5, size=[200, 100],
                  control=[[0, 0, 0, 0], [100, 0, 10, 0], [100, 90, 10, 9], [0, 90, 0, 9]],
                  pixel_error=1, survey_m=.02)
    ground = Ground(camera)
    lo, hi, inside = ground.locate([[50, 50]])
    assert inside and lo[0] == pytest.approx([4.88, 4.88])
    assert hi[0] == pytest.approx([5.12, 5.12])
    camera["control"] = [[i, i, i, i] for i in range(4)]
    with pytest.raises(JunctionError):
        Ground(camera)
