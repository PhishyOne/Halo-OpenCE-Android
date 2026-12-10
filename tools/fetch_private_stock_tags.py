"""Fetch only the dependency closure of selected tags in a pinned sparse repo.

Raw game tags remain outside this source repository. Validate each Git blob
before parsing, and never turn references into shell commands.
"""
import argparse
import hashlib
import importlib
import json
import re
import subprocess
from pathlib import Path,PureWindowsPath

from reclaimer.constants import tag_class_ext_to_fcc
from reclaimer.field_types import TagRef

PIN='92dd5af259769272d09013ebfd2c3906ee58c3cc'


def dependencies(path):
    fcc=tag_class_ext_to_fcc[path.suffix[1:]]
    module=re.sub(r'[^A-Za-z0-9_]','_',fcc)
    tag=importlib.import_module('reclaimer.hek.defs.'+module).get().build(filepath=path)
    stack=[tag.data];seen=set();refs=set()
    while stack:
        node=stack.pop()
        if not isinstance(node,list) or id(node) in seen:continue
        seen.add(id(node))
        if node.desc.get('TYPE')==TagRef:
            if node.filepath:
                name=PureWindowsPath(node.filepath)
                if name.anchor or '..' in name.parts:raise ValueError('Unsafe tag reference')
                refs.add('tags/'+name.as_posix()+'.'+node.tag_class.enum_name)
        else:
            stack.extend(node)
            if hasattr(node,'STEPTREE'):stack.append(node.STEPTREE)
    return refs


def fetch(repo,roots):
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()
    if head!=PIN:raise ValueError('Unexpected stock asset revision')
    index={}
    raw=subprocess.check_output(['git','ls-tree','-rz','--full-tree','HEAD'],cwd=repo)
    for entry in raw.split(b'\0'):
        if not entry:continue
        fields,path=entry.split(b'\t',1);mode,kind,sha=fields.decode().split()
        if kind=='blob':index[path.decode().lower()]=(path.decode(),sha)
    todo=set(roots);done=set();manifest=[]
    while todo:
        batch=[]
        for item in sorted(todo-done):
            if item.lower() not in index:raise ValueError('Stock dependency not found: '+item)
            batch.append(index[item.lower()])
        todo=set()
        missing=[path for path,_ in batch if not (repo/path).is_file()]
        if missing:
            subprocess.run(['git','sparse-checkout','add','--stdin'],cwd=repo,
                           input=''.join('/'+p+'\n' for p in missing),text=True,check=True)
        for path,expected in batch:
            data=(repo/path).read_bytes()
            blob=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
            if blob!=expected:raise ValueError('Stock blob hash mismatch: '+path)
            manifest.append(dict(path=path,git_blob=blob,sha256=hashlib.sha256(data).hexdigest(),bytes=len(data)))
            done.add(path.lower())
            todo.update(p.lower() for p in dependencies(repo/path) if p.lower() not in done)
        print('Verified dependency tags:',len(done),'next:',len(todo),flush=True)
        if len(done)>5000 or sum(x['bytes'] for x in manifest)>1024**3:
            raise ValueError('Dependency budget exceeded')
    return dict(commit=head,files=manifest,total_bytes=sum(x['bytes'] for x in manifest))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('roots',nargs='+')
    a=p.parse_args();result=fetch(a.repo,a.roots)
    a.manifest.write_text(json.dumps(result,indent=2)+'\n')
