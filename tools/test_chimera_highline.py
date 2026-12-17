"""Exercise the Highline layout without shipping an owner's cache."""
import numpy as np
import pytest

from chimera import district
from chimera_highline import GATES, ROUTES, SKY, STARTS, SUPPLIES, X, Y, build, grade
from splice_bsp import AirTree


def test_input_guard():
    with pytest.raises(ValueError,match='Playtest 2'):
        build(b'invalid')


@pytest.mark.parametrize('angle',[0.,.96])
def test_ridge_access_and_supplies(angle):
    c,s=np.cos(angle),np.sin(angle)
    A=np.array([[c,s,0],[-s,c,0],[0,0,1]])
    tree=AirTree.__new__(AirTree)
    tree.leaf_count=0
    tree.nodes=[[0,-1,-1]]
    tree.planes=[np.array([0.,0.,1.,-.5])]
    doors={(x,34,-1):height for x,_,_,_,_,height in GATES}
    district(tree,A,X,Y,SKY,grade,doors,2)
    tree.check()
    points=STARTS+[item[1:] for item in SUPPLIES]
    for name,route in ROUTES.items():
        for p,q in zip(route,route[1:]):
            points.extend(t for t in np.linspace(p,q,50) if t[1]>34.001)
    for x,y,z in points:
        assert tree.point([x,y,z-.01]@A)==-1
        for dz in (.01,.7):
            assert tree.point([x,y,z+dz]@A)!=-1
    for x,y in [(88.9,50),(179.1,50),(96,33.9),(120,67.1)]:
        assert tree.point([x,y,15]@A)==-1


def test_exits_have_matching_width_and_height():
    for lo,hi,_,_,z,_ in GATES:
        assert X[X.index(lo)+1]==hi
        h,dx,dy=grade(lo,Y[0])
        assert (h,dx)==(z,0)
        assert abs(dy)<.7


def test_crew_clearance_and_amber_crest():
    # Original pass squeezed a drifting Warthog against the entrance.
    for lo,hi,_,_,_,height in GATES:
        assert hi-lo >= 5.5 and height >= 4.5
    # The old crest at y=37 grounded the hull between the axles.
    lo = GATES[1][0]
    for y in Y:
        if y <= 46:
            assert grade(lo,y) == (4.25,0,0)


def test_quarry_split_is_decided_once():
    from chimera_highline import single_gate_split
    # Equivalent planes with distinct ids. Each side originally touches
    # solid at exactly the split, including one reversed normal.
    tree=AirTree.__new__(AirTree)
    plane=np.array([0.,1.,0.,34.])
    tree.planes=[plane,plane.copy(),-plane,np.array([0.,0.,1.,2.])]
    tree.nodes=[[0,1,2],[1,-2,-1],[2,3,-1],[3,-1,-3]]
    before=[tree.point([0,y,z]) for y in (33,35) for z in (1,3)]
    single_gate_split(tree,0)
    assert tree.nodes==[[0,-2,1],[3,-1,-3]]
    assert before==[tree.point([0,y,z]) for y in (33,35) for z in (1,3)]
