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


def branches(fn, words):
    """Vary the assignments in nested.word and reuse a deliberately dirty arena."""
    # The first branch tag in postfix order ends the final test of k.
    # Replace the tree that sets k. Check our encoding against the real fixture.
    suffix = words[:words.index(1) + 1]

    def assign(k):
        return [0, 8, 13, 8, 8 + k, 7, 8, 8, 7, 8, 3]

    def split(left, right, arg=1):
        return [0] + right + left + [22, 8 + arg, 6, 8, 8, 7, 1]

    def program(tree):
        return suffix + tree[1:] + words[-2:]

    original = split(assign(8), split(assign(7), assign(7), 2))
    need(program(original) == words, "nested fixture encoding changed")
    mem = Arena()
    ct.memset(mem, 0xA5, ct.sizeof(mem))
    count = 0

    def check(tree, fold=False, overflow=False):
        nonlocal count
        image = program(tree)
        mem[1:1 + len(image)] = image
        start = fn(mem, len(image), 3)
        count += 1
        need(mem[1:1 + len(image)] == image, f"split case {count} damaged input")
        if overflow:
            need(start == 0 and mem[16387] == 1, "missing frame overflow")
            return
        need(32768 <= start < 65536 and mem[16387] == 0, f"split case {count} failed")
        result = mem[start:]
        if fold:
            need(result.count(1) == image.count(1) - 1, "lost a common fact across arms")
        else:
            need(result == image, f"split case {count} retained a stale fact")

    def balanced(depth, mask):
        if not depth:
            return assign(7 + (mask & 1))
        half = 1 << (depth - 1)
        return split(balanced(depth - 1, mask), balanced(depth - 1, mask >> half))

    # Only two of the 256 assignments give all eight leaves the same value.
    for mask in range(256):
        check(balanced(3, mask), fold=mask in (0, 255))
    for side in range(2):
        tree = assign(8)
        for depth in range(1, 127):
            tree = split(tree, assign(7)) if (depth + side) % 2 else split(assign(7), tree)
            check(tree, overflow=depth == 126)
    return count
