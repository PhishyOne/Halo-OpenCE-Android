"""Bake the Android map from the same metre coordinates and faces used by the compiled island."""
import json
from pathlib import Path

from PIL import Image, ImageDraw

from island_ground import HALF, UNIT, elevation
from orchard import OUTPOSTS, build

DEST = Path(__file__).resolve().parents[2] / 'port/android/app/src/main/assets/royale'
TILES = [('island', (-HALF, -HALF, HALF, HALF), 640), ('millworks', (-340, -165, 1410, 535), 1400)]
LAND, FIELD, WATER, ROAD, LANE, ROOF, TREES = ('#394634', '#6a6847', '#406d7a', '#c4b588', '#8f8767', '#a3846c', '#213e32')


def bake(folder, style='legacy'):
    folder.mkdir(parents=True, exist_ok=True)
    if style == 'halo':
        from island_frontier import build as frontier_build, BOUNDS, structures
        sector=frontier_build()
    else:
        sector = build()
    tiles = []
    for name, (west, south, east, north), width in TILES:
        scale = width / (east - west)
        image = Image.new('RGB', (width, round((north - south) * scale)), LAND)
        draw = ImageDraw.Draw(image)

        def point(x, y):
            return (round((x - west) * scale), round((north - y) * scale))

        if name == 'island':
            # Four elevation bands keep the island's ridgelines legible on a phone.
            for py in range(0,image.height,4):
                for px in range(0,image.width,4):
                    height = elevation(west+(px+2)/scale,north-(py+2)/scale)
                    color = ('#394634','#46513b','#576047','#656b50')[min(3,int(height/36))]
                    draw.rectangle((px,py,px+3,py+3), fill=color)
        for material, color in [('field', FIELD), ('water', WATER), ('lane', LANE), ('road', ROAD)]:
            for tri in sector.faces[material]:
                draw.polygon([point(x, y) for x, y, _ in tri], color)
        for x, y, _, w, d, h in sector.solids:
            if w == .52 and d == .52 and h >= 4:  # tree trunk collision boxes
                px, py = point(x + w/2, y + d/2)
                r = max(1, round(2.5 * scale))
                draw.ellipse((px-r, py-r, px+r, py+r), TREES)
        for x, y, w, d in sector.buildings + sector.defenses:
            draw.rectangle([point(x, y+d), point(x+w, y)], ROOF)
        if style == 'halo':
            for _,x,y,_,_ in sector.forest:
                px,py=point(x,y);r=max(1,round(5*scale));draw.ellipse((px-r,py-r,px+r,py+r),TREES)
            for item in sector.native_scenery:
                if '\\trees\\' in item['tag']:
                    x,y,_=item['position_m'];px,py=point(x,y)
                    r=max(1,round(4*scale));draw.ellipse((px-r,py-r,px+r,py+r),TREES)
            for kind,x,y,_,_ in structures():
                a,b,c,d=BOUNDS[kind]
                color='#65a1af' if kind in ('beam','forerunner_base') else '#9b83c2' if kind=='covenant_base' else '#a6b5ae'
                draw.rectangle([point(x+a,y+d),point(x+c,y+b)],color)
        image.convert('P', palette=Image.Palette.ADAPTIVE, colors=16).save(folder / ('highlands_' + name + '.png'), optimize=True)
        tiles.append([name, west, south, east, north])
    landmarks = [('East Millworks', 485, -35), ('Orchard Crossing', -12, 15),
                 *((name.replace('_', ' ').title(), x, y) for name, x, y, _ in OUTPOSTS),
                 ('Bridge', 365, 0), ('Shelter', 598, 58)]
    if style == 'halo':
        landmarks=[('Relay Outpost',0,0),('UNSC Logistics',650,0),('West Sentinel',-2600,-920),
                   ('Covenant Station',-1400,-475),('Eastern Ruins',1350,460),
                   ('Forward Base',2850,1000),('North Station',-750,2450),
                   ('Southern Ruins',1800,-1950),('Bridge',365,0)]
    (folder / 'atlas.json').write_text(json.dumps(dict(metresPerUnit=UNIT, tiles=tiles, landmarks=landmarks),
                                                separators=(',', ':')) + '\n')


if __name__ == '__main__':
    bake(DEST)
    bake(DEST/'frontier_v7',style='halo')
