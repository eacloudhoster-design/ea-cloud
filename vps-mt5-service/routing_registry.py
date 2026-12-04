"""Root-published tmpfs routing snapshot; API tokens never enter HTTP responses."""
import json,os,stat
from pathlib import Path

RUNTIME=Path('/run/ea-engine-routing/registry.json')
def load(path=RUNTIME):
    path=Path(path)
    if path!=RUNTIME:raise ValueError('Fixed routing publication path required')
    parent=path.parent.lstat()
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid!=0 or parent.st_mode&0o027:raise ValueError('Untrusted routing parent')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'r') as stream:
        m=os.fstat(stream.fileno())
        if not stat.S_ISREG(m.st_mode) or m.st_uid!=0 or m.st_mode&0o027:raise ValueError('Untrusted routing snapshot')
        rows=json.load(stream)['accounts']
    if not isinstance(rows,list):raise ValueError('Invalid routing publication')
    return rows
