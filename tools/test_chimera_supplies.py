"""Tests for the placement plan that need no game data."""
from collections import Counter

import numpy as np
import pytest

from chimera_supplies import (build, drops, placements, TEMPLATES,
                               RIFLE, PLASMA, PISTOL, KIT, FRAG, STICKY)


def test_requires_playtest_one():
    with pytest.raises(ValueError, match="Playtest 1"):
        build(b"wrong revision")


def test_pickup_mix_and_spacing():
    points = list(drops())
    assert len(points) == 26
    assert Counter(k for k, (_,y,_) in points if y < 0) == {
        RIFLE: 2, PLASMA: 2, PISTOL: 2, KIT: 2, FRAG: 4, STICKY: 4}
    assert Counter(k for k, (_,y,_) in points if y > 0) == {
        RIFLE: 2, PLASMA: 2, KIT: 2, FRAG: 2, STICKY: 2}
    for i, (kind, p) in enumerate(points):
        assert p[2] < -4
        assert TEMPLATES[kind][1] == (45 if kind == KIT else 30)
        for other, q in points[:i]:
            twin = kind in (FRAG, STICKY) and kind == other
            assert np.linalg.norm(p-q) >= (.3 if twin else 1.)


def test_longest_ends_mirror_each_other():
    hall = [(k,x,y,z) for k,x,y,z in placements() if y < 0]
    for kind,x,y,z in hall:
        assert any(other == kind and abs(x+a-273.56)<1e-6 and
                   abs(y+b+23.66)<1e-6 and z==h for other,a,b,h in hall)


def test_yard_has_two_recovery_levels_away_from_the_hill():
    kits = [point for kind,point in drops() if kind==KIT and point[1]>0]
    assert len(kits)==2
    assert abs(kits[0][2]-kits[1][2])>2
    assert all(np.linalg.norm(p[:2]-[139.5,4.5])>7 for p in kits)
