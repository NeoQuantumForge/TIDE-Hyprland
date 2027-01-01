"""Small declarative card interpreter. Never run third-party native code."""

import ctypes as c
import errno
import json
import os
import resource


def isolate():
    for code, limit in (
        (resource.RLIMIT_CPU, 1),
        (resource.RLIMIT_AS, 128 * 1024**2),
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_FSIZE, 0),
    ):
        resource.setrlimit(code, (limit, limit))
    lib = c.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = c.c_void_p
    lib.seccomp_init.argtypes = [c.c_uint32]
    lib.seccomp_rule_add.argtypes = [c.c_void_p, c.c_uint32, c.c_int, c.c_uint]
    lib.seccomp_load.argtypes = [c.c_void_p]
    lib.seccomp_syscall_resolve_name.argtypes = [c.c_char_p]
    ctx = lib.seccomp_init(0x00050000 | errno.EPERM)
    if not ctx:
        raise RuntimeError("Cannot create seccomp filter")
    for name in "read write exit exit_group close brk mmap munmap mremap mprotect madvise futex clock_gettime rt_sigreturn rt_sigaction rt_sigprocmask getpid gettid".split():
        n = lib.seccomp_syscall_resolve_name(name.encode())
        if n >= 0 and lib.seccomp_rule_add(ctx, 0x7FFF0000, n, 0):
            raise RuntimeError(name)
    if lib.seccomp_load(ctx):
        raise RuntimeError("Cannot install seccomp")
    try:
        os.open("/dev/null", os.O_RDONLY)
    except PermissionError:
        return
    raise RuntimeError("Filter self-test failed")


def main():
    isolate()
    data = b""
    while part := os.read(0, 4096):
        data += part
        if len(data) > 16384:
            raise ValueError("Size")
    request = json.loads(data)
    result = []
    if len(request["rows"]) > 8:
        raise ValueError("Rows")
    for title, key in request["rows"]:
        if key not in ("clock", "battery", "memory", "cpu", "uptime"):
            raise ValueError("Capability")
        result.append([title, request["inputs"][key]])
    encoded = json.dumps(result, ensure_ascii=True).encode()
    if len(encoded) > 4096:
        raise ValueError("Output")
    os.write(1, encoded)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        os._exit(1)
    os._exit(0)
