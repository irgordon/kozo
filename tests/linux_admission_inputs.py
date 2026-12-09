"""One positive external module and five structural mutations; no kernel linkage."""
import hashlib
import struct
from pathlib import Path

PIN = "7494fc2896b3c2718414d92bf93ce755e80b7536c7cae07494c663919098cd65"
CASES = ("echo","oversized","interp","overlap","wx","budget")


def modules(reference):
    if len(reference)!=34496 or hashlib.sha256(reference).hexdigest()!=PIN:
        raise ValueError("incorrect Linux reference module")
    result=dict(echo=reference, oversized=reference.ljust(65537,b"\0"))
    for name,index,field,fmt,value in (
        ("interp",4,0,"I",3),("overlap",1,16,"Q",0x400000),
        ("wx",1,4,"I",7),("budget",3,40,"Q",0x1d00),
    ):
        blob=bytearray(reference)
        struct.pack_into("<"+fmt,blob,64+56*index+field,value)
        result[name]=bytes(blob)
    return result


def write_inputs(reference,out):
    out.mkdir(parents=True,exist_ok=True)
    for name,blob in modules(Path(reference).read_bytes()).items():
        (out/name).write_bytes(blob)
