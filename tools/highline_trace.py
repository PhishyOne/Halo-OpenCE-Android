"""Replay an owned Chimera cache through the web build's actual BSP traversal.

From the repository root with web Ninja rules configured and emcc and Node
on PATH, run python3 tools/highline_trace.py PATH_TO_CHIMERA_MAP.
Optionally pass the path to a precompiled JS probe as the second argument.
"""
import shlex
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from basement_cache_visuals import Cache
from chimera import FORMATS, axes, extract
from chimera_vehicle import mass_points


def compile_probe(folder):
    # Reuse the game's ABI and include flags, writing no probe files to build/.
    objects = ['build/web/obj/source/' + name + '.o' for name in
               ('physics/collision_bsp', 'physics/bsp2d', 'math/real_math')]
    subprocess.run(['ninja', *objects], check=True)
    command = subprocess.check_output(['ninja', '-t', 'commands', objects[0]], text=True)
    args = shlex.split(command.splitlines()[-1])
    obj = str(folder / 'trace.o')
    runner = folder / 'trace.js'
    args[args.index('source/physics/collision_bsp.c')] = 'tools/highline_trace.c'
    args[args.index('-MF') + 1] = obj + '.d'
    args[args.index('-o') + 1] = obj
    subprocess.run(args, check=True)
    subprocess.run([args[0], '-pthread', obj, *objects, '-sENVIRONMENT=node',
                    '-sEXIT_RUNTIME=1', '-sINITIAL_MEMORY=33554432',
                    '-sFORCE_FILESYSTEM', '-sNODERAWFS', '-o', str(runner)], check=True)
    return runner


def check(c, runner):
    tree, _ = extract(c)
    basis = axes(tree)
    block = c.bptr(c.u32(c.bsp+0xb4))
    signals = []
    with tempfile.NamedTemporaryFile() as stream:
        for i, fmt in enumerate(FORMATS):
            size = struct.calcsize('<'+fmt)
            count, pos = c.block(block+i*12,size,c.bptr)
            stream.write(struct.pack('<i',count))
            stream.write(c.data[pos:pos+size*count])

        def probe(start,delta,group):
            signals.append(group)
            stream.write(struct.pack('<6f',*(start@basis),*(delta@basis)))

        wheels = mass_points(c)
        # Sweep each longitudinal mass point across the seam in its own
        # turn. Negative travel is the return trip to the canyon. Authentic
        # collision on the road and lintel are required as positive controls.
        for route,x,h in [('red',96.,6.),('amber',133.5,4.25),('blue',171.,2.)]:
            for sign in (-1,1):
                for step in (.025,.055,.11,.18):
                    for phase in (.1,.25,.5,.73,.95):
                        for lateral in (-.55,0,.55):
                            for _,side,z,_ in wheels:
                                for angle in (-20,0,20):
                                    dx = step*np.tan(np.radians(angle))
                                    probe([x+lateral-sign*side-phase*dx,34-sign*phase*step,h+z+.12],
                                          [dx,sign*step,0],(route,sign,angle))
            probe([x,35,h+1],[0,0,-2],(route,'floor',0))
            probe([x,35,h+6.5],[0,-2,0],(route,'wall',0))
        stream.flush()
        data = subprocess.check_output(['node',str(runner),stream.name])
    results=np.fromstring(data.decode(),sep=' ',dtype=int)
    if len(results)!=len(signals):
        raise ValueError((len(results),len(signals)))
    counts={}
    for key,hit in zip(signals,results):
        counts.setdefault(key,[]).append(hit)
    ok=True
    for (route,direction,angle),values in counts.items():
        ids,numbers=np.unique(values,return_counts=True)
        print(route,direction,angle,dict(zip(ids.tolist(),numbers.tolist())))
        if any((hit>=0) != isinstance(direction,str) for hit in values):
            ok=False
    return ok


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    with tempfile.TemporaryDirectory() as tmp:
        runner = sys.argv[2] if len(sys.argv) == 3 else compile_probe(Path(tmp))
        if not check(Cache(Path(sys.argv[1]).read_bytes()), runner):
            raise SystemExit(1)
