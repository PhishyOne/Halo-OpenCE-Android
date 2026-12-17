"""Stage the pinned offline English recognizer for Android. No in-game download."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile
import shutil
import sys
import time


def fetch(url, dest, digest):
    if dest.is_file() and sha256(dest.read_bytes()).hexdigest() == digest:
        return
    temp = dest.with_suffix(".partial")
    for attempt in range(3):
        try:
            with urlopen(url, timeout=90) as src, temp.open('wb') as out:
                shutil.copyfileobj(src, out)
            if sha256(temp.read_bytes()).hexdigest() != digest:
                raise ValueError("Unexpected speech asset checksum for " + dest.name)
            temp.replace(dest)
            return
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2)


def stage(folder):
    assets = folder/'assets'
    lib = folder/'jniLibs/arm64-v8a'
    assets.mkdir(parents=True, exist_ok=True)
    lib.mkdir(parents=True, exist_ok=True)
    fetch('https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip',
          assets/'bot_model.zip', '30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498')
    aar = folder/'vosk-android-0.3.75.aar'
    fetch('https://repo.maven.apache.org/maven2/com/alphacephei/vosk-android/0.3.75/vosk-android-0.3.75.aar',
          aar, 'ab2f8b91ac8051561aa325546b35fed9a68b36b8121bac5c6fb927525c4adfad')
    with ZipFile(aar) as z:
        (lib/'libvosk.so').write_bytes(z.read('jni/arm64-v8a/libvosk.so'))


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
