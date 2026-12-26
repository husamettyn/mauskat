"""Compiles HLSL to DXBC with Microsoft's d3dcompiler_47.dll. Runs under Windows Python (or Wine).

python dxbc.py d3dcompiler_47.dll cat.frag.hlsl cat.vert.hlsl ...   ->  cat.frag.dxbc, cat.vert.dxbc
"""
import ctypes as C
import sys
import time


def blob(ptr, slot):
    table = C.cast(C.cast(ptr, C.POINTER(C.c_void_p))[0], C.POINTER(C.c_void_p))
    return C.WINFUNCTYPE(C.c_void_p if slot == 3 else C.c_size_t, C.c_void_p)(table[slot])(ptr)


def main():
    d3d = C.WinDLL(sys.argv[1])
    for path in sys.argv[2:]:
        src = open(path, "rb").read()
        out, err = C.c_void_p(), C.c_void_p()
        t = time.time()
        # flags 0: the same optimisation level Qt uses when it compiles HLSL at run time
        hr = d3d.D3DCompile(src, C.c_size_t(len(src)), None, None, None, b"main",
                            b"vs_5_0" if ".vert" in path else b"ps_5_0", 0, 0, C.byref(out), C.byref(err))
        if hr & 0xffffffff or not out.value:
            msg = C.string_at(blob(err.value, 3), blob(err.value, 4)).decode(errors="replace") if err.value else ""
            sys.exit(f"{path}: {hex(hr & 0xffffffff)} {msg}")
        with open(path.rsplit(".", 1)[0] + ".dxbc", "wb") as f:
            f.write(C.string_at(blob(out.value, 3), blob(out.value, 4)))
        print(f"{path}: {time.time() - t:.1f} s", flush=True)


if __name__ == "__main__":
    main()
