"""Private map acceptance on the unchanged engine, under QEMU's debugger.

The only in-game writes are the normal first controller's requested look angles
and held buttons. Position, velocity, health, collision flags, instructions and
world data are never patched. The input cache must provide a starting location
near the first opening. A fixture differs from the playable map only in spawn
locations; it must reference the identical BSP. Frame samples and failures stay
in --work, separate from any installed game or saves.
"""
import argparse,os,sys,struct,subprocess,json,math,time,shutil
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from qemu_fixed_window import launch
parser=argparse.ArgumentParser(description='Drive a private basement traversal with ordinary controller input in the unmodified i386 engine. Use a dedicated, empty work directory.')
for name in ('qemu','prefix','engine','map','survey','route','work'):
 parser.add_argument('--'+name,type=Path,required=True)
parser.add_argument('--max-frames',type=int,default=6000)
parser.add_argument('--route-queries',action='store_true')
parser.add_argument('--mode-smoke',action='store_true')
parser.add_argument('--walk-route',action='store_true')
parser.add_argument('--render',action='store_true',help='Use the real renderer and save route frames; needs OpenGL and SDL video support')
parser.add_argument('--render-smoke',action='store_true',help='Capture six ordinary look directions from a fixture start')
parser.add_argument('--variant',default='slayer')
parser.add_argument('--query-abi',choices=('fastcall','cdecl'),default='fastcall',
                    help='v112 uses the i386 fastcall ABI; verify disassembly for another engine')
args=parser.parse_args()
root=args.work.resolve()
if root.exists() and any(root.iterdir()):raise ValueError('Work directory must be empty')
(root/'custom_maps').mkdir(parents=True,exist_ok=True);(root/'maps').mkdir();(root/'save').mkdir()
game=root/'halo';shutil.copy2(args.engine,game)
for library in args.engine.parent.glob('lib*.so*'):shutil.copy2(library,root/library.name)
shutil.copy2(args.map,root/'custom_maps'/args.map.name)
(root/'maps/ui.map').write_bytes(struct.pack('<II',0x68656164,5))
survey=json.loads(args.survey.read_text());path=np.array(json.loads(args.route.read_text()))
if len(path)<2:raise ValueError('A route needs at least two points')
symbols={fields[-1]:int(fields[0],16) for line in subprocess.check_output(['nm',str(game)],text=True).splitlines() if len(fields:=line.split())==3}
r=np.array(survey['rotation']);u=r[:,0];v=r[:,1];opening=np.array(survey['openings'][0]);floor=survey['donor_floor']
(root/'init.txt').write_text(('' if args.render or args.render_smoke else 'debug_no_drawing 1\n')+'game_variant '+args.variant+'\nmap_name custom_maps\\'+args.map.stem+'\n')

def controller(remote):
 if args.render or args.render_smoke:remote.sock.settimeout(300)
 def read(address,size):
  response=remote.command(f'm{address:x},{size:x}')
  if response.startswith('E'):raise RuntimeError('Cannot read '+hex(address)+': '+response)
  return bytes.fromhex(response)
 def write(address,data):
  if remote.command(f'M{address:x},{len(data):x}:'+data.hex())!='OK':raise RuntimeError('Write rejected')
 def ptr(address):return struct.unpack('<I',read(address,4))[0]
 bp=symbols['network_test_update'];remote.breakpoint(bp)
 samples=[];phase='approach';lastphase=None;firsthandle=None;waypoint=0;render_frame=0
 for i in range(args.max_frames):
  if i:remote.breakpoint(bp,False);remote.command('s');remote.breakpoint(bp)
  reply=remote.command('c')
  if reply[:1] not in ('S','T') or remote.registers()[8]!=bp:raise RuntimeError('Engine stopped: '+reply)
  control=ptr(symbols['player_control_globals'])
  if not control:continue
  handle=ptr(control+16)
  if handle==0xffffffff:
   if firsthandle is not None:raise RuntimeError('Player died')
   continue
  if firsthandle is None:firsthandle=handle
  if handle!=firsthandle:raise RuntimeError('Player respawned')
  headers=ptr(symbols['object_header_data']);objects=ptr(headers+52);datum=ptr(objects+(handle&65535)*12+8)
  point=np.array(struct.unpack('<3f',read(datum+12,12)));pitch=0.;jump=False
  if args.render_smoke:
   write(control+16+12,struct.pack('<2f',(render_frame//5)*(math.pi/3),0.))
   write(symbols['test_input_pressed'],struct.pack('<I',0))
   if render_frame%5==0:print('RENDER_FRAME',render_frame,point.tolist(),flush=True)
   render_frame+=1
   if render_frame>=30:
    remote.breakpoint(bp,False);print('RENDER_SMOKE_OK',flush=True);return
   continue
  if args.mode_smoke:
   write(symbols['test_input_pressed'],struct.pack('<I',1<<6))  # ordinary X/use
   if i%30==0:print('MODE_FRAME',i,point.tolist(),flush=True)
   if i>=600:
    remote.breakpoint(bp,False);print('MODE_SMOKE_OK',args.variant,flush=True);return
   continue
  if args.route_queries:
   # Call the unchanged engine's complete objective path search on its loaded
   # BSP. Restore the stopped register file after each debug-only query.
   objectives=survey['objectives'];queries=[]
   for team,start in objectives['ctf'].items():
    queries.append(('base '+team+' to lower hill',start,objectives['hill_centers'][0]))
   queries.append(('lower rooms',objectives['hill_centers'][1],objectives['hill_centers'][2]))
   results=[]
   for label,start,goal in queries:
    saved=remote.command('g');stack=remote.registers()[4]-4096
    write(stack,struct.pack('<2I',bp,stack+160) if args.query_abi=='fastcall' else
          struct.pack('<4I',bp,stack+128,stack+144,stack+160))
    write(stack+128,struct.pack('<3f',*start));write(stack+144,struct.pack('<3f',*goal))
    registers_to_set=[(4,stack),(8,symbols['bots_objective_route'])]
    if args.query_abi=='fastcall':registers_to_set.extend(((1,stack+128),(2,stack+144)))
    for register,value in registers_to_set:
     if remote.command('P'+str(register)+'='+struct.pack('<I',value).hex())!='OK':raise RuntimeError('Debug call rejected')
    stop=remote.command('c');registers=remote.registers()
    if stop[:1] not in ('S','T') or registers[8]!=bp:raise RuntimeError('Engine path query stopped: '+stop)
    result={'query':label,'reachable':bool(registers[0]&255),'ground':list(struct.unpack('<3f',read(stack+160,12)))}
    if remote.command('G'+saved)!='OK':raise RuntimeError('Register restoration rejected')
    print(json.dumps(result),flush=True);results.append(result)
   (root/'route-queries.json').write_text(json.dumps(results,indent=2)+'\n')
   if not all(x['reachable'] for x in results):raise RuntimeError('An objective has no complete bot route')
   remote.breakpoint(bp,False);print('NATIVE_ROUTES_OK',flush=True);return
  if args.walk_route:
   phase='walk'
   while waypoint<len(path) and np.linalg.norm((point-path[waypoint])[:2])<.22:waypoint+=1
   if waypoint>=len(path):
    print('FULL_WALK_ROUTE_OK',i,point.tolist(),flush=True)
    (root/'traversal.json').write_text(json.dumps({'passed':True,'frames':i,'samples':samples},indent=2)+'\n')
    remote.breakpoint(bp,False);return
   target=path[waypoint];jump=target[2]-point[2]>.12 and i%30<3
  if phase=='approach':
   target=opening+.35*v
   if np.linalg.norm((point-target)[:2])<.18:phase='descend'
  if phase=='descend':
   target=point+v;pitch=-1.1
   if point[2]<floor+.12:phase='access';target=np.array(survey['donor_room_entries'][0])
  if phase=='access':
   target=np.array(survey['donor_room_entries'][0])
   if np.linalg.norm((point-target)[:2])<.3:phase='cross'
  if phase=='cross':
   while waypoint<len(path) and np.linalg.norm((point-path[waypoint])[:2])<.26:waypoint+=1
   if waypoint>=len(path):phase='exit_access'
   else:
    target=path[waypoint];jump=target[2]-point[2]>.12 and i%30<3
  if phase=='exit_access':
   target=np.array(survey['openings'][1])+.35*v
   if np.linalg.norm((point-target)[:2])<.17:phase='ascend'
  if phase=='ascend':
   target=point+v;pitch=1.1
   if point[2]>survey['openings'][1][2]-.05:phase='surface'
  if phase=='surface':
   target=np.array(survey['openings'][1])+.85*u+.30*v
   if np.linalg.norm((point-target)[:2])<.2 and point[2]>survey['openings'][1][2]-.05:
    print('FULL_ROUTE_OK',i,point.tolist(),flush=True)
    (root/'traversal.json').write_text(json.dumps({'passed':True,'frames':i,'samples':samples},indent=2)+'\n')
    remote.breakpoint(bp,False)
    return
  if phase!=lastphase or i%30==0:
   record={'frame':i,'phase':phase,'point':point.tolist(),'waypoint':waypoint};samples.append(record);print(json.dumps(record),flush=True);lastphase=phase
   (root/'traversal-latest.json').write_text(json.dumps({'passed':False,'samples':samples},indent=2)+'\n')
  delta=target-point;yaw=math.atan2(delta[1],delta[0])%(2*math.pi)
  write(control+16+12,struct.pack('<2f',yaw,pitch))
  write(symbols['test_input_pressed'],struct.pack('<I',(1<<9)|((1<<4) if jump else 0)))
 raise RuntimeError('Route exceeded frame budget')

os.environ.update(HALO_NET_ONLINE='false',HALO_UPDATE_AUTO='false',HALO_NO_AUDIO='1',HALO_NULL_RENDERER='1',HALO_NETWORK_TEST='log',HALO_TEST_INPUT='fixture',HALO_DATA_ROOT=str(root),HALO_SAVE_ROOT=str(root/'save'),HALO_FIXED_STEP='1',SDL_AUDIODRIVER='dummy',SDL_VIDEODRIVER='offscreen')
if args.render or args.render_smoke:
 os.environ.pop('HALO_NULL_RENDERER',None)
 (root/'frames').mkdir()
 os.environ.update(HALO_SCREENSHOT_DIR=str(root/'frames'),HALO_SCREENSHOT_EVERY='1',
                   HALO_DISPLAY_MODE='windowed',HALO_WINDOW_SIZE='640x480')
with (root/'game.log').open('w') as log:
 p=launch(args.qemu.resolve(),args.prefix.resolve(),game,[],log,controller)
 # This bounded test has completed; stop our emulator, without delivering a
 # synthetic target signal that could be confused with an engine failure.
 p.kill();p.wait(timeout=5)
