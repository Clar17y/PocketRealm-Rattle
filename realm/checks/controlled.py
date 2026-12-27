"""Give a program a clock of its own and kill it at an exact write. Linux on x86-64.

    python3 -B controlled.py CONTROL PROGRAM ARGUMENT...

CONTROL holds two numbers of 64 bits. The first is the time in milliseconds
that the program gets when it asks for the computer's clock. The second says
after how many more replaced files it is killed. Zero kills it just before the
next one, a negative number never. The program itself stays as it is. The kernel
halts it at every system call, and this process looks at the call.
"""
from contextlib import contextmanager
import ctypes
import os
from pathlib import Path
from shlex import quote
import signal
from struct import pack, unpack
import sys
from tempfile import TemporaryDirectory

TRACEME, GETREGS, SYSCALL, SETOPTIONS = 0, 12, 24, 0x4200
# Tell system calls from signals, follow new threads and programs, and never leave the program alone.
OPTIONS = 1 | 8 | 0x10 | 0x100000
LOADED = 4
THREADS = 0x40000000
# Places in the kernel's list of 27 registers.
RESULT, SECOND, FIRST, CALL, STACK = 10, 13, 14, 15, 19
CLOCK, RENAMES = 228, {82, 264, 316}
VDSO, IGNORE = 33, 1


class Hand:
    """What a test decides for the program, also while it runs."""
    def __init__(self, path):
        self.path = path

    def write(self, at, raw):
        with self.path.open("r+b") as file:
            file.seek(at)
            file.write(raw)

    def clock(self, now):
        self.write(0, pack("<q", now))

    def stop(self, after=-1):
        self.write(8, pack("<q", after))

    @contextmanager
    def replacing(self, proc, after):
        """Arm only for this request, after startup and any sign-in writes."""
        self.stop(after)
        try:
            yield
            if proc.wait(timeout=60) != (-signal.SIGKILL & 255):
                raise AssertionError("game did not die at the replacement")
        finally:
            self.stop()


@contextmanager
def controlled(program):
    """The program as another command that takes the same arguments, and its hand."""
    with TemporaryDirectory() as folder:
        control, command = Path(folder, "control"), Path(folder, "program")
        control.write_bytes(pack("<qq", 0, -1))
        words = " ".join(quote(str(word)) for word in (sys.executable, "-B", Path(__file__).resolve(), control, program))
        command.write_text(f'#!/bin/sh\nexec {words} "$@"\n')
        command.chmod(0o700)
        yield command, Hand(control)


libc = ctypes.CDLL(None, use_errno=True)


def trace(request, pid, data=None):
    if libc.ptrace(ctypes.c_long(request), ctypes.c_long(pid), None, data) == -1:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))


def number(file, at):
    return unpack("<q", os.pread(file, 8, at))[0]


def loaded(child, registers):
    """The memory of a program before its first step. Without the kernel's shared page every look at the
    clock is a system call."""
    memory = os.open(f"/proc/{child}/mem", os.O_RDWR)
    trace(GETREGS, child, registers)
    at = registers[STACK] + 8*(number(memory, registers[STACK]) + 2)
    while number(memory, at):
        at += 8
    at += 8
    while kind := number(memory, at):
        if kind == VDSO:
            os.pwrite(memory, pack("<q", IGNORE), at)
        at += 16
    return memory


def run(control, command):
    hand = os.open(control, os.O_RDWR)
    child = os.fork()
    if not child:
        trace(TRACEME, 0)
        os.execve(command[0], command, {})
    signal.signal(signal.SIGTERM, lambda *_: os.kill(child, signal.SIGKILL))
    os.waitpid(child, 0)
    trace(SETOPTIONS, child, ctypes.c_long(OPTIONS))
    registers = (ctypes.c_ulonglong * 27)()
    memory = loaded(child, registers)
    trace(SYSCALL, child)
    inside = set()
    while True:
        pid, status = os.waitpid(-1, THREADS)
        if not os.WIFSTOPPED(status):
            inside.discard(pid)
            if pid == child:
                return os.waitstatus_to_exitcode(status)
            continue
        stop, deliver = os.WSTOPSIG(status), 0
        try:
            if stop == signal.SIGTRAP | 0x80:
                trace(GETREGS, pid, registers)
                leaving = pid in inside
                inside ^= {pid}
                call = registers[CALL]
                if call == CLOCK and leaving and registers[FIRST] == 0:
                    now = number(hand, 0)
                    os.pwrite(memory, pack("<qq", now // 1000, now % 1000 * 1_000_000), registers[SECOND])
                elif call in RENAMES and (left := number(hand, 8)) >= 0:
                    if leaving and registers[RESULT] == 0:
                        left -= 1
                        os.pwrite(hand, pack("<q", left), 8)
                    if left <= 0:
                        os.kill(child, signal.SIGKILL)
                        continue
            elif status >> 16 == LOADED:
                os.close(memory)
                memory = loaded(pid, registers)
            elif status >> 16 == 0 and stop != signal.SIGSTOP:
                deliver = stop
            trace(SYSCALL, pid, ctypes.c_long(deliver))
        except ProcessLookupError:
            pass


if __name__ == "__main__":
    if os.uname().machine != "x86_64":
        sys.exit("controlled.py needs Linux on x86-64")
    sys.exit(run(sys.argv[1], sys.argv[2:]) & 255)
