"""Linux only. Apply an additional no-network boundary before importing any inference dependencies.
Run from this directory with the local model directory as the only argument.
No downloads. No telemetry. Fail closed if local socket restrictions cannot be applied.
"""
import sys,ctypes,errno,os
from pathlib import Path
if len(sys.argv)!=2:raise SystemExit("Usage: python offline_cpu.py PATH_TO_LOCAL_MODEL")
lib=ctypes.CDLL("libseccomp.so.2")
ptr=ctypes.c_void_p
uint=ctypes.c_uint32
lib.seccomp_init.restype=ptr
lib.seccomp_init.argtypes=[uint]
lib.seccomp_rule_add.argtypes=[ptr,uint,ctypes.c_int,uint]
lib.seccomp_syscall_resolve_name.argtypes=[ctypes.c_char_p]
lib.seccomp_load.argtypes=[ptr]
ctx=lib.seccomp_init(0x7fff0000)
if not ctx: raise SystemExit("Could not configure offline policy")
for call in (b"socket",b"connect",b"sendto",b"sendmsg",b"sendmmsg",b"io_uring_setup"):
    nr=lib.seccomp_syscall_resolve_name(call)
    if nr<0 or lib.seccomp_rule_add(ctx,0x50000|errno.EPERM,nr,0)!=0:
        raise SystemExit("Offline policy not available")
if lib.seccomp_load(ctx)!=0:raise SystemExit("Failed to load offline policy")
print("Socket creation, outbound connections and network sends blocked for this process.",flush=True)
import onnxruntime as ort
ort.disable_telemetry_events()
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"natural"))
import infer_nli
sys.argv=[infer_nli.__file__,"inputs.jsonl","nli.jsonl","--model-dir",sys.argv[1]]
infer_nli.main()

