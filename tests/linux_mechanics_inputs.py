"""Build only controlled mechanic probes with the Gate 1 PT_LOAD layout."""
from pathlib import Path
import struct
import subprocess


def build_probes(out):
    out.mkdir(parents=True,exist_ok=True)
    for name in ("RETURN","GUARD"):
        path=out/(name+".rx")
        subprocess.run(["nasm","-f","bin",*(["-DGUARD"] if name=="GUARD" else []),
                        "tests/fixtures/linux/mechanics.asm","-o",path],check=True)
        code=path.read_bytes()
        if len(code)>0x6000: raise ValueError("probe exceeds RX span")
        b=bytearray(0xa000)
        struct.pack_into("<16sHHIQQQIHHHHHH",b,0,b"\x7fELF\x02\x01\x01",2,62,1,0x4010d5,64,0,0,64,56,9,0,0,0)
        headers=[(1,4,0,568,4096),(1,5,4096,len(code),24576),(1,4,0x7000,1,4096),
                 (1,6,0x8000,1,8192),(4,4,0,0,0),(4,4,0,0,0),
                 (0x6474e553,4,0,0,0),(0x6474e551,6,0,0,0),(0x6474e552,4,0,0,0)]
        for i,(kind,flags,off,fs,ms) in enumerate(headers):
            struct.pack_into("<IIQQQQQQ",b,64+56*i,kind,flags,off,0x400000+off,0,fs,ms,4096)
        b[4096:4096+len(code)]=code
        (out/name).write_bytes(b)


def sites(blob):
    p=blob.index(b"B2SITES:")+8
    count,terminal=struct.unpack_from("<QQ",blob,p)
    calls=struct.unpack_from("<"+"Q"*count,blob,p+16)
    if any(blob[va-0x400000:va-0x400000+2]!=b"\x0f\x05" for va in calls):
        raise ValueError("invalid external site table")
    return calls,terminal
