"""Convert the retained native post-execve strace into a signed-return oracle."""
import errno
import hashlib
import json
from pathlib import Path
import re
import sys


def reference(d):
    sha=hashlib.sha256((d/"echo").read_bytes()).hexdigest()
    if sha!="7494fc2896b3c2718414d92bf93ce755e80b7536c7cae07494c663919098cd65":
        raise ValueError("native ELF hash mismatch")
    result=dict(module=sha,kernel=(d/"kernel.txt").read_text().strip(),argv=["echo","hello"],envp=[],modes={})
    for mode,label in (("WR","good"),("RO","bad")):
        file=lambda ext:d/f"echo.{label}.{ext}"
        calls=[]
        for line in file("trace").read_text().splitlines():
            if "+++ exited with" in line: continue
            m=re.fullmatch(r"\s*\d+\s+\[\s*(\d+)\]\s+\w+\(.*\)\s+=\s+(.*)",line)
            if not m: raise ValueError(line)
            nr=int(m[1]);v=m[2].split()
            if nr==59 and not calls and v==["0"]: continue
            rc=None if v==["?"] else -getattr(errno,v[1]) if v[0]=="-1" and len(v)>1 else int(v[0])
            calls.append([nr,rc])
        streams={k:file(k).read_bytes() for k in ("stdout","stderr")}
        result["modes"][mode]=dict(calls=calls,exit=int(file("exit").read_text()),
            **{k:v.hex() for k,v in streams.items()},
            **{k+"_sha256":hashlib.sha256(v).hexdigest() for k,v in streams.items()})
    return result


if __name__=="__main__":
    print(json.dumps(reference(Path(sys.argv[1])),indent=2))
