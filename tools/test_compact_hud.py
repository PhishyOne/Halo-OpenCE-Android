"""Keep Android aim markers compact without moving aims or scaling scopes."""
from pathlib import Path
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]


def test_android_reticles_and_desktop_projection():
    with tempfile.TemporaryDirectory() as folder:
        source=Path(folder)/'hud.c';exe=Path(folder)/'hud'
        source.write_text('''#include <assert.h>
#include "hud_mobile_scale.h"
int main(void) {
    float a=hud_mobile_reticle_scale(1,1,2.0f);
#ifdef HALO_ANDROID
    assert(a>1.199f && a<1.201f);
#else
    assert(a==2.0f);
#endif
    assert(hud_mobile_reticle_scale(0,1,2.0f)==2.0f);
    assert(hud_mobile_reticle_scale(1,0,2.0f)==2.0f);
    assert(hud_mobile_reticle_scale(0,0,1.0f)==1.0f);
    return 0;
}
''')
        for defines in ([],['-DHALO_ANDROID']):
            subprocess.run(['cc','-std=c89','-Wall','-Wextra','-Werror',*defines,
                            '-I'+str(ROOT/'port/linux/game'),str(source),'-o',str(exe)],check=True)
            subprocess.run([str(exe)],check=True)


if __name__=='__main__':
    test_android_reticles_and_desktop_projection()
    print('Compact Android reticles preserve projection; scopes, warnings and desktop sizes retained')
