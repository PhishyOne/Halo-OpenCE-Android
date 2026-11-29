"""Original repeatable colour textures with full mip chains; no external resources."""
import math
import random
COLORS=dict(leaf_dark=0x435e35,meadow_0=0x637348,meadow_1=0x70834b,meadow_2=0x7b8f51,
            meadow_3=0x8b925b,meadow_4=0x687e45,meadow_5=0x979565,
            grass_0=0x819a4d,grass_1=0x8f9c55,grass_2=0x6e893d,grass_3=0xa2a264,
            shrub=0x59763c,shrub_dark=0x354f2e)

def texture(name,rgb):
    terrain=name.startswith('meadow') or name in ('field','silt','bank','road','lane')
    leaf=name.startswith('leaf') or name in ('leaf','crown','pine','needle','shrub','shrub_dark')
    textured=terrain or leaf or name.startswith('grass') or name in ('bark','timber','brick','plaster','slate','concrete','roof','floorboard','plank')
    size=256 if name=='meadow' else 128 if terrain else 32 if textured else 1
    rng=random.Random(95317+sum((i+1)*ord(c) for i,c in enumerate(name)))
    base=((rgb>>16)&255,(rgb>>8)&255,rgb&255);pixels=[]
    for y in range(size):
        for x in range(size):
            noise=rng.uniform(-18,18) if textured else 0
            broad=12*math.sin(math.tau*x/max(size,1))*math.sin(math.tau*(y+x*.3)/max(size,1)) if textured else 0
            if name=='meadow':
                X=-4000+8000*x/size;Y=-4000+8000*y/size
                variation=math.sin(X/510)+.6*math.cos(Y/620)+.4*math.sin((X+Y)/290)
                soil=max(0,min(1,(variation+.5)*.35));base=(round(99+soil*26),round(121+soil*17),round(65+soil*13))
                noise*=.15;broad*=.25
            if terrain:noise+=rng.choice((-12,0,0,0,12))
            if leaf:noise+=14*math.sin(x*1.7+y*2.9)
            if name in ('bark','timber','plank','floorboard'):noise+=18*math.sin(x*.8+math.sin(y*.15))
            if name=='brick' and (y%8==0 or (x+(y//8%2)*8)%16==0):noise=30
            if name in ('roof','slate') and (x%8==0 or y%8==0):noise=-24
            pixels.append(tuple(max(0,min(255,round(v+noise+broad))) for v in base))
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
