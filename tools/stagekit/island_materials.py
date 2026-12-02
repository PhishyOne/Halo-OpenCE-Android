"""Original repeatable colour textures with full mip chains; no external resources."""
import math
import random
from island_ground import elevation
COLORS=dict(leaf_dark=0x435e35,meadow_0=0x637348,meadow_1=0x70834b,meadow_2=0x7b8f51,
            meadow_3=0x8b925b,meadow_4=0x687e45,meadow_5=0x979565,
            grass_0=0x819a4d,grass_1=0x8f9c55,grass_2=0x6e893d,grass_3=0xa2a264,
            shrub=0x59763c,shrub_dark=0x354f2e)

# Static afternoon shade for architecture. It costs no extra triangles or
# per-frame lights, and keeps opposing walls distinguishable in the unlit BSP.
SHADED = {'plaster','brick','timber','concrete','roof','slate','steel','trim'}


def shaded_rgb(rgb):
    return sum(round(((rgb >> shift) & 255)*scale) << shift
               for shift,scale in ((16,.66),(8,.71),(0,.79)))


def noise(x, y, cells, seed):
    """Periodic value noise. Shared edge samples keep every mip tile seamless."""
    x *= cells
    y *= cells
    ix, iy = math.floor(x), math.floor(y)
    u, v = x-ix, y-iy
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    def sample(a, b):
        n = ((a % cells)*73856093 ^ (b % cells)*19349663 ^ seed) & 0xffffffff
        n = ((n ^ (n >> 13))*1274126177) & 0xffffffff
        return ((n ^ (n >> 16)) & 65535)/32767.5-1
    a, b = sample(ix, iy), sample(ix+1, iy)
    c, d = sample(ix, iy+1), sample(ix+1, iy+1)
    return (a+(b-a)*u)*(1-v)+(c+(d-c)*u)*v


def surface(name, base, x, y, size, seed):
    """Metre-scale joints, weathering and grain instead of uniform speckle."""
    u, v = x/size, y/size
    fine = noise(u, v, 32, seed)
    wear = noise(u, v, 4, seed+17)
    grain = noise(u, v, 12, seed+41)
    color = base
    value = fine*5 + wear*9 + grain*5
    if name == 'meadow':
        X, Y = -4000+8000*u, -4000+8000*v
        height = elevation(X, Y)
        slope = math.hypot(elevation(X+8, Y)-elevation(X-8, Y),
                           elevation(X, Y+8)-elevation(X, Y-8))/16
        dry = max(0, min(1, .38+wear*.7+height/280))
        rock = max(0, min(.65, (slope-.12)*2.8))
        color = tuple(a+(b-a)*dry for a,b in zip((78,111,53),(146,142,89)))
        color = tuple(a+(b-a)*rock for a,b in zip(color,(126,123,105)))
        # The same surveyed relief drives both the ground and its baked sun.
        nx = -(elevation(X+8,Y)-elevation(X-8,Y))/16
        ny = -(elevation(X,Y+8)-elevation(X,Y-8))/16
        sun = (nx*.5-ny*.35+.79)/math.sqrt(nx*nx+ny*ny+1)
        color = tuple(c*(.70+.30*max(0,sun)) for c in color)
        value = grain*5 + fine*2
    elif name == 'brick':
        row = math.floor(v*12)
        bx, by = (u*6 + .5*(row % 2)) % 1, (v*12) % 1
        if min(bx,1-bx) < .035 or min(by,1-by) < .075:
            color, value = (98,93,80), fine*6
        else:
            value += 8*math.sin(math.floor(u*6+.5*(row % 2))*13+row*7)
            value += 10 if bx < .10 or by > .90 else -9 if by < .17 else 0
    elif name in ('timber','plank','floorboard','bark'):
        count = 7 if name == 'bark' else 5
        board = (u*count) % 1
        value += math.sin(u*math.tau*48 + .7*math.sin(v*math.tau*3))*6
        value += 6*noise(u, v, 64, seed+9)
        value += math.sin(math.floor(u*count)*7)*9
        if min(board,1-board) < .035:
            value -= 38
        if name != 'bark' and (v+.17*math.floor(u*count)) % .5 < .008:
            value -= 25
    elif name in ('roof','slate'):
        row = math.floor(v*10)
        bx, by = (u*8+.5*(row % 2)) % 1, (v*10) % 1
        value += 8*math.sin(row*11+math.floor(u*8+.5*(row % 2))*19)
        value += 11*by
        if by < .10 or min(bx,1-bx) < .045:
            value -= 32
    elif name in ('concrete','plaster'):
        value += noise(u,v,2,seed+8)*13
        if grain < -.43:
            value -= 14
        if name == 'concrete' and (u < .008 or v < .008):
            value -= 17
    elif name in ('road','lane','bank','silt','field'):
        value += fine*8 + wear*8
        if name == 'road' and abs(math.sin(u*math.tau*3 + math.sin(v*math.tau)*2)) < .035:
            value -= 16
        if name == 'field':
            value += math.sin(u*math.tau*20)*6
    elif name.startswith('leaf') or name in ('crown','pine','needle','shrub','shrub_dark'):
        # Clumps have dark gaps and small sunlit tips, with no alpha overdraw.
        value = wear*12 + grain*21 + fine*9
    elif name.startswith('grass'):
        value += math.sin(u*math.tau*14+v*math.tau*3)*13
    return tuple(max(0,min(255,round(c+value))) for c in color)

def texture(name,rgb):
    # Shade variants share their base material's joints, grain and mip size.
    name = name.removesuffix('_shade')
    terrain=name.startswith('meadow') or name in ('field','silt','bank','road','lane')
    leaf=name.startswith('leaf') or name in ('leaf','crown','pine','needle','shrub','shrub_dark')
    textured=terrain or leaf or name.startswith('grass') or name in ('bark','timber','brick','plaster','slate','concrete','roof','floorboard','plank')
    architecture = name in ('timber','brick','plaster','slate','concrete','roof','floorboard','plank','bark')
    size=256 if name=='meadow' else 128 if terrain or architecture else 64 if textured else 1
    seed=95317+sum((i+1)*ord(c) for i,c in enumerate(name))
    rng=random.Random(seed)
    base=((rgb>>16)&255,(rgb>>8)&255,rgb&255);pixels=[]
    for y in range(size):
        for x in range(size):
            pixels.append(surface(name,base,x,y,size,seed) if textured else base)
    if terrain and name!='meadow':
        # Interleaved blades and occasional pale stones remain visible close to the player.
        for i in range(1200):
            x,y=rng.randrange(size),rng.randrange(size);delta=rng.choice((-32,-20,24,35))
            for k in range(rng.randrange(2,7)):
                at=((y+k)%size)*size+(x+k//3)%size
                pixels[at]=tuple(max(0,min(255,c+delta)) for c in base)
    result=[];n=size
    while True:
        result.extend(0xff000000 | r<<16 | g<<8 | b for r,g,b in pixels)
        if n==1:break
        pixels=[tuple(sum(pixels[(y+dy)*n+x+dx][c] for dy in (0,1) for dx in (0,1))//4 for c in range(3)) for y in range(0,n,2) for x in range(0,n,2)]
        n//=2
    return size,result
