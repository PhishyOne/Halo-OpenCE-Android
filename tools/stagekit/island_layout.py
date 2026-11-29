"""Shared surveyed footprints: settlements, defensive earthworks and the buried depot."""

# Existing survey pads stay level; the landing formations keep their open center.
FORTS = [('hayfield', -2600, -920), ('east_field', 2850, 1000)]
DEPOT = (-2600, -920)

EARTHWORKS = []
for _, x, y in FORTS:
    # Two pillboxes, a dogleg trench, two ground exits and connecting passages.
    for dx in (-56, 42):
        EARTHWORKS.extend([
            ((x+dx,y+28,x+dx+10,y+36),-1.65,'concrete'),
            ((x+dx+3,y+36,x+dx+7,y+44),-1.65,'concrete'),
            ((x+dx+3,y+16,x+dx+7,y+28),-1.65,'concrete'),
        ])
    EARTHWORKS.extend([
        ((x-60,y+18,x-8,y+22),-1.65,'bank'),
        ((x-12,y+13,x-8,y+22),-1.65,'bank'),
        ((x-12,y+13,x+63,y+17),-1.65,'bank'),
    ])
x,y=DEPOT
EARTHWORKS.extend([
    ((x-18,y-62,x+18,y-50),-4.0,'concrete'),
    ((x-36,y-60,x-18,y-56),-4.0,'concrete'),
    ((x+18,y-60,x+36,y-56),-4.0,'concrete'),
    ((x-8,y-50,x+8,y-42),-4.0,'concrete'),
    ((x-2,y-42,x+2,y-26),-4.0,'concrete'),
])

# dx, dy, width, depth, height, wall, roof, contents. Doors open into the lanes.
VILLAGES = [
    ('hayfield_hamlet',-2600,-920,[
        (-49,-43,10,8,3.5,'brick','roof','house'),
        (-20,-46,12,9,3.5,'plaster','slate','house'),
        (18,-43,10,9,3.5,'plaster','roof','house'),
        (40,-44,12,10,4.5,'timber','slate','barn')]),
    ('south_farm',-1400,-475,[
        (-50,-37,10,9,3.5,'brick','roof','house'),
        (-16,-46,12,10,3.5,'plaster','slate','house'),
        (21,-37,10,9,3.5,'plaster','roof','house'),
        (-48,26,18,13,4.5,'timber','slate','barn'),
        (21,27,12,10,6.0,'plaster','roof','utility')]),
    ('east_farm',1350,460,[
        (-51,-39,12,10,3.5,'brick','roof','house'),
        (-17,-47,10,9,3.5,'plaster','slate','house'),
        (20,-39,12,9,3.5,'brick','roof','house'),
        (-50,26,18,13,4.5,'timber','slate','barn'),
        (21,27,11,10,3.5,'plaster','roof','house')]),
    ('forward_depot',2850,1000,[
        (-53,-43,20,14,5.5,'timber','slate','barn'),
        (-23,-43,12,9,3.5,'brick','slate','utility'),
        (3,-45,18,14,5.5,'timber','slate','barn'),
        (32,-43,20,14,5.5,'brick','slate','barn')]),
    ('south_grange',1800,-1950,[
        (-51,-41,12,10,3.5,'brick','roof','house'),
        (-17,-46,12,9,3.5,'plaster','roof','house'),
        (20,-41,12,10,3.5,'brick','slate','house'),
        (-49,27,18,13,4.5,'timber','slate','barn'),
        (21,27,12,10,3.5,'brick','slate','utility')]),
]
