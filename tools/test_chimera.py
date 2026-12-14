"""Exercise the original extension without requiring a private map."""
import numpy as np
import pytest

from chimera import HIGH, LOW, MID, ROOF, Passage, build, gallery
from splice_bsp import AirTree


def test_wrong_source_cannot_be_patched():
    with pytest.raises(ValueError, match="Playtest 7"):
        build(b"unrelated cache")


@pytest.mark.parametrize('angle', [0, 1.1])
def test_yard_floors_ramps_and_bounds(angle):
    c, s = np.cos(angle), np.sin(angle)
    basis = np.array([[c,s,0],[-s,c,0],[0,0,1]])
    tree = AirTree.__new__(AirTree)
    tree.nodes = [[0,-1,-1]]
    tree.planes = [np.array([0.,0.,1.,-.5])]
    tree.leaf_count = 0
    gallery(tree, basis)
    tree.check()
    for x, y, z in [(131.,2.,HIGH), (147.,1.,LOW), (139.5,4.5,LOW),
                    (136.,1.,MID), (143.75,4.875,MID), (134.25,1.,(HIGH+MID)/2),
                    (138.25,1.,(LOW+MID)/2), (141.8,4.,LOW+.48)]:
        assert tree.point([x,y,z+.01] @ basis) != -1
        assert tree.point([x,y,z-.01] @ basis) == -1
        assert tree.point([x,y,ROOF+.01] @ basis) == -1
    for x,y in [(133.5,4.), (149.5,5.5), (127.99,3.), (150.01,3.),
                (131.,-.1), (131.,9.1)]:
        assert tree.point([x,y,HIGH+.1] @ basis) == -1


def test_canyon_ramp_has_continuous_headroom():
    bore = Passage(np.eye(3),130.2,131.8,9,20,HIGH,1.65,.695)
    planes = np.array(bore.planes)
    for y in np.linspace(9.01,19.99,20):
        floor = HIGH + .695*(y-9)
        for h,inside in [(-.01,False),(.01,True),(1.64,True),(1.66,False)]:
            xyz = [131.,y,floor+h]
            assert bool(np.all(planes[:,:3] @ xyz <= planes[:,3])) == inside
