"""Create private tag overrides for the engine's existing debug lobby shell.

The bootstrap aliases the normal supplied biped as stagekit/biped. That name
lets network_test.c recognize a test shell and open its normal host lobby.
Compile this override only into a separate bootstrap cache, never the map to
ship. Geometry, biped physics and engine instructions are unchanged.
"""
import argparse,shutil
from pathlib import Path
from reclaimer.hek.defs.matg import matg_def
from reclaimer.hek.defs.scnr import scnr_def

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('tags','scenario','output'):p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();(a.output/'globals').mkdir(parents=True,exist_ok=True);(a.output/'stagekit').mkdir(exist_ok=True)
 g=matg_def.build(filepath=a.tags/'globals/globals.globals')
 for field in ('multiplayer_informations','player_informations'):
  for info in getattr(g.data.tagdata,field).STEPTREE:info.unit.filepath=r'stagekit\biped'
 g.serialize(filepath=a.output/'globals/globals.globals',temp=False,backup=False)
 shutil.copy2(a.tags/'characters/cyborg_mp/cyborg_mp.biped',a.output/'stagekit/biped.biped')
 s=scnr_def.build(filepath=a.scenario);target=a.output/'levels/bloodgulch_basement/bootstrap.scenario'
 target.parent.mkdir(parents=True,exist_ok=True);s.serialize(filepath=target,temp=False,backup=False)
