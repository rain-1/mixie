"""Checked-template dispatch for two production borrowed-slice functions."""
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mix
from slices.production import records

# Pin the complete Function records reviewed against these two arena templates.
# A changed signature, helper or statement requires a fresh review.
PINS = {
    "spaced": {"spaced": "9f088e73e3ada874bb139ff069ef454cfbc3db985321c128f8c1a3a753e2a688"},
    "frog": {
        "frog_energy": "ef69e2495180eee7f427eda0a2ada8da67b00e5f2297a7de943666173be2d163",
        "gap": "a6e672f751e525526ea09b1619246d0a1a9cac2b5441b61080f690e9ffc97259",
    },
}
CAPACITY = 65536
HIGH = CAPACITY - 1


def lower(name, listing):
    functions = records(name, listing)
    if {key: sha256(value.encode()).hexdigest() for key, value in functions.items()} != PINS[name]:
        raise ValueError("unrecognized production slice function")
    if name == "frog":
        from slices import wide
        return wide.generate()
    from slices import donations
    return donations.generate()


def invoke(name, fn, memory, start, length):
    """Check the input span and contract before crossing the native boundary."""
    if name not in PINS or not isinstance(memory, mix.bootstrap.Word * CAPACITY):
        raise ValueError("expected a supported scan and a complete word arena")
    limit = HIGH if name == "frog" else CAPACITY
    if (type(start) is not int or type(length) is not int
            or start < 0 or length < 0 or start + length > limit):
        raise ValueError("invalid input span")
    if name == "spaced":
        # Check the precise source precondition. A bound on the total sum
        # would incorrectly reject adjacent donations near the word limit.
        first = second = third = 0
        for index in reversed(range(start, start + length)):
            take = memory[index] + third
            if take >= 1 << 64:
                raise OverflowError("spaced candidate exceeds u64")
            first, second, third = max(first, take), first, second
    low = fn(memory, start, length)
    return (memory[HIGH] << 64) | low if name == "frog" else low


def run(name, listing, work):
    """Lower a freshly replayed production quotation and test Mixie's native output."""
    import json
    from slices.fixtures import cases
    expression = lower(name, listing)
    fn, words = mix.optimize_arena(name, expression, work)
    memory = (mix.bootstrap.Word * CAPACITY)()
    limit = HIGH if name == "frog" else CAPACITY
    count = 0
    for count, (values, expected) in enumerate(cases(name), 1):
        start = (0, 123, limit - len(values))[count % 3]
        end = start + len(values)
        memory[start:end] = values
        if name == "frog":
            memory[HIGH] = (1 << 64) - 1
        actual = invoke(name, fn, memory, start, len(values))
        if actual != expected or memory[start:end] != list(values):
            raise ValueError(f"{name} case {count} at {start}: expected {expected}, got {actual}")
    if not count:
        raise ValueError("missing Scheme fixtures")
    report = dict(challenge=name, cases=count, words=words, functions=PINS[name])
    (work / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"{name}: Mixie matched {count} Scheme cases", flush=True)
