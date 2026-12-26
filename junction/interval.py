from dataclasses import dataclass
from math import isfinite

from .errors import require


@dataclass(frozen=True, slots=True)
class Span:
    """Closed interval. Time in seconds, distance in metres."""

    lo: float
    hi: float

    def __post_init__(self):
        require(isfinite(self.lo) and isfinite(self.hi) and self.lo <= self.hi,
                "interval", "Invalid interval")

    @classmethod
    def around(cls, value, radius):
        return cls(value - radius, value + radius)

    def __add__(self, other):
        return Span(self.lo + other.lo, self.hi + other.hi)

    def __sub__(self, other):
        return Span(self.lo - other.hi, self.hi - other.lo)

    def hull(self, other):
        return Span(min(self.lo, other.lo), max(self.hi, other.hi))

    def overlaps(self, other):
        return self.lo <= other.hi and other.lo <= self.hi

    def contains(self, other):
        return self.lo <= other.lo and other.hi <= self.hi

    def pair(self):
        return [self.lo, self.hi]


def crossing(before, after, first, last):
    """Envelope of linear zero crossings for two positions bracketing zero."""
    require(before.hi < 0 < after.lo, "entry", "Uncertain crossing endpoints")
    low = -before.hi / (after.hi - before.hi)
    high = -before.lo / (after.lo - before.lo)
    return Span(first.lo + low * (last.lo - first.lo),
                first.hi + high * (last.hi - first.hi))
