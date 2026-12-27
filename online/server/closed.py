#!/usr/bin/env python3
"""Run a command in a closed box (Linux x86-64, no root and no extra tools needed).

    closed.py --work DIR [--read PATH]... [--postgres ROOT] [--build] -- COMMAND ARG...

The command sees the system tools, explicitly selected files, a fresh temporary
directory and private loopback. Only the work directory keeps writes. Run as an
ordinary user on a merged-/usr system with unprivileged user namespaces.
"""
import argparse
from contextlib import suppress
import ctypes
import os
import secrets
import signal
import socket
import struct
import subprocess
import sys
import time

libc = ctypes.CDLL(None, use_errno=True)
libc.mount.argtypes = [ctypes.c_char_p] * 3 + [ctypes.c_ulong, ctypes.c_char_p]
RDONLY, NOSUID, NODEV, NOEXEC, REMOUNT, BIND, REC, PRIVATE = 1, 2, 4, 8, 32, 4096, 16384, 1 << 18
ROOT = "/mnt"
PORT = 5432


def call(name, *args):
    if getattr(libc, name)(*args) == -1:
        code = ctypes.get_errno()
        raise OSError(code, f"{name}{args}: {os.strerror(code)}")


def mount(source, target, kind=None, flags=0, data=None):
    call("mount", *(None if x is None else x.encode() for x in (source, target, kind)), flags,
         None if data is None else data.encode())


def bind(source, target, write=False):
    if os.path.isdir(source):
        os.makedirs(target, exist_ok=True)
    else:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        open(target, "a").close()
    mount(source, target, None, BIND | REC)
    if not write:
        mount(None, target, None, REMOUNT | BIND | RDONLY | NOSUID | NODEV)


def fresh(target, mode="755", size="64m", flags=NOSUID | NODEV):
    os.makedirs(target, exist_ok=True)
    mount("tmpfs", target, "tmpfs", flags, f"mode={mode},size={size}")


def put(path, text):
    with open(path, "w") as file:
        file.write(text)


def devices(target):
    fresh(target)
    for name in ("null", "zero", "full", "random", "urandom"):
        open(f"{target}/{name}", "w").close()
        mount(f"/dev/{name}", f"{target}/{name}", None, BIND)
    for name, to in (("fd", ""), ("stdin", "/0"), ("stdout", "/1"), ("stderr", "/2")):
        os.symlink(f"/proc/self/fd{to}", f"{target}/{name}")
    fresh(f"{target}/shm", "1777", "512m")


def processes(target):
    os.makedirs(target, exist_ok=True)
    mount("proc", target, "proc", NOSUID | NODEV | NOEXEC)
    # An own and empty table of program kinds. Without it a Windows program could start through WSL.
    mount("binfmt_misc", f"{target}/sys/fs/binfmt_misc", "binfmt_misc", NOSUID | NODEV | NOEXEC)


def build_root(options):
    mount(None, "/", None, REC | PRIVATE)
    fresh(ROOT)
    bind("/usr", f"{ROOT}/usr")
    if os.path.isdir("/usr/lib/wsl"):
        fresh(f"{ROOT}/usr/lib/wsl")
    for name in ("bin", "sbin", "lib", "lib64"):
        os.symlink(f"usr/{name}", f"{ROOT}/{name}")
    os.makedirs(f"{ROOT}/etc")
    for name in ("ld.so.cache", "alternatives"):
        bind(f"/etc/{name}", f"{ROOT}/etc/{name}")
    put(f"{ROOT}/etc/passwd", "root:x:0:0::/tmp:/bin/false\nplayer:x:1000:1000::/tmp:/bin/false\n")
    put(f"{ROOT}/etc/group", "root:x:0:\nplayer:x:1000:\n")
    put(f"{ROOT}/etc/hosts", "127.0.0.1 localhost closed\n")
    put(f"{ROOT}/etc/nsswitch.conf", "passwd: files\ngroup: files\nhosts: files\n")
    fresh(f"{ROOT}/tmp", "1777", "8g")
    devices(f"{ROOT}/dev")
    # New terminals, which know nothing of those outside.
    os.makedirs(f"{ROOT}/dev/pts")
    mount("devpts", f"{ROOT}/dev/pts", "devpts", NOSUID | NOEXEC, "newinstance,ptmxmode=0666,mode=620")
    os.symlink("pts/ptmx", f"{ROOT}/dev/ptmx")
    processes(f"{ROOT}/proc")
    for path in options.read:
        bind(path, ROOT + path)
    bind(options.work, ROOT + options.work, True)
    if options.postgres:
        base = f"{ROOT}/postgres"
        bind(options.postgres, base)
        devices(f"{base}/dev")
        processes(f"{base}/proc")
        fresh(f"{base}/tmp", "1777")
        fresh(f"{base}/run", "755")
        fresh(f"{base}/var/lib/postgresql/data", "700", "4g")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as device:
        import fcntl
        fcntl.ioctl(device, 0x8914, struct.pack("16sh14x", b"lo", 1))  # SIOCSIFFLAGS, IFF_UP
    socket.sethostname("closed")
    os.chdir(ROOT)
    call("pivot_root", b".", b".")
    call("umount2", b".", 2)  # MNT_DETACH, the old root is gone
    os.chdir("/")
    mount(None, "/", None, REMOUNT | BIND | RDONLY | NOSUID | NODEV)


def become(uid):
    """A user namespace below the box: no rights over the box's mounts or network any more."""
    os.unshare(os.CLONE_NEWUSER)
    put("/proc/self/setgroups", "deny")
    put("/proc/self/uid_map", f"{uid} 0 1")
    put("/proc/self/gid_map", f"{uid} 0 1")


DENIED = dict(
    ptrace=101, process_vm_readv=310, process_vm_writev=311, kcmp=312, pidfd_getfd=438, io_uring_setup=425,
    io_uring_enter=426, io_uring_register=427, bpf=321, perf_event_open=298, userfaultfd=323, add_key=248,
    request_key=249, keyctl=250, mount=165, umount2=166, pivot_root=155, chroot=161, unshare=272, setns=308,
    open_tree=428, move_mount=429, fsopen=430, fsconfig=431, fsmount=432, fspick=433, mount_setattr=442,
    init_module=175, finit_module=313, delete_module=176, kexec_load=246, kexec_file_load=320, reboot=169,
    swapon=167, swapoff=168, acct=163, quotactl=179, syslog=103, iopl=172, ioperm=173, open_by_handle_at=304,
    name_to_handle_at=303, fanotify_init=300, mknod=133, mknodat=259)
ALLOW, ERRNO, KILL = 0x7FFF0000, 0x00050000, 0x80000000


def seccomp(netlink):
    code = []

    def op(kind, value, yes=0, no=0):
        code.append(struct.pack("HBBI", kind, yes, no, value))

    def load(offset):
        op(0x20, offset)

    def give(value):
        op(0x06, value)

    def equal(value, answer):
        op(0x15, value, 0, 1)
        give(answer)

    load(4)
    op(0x15, 0xC000003E, 1, 0)  # x86-64 only
    give(KILL)
    load(0)
    op(0x35, 0x40000000, 0, 1)  # no x32 calls
    give(KILL)
    for number in DENIED.values():
        equal(number, ERRNO | 1)
    equal(435, ERRNO | 38)  # clone3 keeps its flags in memory. With ENOSYS the C library uses clone.
    op(0x15, 56, 0, 4)  # clone without new namespaces
    load(16)
    op(0x45, 0x7E020080, 0, 1)
    give(ERRNO | 1)
    load(0)
    for number, families in ((41, (1, 2, 10) + ((16,) if netlink else ())), (53, (1,))):
        op(0x15, number, 0, len(families) + 3)
        load(16)
        for left, family in reversed(list(enumerate(families))):
            op(0x15, family, left + 1, 0)
        give(ERRNO | 97)
        load(0)
    give(ALLOW)
    return b"".join(code)


def confine(netlink=False):
    code = seccomp(netlink)
    text = ctypes.create_string_buffer(code, len(code))
    program = ctypes.create_string_buffer(struct.pack("HxxxxxxQ", len(code) // 8, ctypes.addressof(text)))
    call("prctl", 38, 1, 0, 0, 0)  # no new privileges
    call("prctl", 22, 2, program, 0, 0)  # the filter


def certificates(kind):
    """An authority of its own with a certificate for localhost, and a stranger with one for the same name."""
    put("/tmp/req", "[req]\ndistinguished_name = name\n[name]\n")
    put("/tmp/top", "basicConstraints = critical, CA:TRUE\nkeyUsage = critical, keyCertSign\n")
    put("/tmp/end", "basicConstraints = critical, CA:FALSE\nkeyUsage = critical, digitalSignature\n"
        "extendedKeyUsage = serverAuth\nsubjectAltName = DNS:localhost\n")
    key = ["-newkey", "rsa:2048"] if kind == "rsa" else ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256"]

    def run(*words):
        done = subprocess.run(["/usr/bin/openssl", *words], capture_output=True, text=True, env={"OPENSSL_CONF": "/dev/null"})
        if done.returncode:
            raise SystemExit("openssl: " + done.stderr[-500:])
    for name in ("ca", "stranger"):
        run("req", "-config", "/tmp/req", *key, "-nodes", "-keyout", f"/postgres/run/{name}.key", "-out", "/tmp/csr", "-subj", f"/CN={name}")
        run("x509", "-req", "-in", "/tmp/csr", "-signkey", f"/postgres/run/{name}.key", "-days", "2", "-extfile", "/tmp/top", "-out", f"/tmp/{name}.crt")
    run("req", "-config", "/tmp/req", *key, "-nodes", "-keyout", "/postgres/run/server.key", "-out", "/tmp/csr", "-subj", "/CN=localhost")
    run("x509", "-req", "-in", "/tmp/csr", "-CA", "/tmp/ca.crt", "-CAkey", "/postgres/run/ca.key", "-CAcreateserial", "-days", "2",
        "-extfile", "/tmp/end", "-out", "/postgres/run/server.crt")
    os.chmod("/postgres/run/server.key", 0o600)


def postgres(tls, settings=()):
    """Start the unpacked PostgreSQL as its own user in its own root, with a new password."""
    password = secrets.token_hex(16)
    put("/postgres/run/password", password)
    certificates(tls or "ec")
    secure = ["-c", "ssl=on", "-c", "ssl_cert_file=/run/server.crt", "-c", "ssl_key_file=/run/server.key"] if tls else []
    pid = os.fork()
    if pid == 0:
        try:
            os.setsid()
            os.dup2(os.open("/dev/null", os.O_RDONLY), 0)
            os.closerange(3, 1 << 16)
            become(70)  # before chroot, which forbids it
            os.chroot("/postgres")
            os.chdir("/")
            log = os.open("/run/log", os.O_WRONLY | os.O_CREAT, 0o600)
            os.dup2(log, 1)
            os.dup2(log, 2)
            confine()
            programs = "/usr/local/bin"
            env = {"PATH": f"{programs}:/usr/bin:/bin", "LANG": "C.UTF-8"}
            made = os.fork()
            if made == 0:
                os.execve(f"{programs}/initdb", ["initdb", "-D", "/var/lib/postgresql/data", "-U", "game",
                          "--auth=scram-sha-256", "--pwfile=/run/password", "--encoding=UTF8", "--no-locale",
                          "--no-sync"], env)
            if os.waitpid(made, 0)[1]:
                os._exit(3)
            os.execve(f"{programs}/postgres", ["postgres", "-D", "/var/lib/postgresql/data", "-p", str(PORT),
                      "-c", "listen_addresses=127.0.0.1", "-c", "unix_socket_directories=/run",
                      "-c", "log_statement=none", *secure, *(word for one in settings for word in ("-c", one))], env)
        except OSError as error:
            print(f"closed: PostgreSQL: {error}", file=sys.stderr)
        finally:
            sys.stderr.flush()
            os._exit(4)
    for _ in range(600):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", PORT)) == 0:
                if tls:
                    return f"postgres://game:{password}@localhost:{PORT}/postgres?sslmode=require&channel_binding=require&sslrootcert=/tmp/ca.crt"
                return f"postgres://game:{password}@127.0.0.1:{PORT}/postgres?sslrootcert=/tmp/ca.crt"
        if os.waitpid(pid, os.WNOHANG)[0]:
            break
        time.sleep(0.1)
    log = "/postgres/run/log"
    raise SystemExit("PostgreSQL did not start: " + (open(log).read()[-2000:] if os.path.exists(log) else ""))


def inside(options):
    call("prctl", 1, signal.SIGKILL, 0, 0, 0)
    build_root(options)
    env = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"}
    if options.postgres:
        env["DATABASE_URL"] = postgres(options.tls, options.setting)
    env.update(item.split("=", 1) for item in options.env)
    pid = os.fork()
    if pid == 0:
        try:
            os.chdir(options.work)
            os.setsid()  # no way back to the caller's terminal
            os.dup2(os.open("/dev/null", os.O_RDONLY), 0)
            os.closerange(3, 1 << 16)  # nor to files that the caller left open
            become(1000)
            os.umask(0o077)
            confine(options.build)
            os.execvpe(options.command[0], options.command, env)
        except OSError as error:
            print(f"closed: {error}", file=sys.stderr)
        finally:
            os._exit(127)
    call("prctl", 4, 0, 0, 0, 0)  # The command cannot trace this process, which has more rights in here.
    while True:
        done, status = os.waitpid(-1, 0)
        if done == pid:
            return exit_code(status)


def exit_code(status):
    """As a shell gives it."""
    code = os.waitstatus_to_exitcode(status)
    return code if code >= 0 else 128 - code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", required=True)
    parser.add_argument("--read", action="append", default=[])
    parser.add_argument("--env", action="append", default=[])
    parser.add_argument("--postgres")
    parser.add_argument("--setting", action="append", default=[])
    parser.add_argument("--tls", choices=("ec", "rsa"))
    parser.add_argument("--build", action="store_true")
    parser.add_argument("command", nargs="+")
    options = parser.parse_args()
    for path in [options.work, *options.read, *filter(None, [options.postgres])]:
        if not path:
            continue
        if os.path.realpath(path) != path or path == "/" or path.startswith("/mnt"):
            parser.error(f"a real absolute path outside /mnt is needed: {path}")
    uid, gid = os.getuid(), os.getgid()
    os.unshare(os.CLONE_NEWUSER | os.CLONE_NEWNS | os.CLONE_NEWPID | os.CLONE_NEWNET | os.CLONE_NEWIPC
               | os.CLONE_NEWUTS | os.CLONE_NEWCGROUP)
    put("/proc/self/setgroups", "deny")
    put("/proc/self/uid_map", f"0 {uid} 1")
    put("/proc/self/gid_map", f"0 {gid} 1")
    pid = os.fork()
    if pid == 0:
        code = 125
        try:
            code = inside(options)
        except BaseException as error:
            print(f"closed: {error}", file=sys.stderr)
        finally:
            sys.stdout.flush()
            os._exit(code)
    try:
        status = os.waitpid(pid, 0)[1]
    except KeyboardInterrupt:
        # The caller may delete the work directory now, so nothing in the box can go on writing.
        with suppress(ProcessLookupError, ChildProcessError):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        raise SystemExit(130)
    raise SystemExit(exit_code(status))


if __name__ == "__main__":
    main()
