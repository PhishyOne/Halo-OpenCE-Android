"""Map surface budgets, seamless noise and complete deterministic mip chains."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent/'stagekit'))
import island_materials as materials
import orchard


def test_tile_noise_wraps():
    for cells in (2,4,12,32):
        for t in (0,.17,.51,.99,1):
            assert materials.noise(0,t,cells,99) == materials.noise(1,t,cells,99)
            assert materials.noise(t,0,cells,99) == materials.noise(t,1,cells,99)


def test_architecture_has_full_mips_and_shared_shade_detail():
    for name in ('brick','plaster','roof','slate','timber','concrete'):
        size,pixels=materials.texture(name,orchard.COLORS[name])
        n,shaded=materials.texture(name+'_shade',orchard.COLORS[name+'_shade'])
        assert n == size == 128
        assert len(pixels) == len(shaded) == sum(4**i for i in range(8))
        assert all(p >> 24 == 255 for p in pixels+shaded)
        assert len(set(pixels[:size*size])) > 40
        assert sum(p & 255 for p in shaded) < sum(p & 255 for p in pixels)
        assert materials.texture(name,orchard.COLORS[name]) == (size,pixels)


def test_afternoon_shade_uses_existing_faces_only():
    scene=orchard.Sector()
    scene.box('plaster',0,0,0,2,3,4)
    assert sum(map(len,scene.faces.values())) == 12
    assert set(scene.faces) == {'plaster','plaster_shade'}
    assert len(scene.solids) == 1


def test_visual_pass_preserves_map_capacity_and_routes():
    from island_visibility import partition
    scene=orchard.build()
    assert sum(map(len,scene.faces.values())) < 119958
    assert len(scene.solids) == 2718
    assert len(scene.tree_centers) == 1480
    assert min(t[3] for t in scene.tree_centers) >= 8
    assert max(t[3] for t in scene.tree_centers) <= 19
    assert len(scene.buildings) == 43
    assert len(scene.loot) == 240
    clusters,_,_,_=partition(scene.faces)
    assert len(clusters) == 64
    assert max(c[3] for c in clusters) <= 32768


if __name__ == '__main__':
    test_tile_noise_wraps()
    test_architecture_has_full_mips_and_shared_shade_detail()
    test_afternoon_shade_uses_existing_faces_only()
    test_visual_pass_preserves_map_capacity_and_routes()
    print('Island materials: 4 checks passed')
