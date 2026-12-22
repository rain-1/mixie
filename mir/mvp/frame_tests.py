"""Differential checks of the generated C. The MIR proof is in FrameOps."""
import ctypes as ct
import random

from compile import FLAGS, run
from frontend import need

Word = ct.c_uint64
Arena = Word * 65536
MAX = 2**64 - 1


def exercise(directory):
    # Expose just the three static routines, without editing the generated file.
    source = directory / "frame_test.c"
    source.write_text('#include "compiled.c"\n' + "".join(
        f"W frame{i}(W *m, W d, W s) {{ return f{i}(m, d, s); }}\n" for i in (3, 4, 5)))
    library = directory / "frame_test.so"
    run(*FLAGS, "-shared", "-fPIC", source, "-o", library)
    dll = ct.CDLL(str(library))
    rng = random.Random(127)
    mem = Arena.from_buffer_copy(rng.randbytes(ct.sizeof(Arena)))
    count = 0

    def check(i, d, s, new, result):
        nonlocal count
        expected = Arena.from_buffer_copy(mem)
        expected[d:d+128] = new
        fn = getattr(dll, f"frame{i}")
        fn.argtypes = [ct.POINTER(Word), Word, Word]
        fn.restype = Word
        need(fn(mem, d, s) == result and bytes(mem) == bytes(expected),
             f"{directory.name} f{i} result or memory mismatch at d={d} s={s}, case {count}")
        count += 1

    def frame(facts):
        # A dead frame can contain arbitrary flags. Leave unknown payloads poisoned.
        words = [rng.getrandbits(64) for _ in range(128)]
        words[0] = int(facts is not None)
        if facts is not None:
            words[1:64] = [0] * 63
            for i, x in facts.items():
                words[i], words[64+i] = 1, x
        return words

    states = [None, {}, {1: 0}, {3: 1}, {3: 2}, {63: MAX},
              {1: 0, 3: 1, 63: MAX}, {i: 2 if i == 3 else i for i in range(1, 64)}]
    for d, s in [(0, 128), (65408, 0), (16400, 16528), (65280, 65408)]:
        check(3, d, MAX, [1] + [0] * 63 + mem[d+64:d+128], d)
        for right in states:
            src = frame(right)
            mem[s:s+128] = src
            check(4, d, s, src, d)
            for left in states:
                dst = frame(left)
                mem[d:d+128] = dst
                if right is None:
                    check(5, d, s, dst, 0)
                elif left is None:
                    check(5, d, s, src, 1)
                else:
                    common = dict(left.items() & right.items())
                    dst[1:64] = [int(item in common) for item in range(1, 64)]
                    check(5, d, s, dst, int(len(common) != len(left)))
    return count
