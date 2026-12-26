"""Close an observed straight-line small-Nat step over a dynamic tail loop.

Only a matching pair of base/step equations in the original theory authorizes
the loop shape for this experiment. Keep these functions out of the checker.
"""

from plan import HERE, require, trace_rows

INFIX = {"MUL": "*", "ADD": "+", "MOD": "%", "DIV": "/", "SUB": "-"}
CHECK = """
abbrev pub check : (a b : ℕ) → Type 0
check a b = (i : 𝕀) → ℕ [ i = 0 ↦ a | i = 1 ↦ b ]
"""


def recover(log, paths, handlers):
    """Residualize successive frame writes. Do not copy the recorded seed."""
    candidates = []
    rows = list(trace_rows(log))
    for chain in paths:
        # A cycle can be hottest at any instruction. Rotate to the loop
        # boundary, then require a contiguous match in the actual trace.
        names = [handlers[h][0] for h in chain]
        if names.count("RECUR") != 1:
            continue
        start = names.index("RECUR") + 1
        path = chain[start:] + chain[:start]
        names = names[start:] + names[:start]
        if names[:3] != ["FORCE", "ENDS", "FORCE"] or names[-1] != "RECUR":
            continue
        if not names[3:-1] or not all(op in INFIX for op in names[3:-1]):
            continue
        samples = set()
        for i, (_, head, _, _) in enumerate(rows):
            if head != path[0]:
                continue
            trace = rows[i:i+len(path)]
            if [r[1] for r in trace] != path:
                continue
            operations = []
            previous = (path[2] >> 16) & 65535
            for op, (_, word, other, literal) in zip(names[3:-1], trace[3:-1]):
                require(word >> 32 == (previous << 2 | 1), "not a straight-line slot chain")
                require(other & 3 == 0 and literal & 1 == 1, "not a small constant")
                operations.append((op, literal >> 1))
                previous = word >> 16 & 65535
            samples.add(tuple(operations))
        if samples:
            require(len(samples) == 1, "ambiguous constants")
            candidates.append(samples.pop())
    require(len(candidates) == 1, "expected a single numeric loop")
    return candidates[0]


def equations(ops):
    expr = "x"
    for op, value in ops:
        expr = f"({expr} {INFIX[op]} {value})"
    return f"""
pub base-law : (x : ℕ) → check (walk 0 x) x
base-law x = λ _. x

pub step-law : (n x : ℕ) → check (walk (suc n) x) (walk n {expr})
step-law n x = λ _. walk n {expr}

abbrev pub residual : ℕ → ℕ → ℕ
residual zero x = x
residual (suc n) x = residual n {expr}

pub loop-law : (n x : ℕ) → check (walk n x) (residual n x)
loop-law zero x = λ _. x
loop-law (suc n) x = loop-law n {expr}
"""


def recover_bytes(log, handlers):
    """Propose one radix from a quotient and remainder feeding a list cell."""
    rows = list(trace_rows(log))
    radices = []
    pattern = ("DIV", "ENTER", "MOD", "HYP", "MAKE", "MAKE")
    for i, row in enumerate(rows):
        if row[1] not in handlers or handlers[row[1]][0] != "DIV":
            continue
        trace = rows[i:i + len(pattern)]
        if tuple(handlers.get(h, ("",))[0] for _, h, _, _ in trace) != pattern:
            continue
        operands = []
        for _, _, word, literal in (trace[0], trace[2]):
            require(word & 3 == 0 and literal & 1, "dynamic byte operation")
            operands.append(literal >> 1)
        require(operands[0] == operands[1], "inconsistent radix")
        radices.append(operands[0])
    require(len(radices) >= 16 and len(set(radices)) == 1, "no unique byte loop")
    return radices[0]


def byte_equations(radix):
    return (HERE / "ByteLaw.antt.in").read_text().format(radix=radix)


def rust_cli(body):
    return """// Generated for a proved recurrence shape. Runtime arguments remain unknown.
use antt_judge::mixie_ops::*;
use std::io::{self, BufRead};

#[inline(never)]
""" + body + """

fn main() {
    for line in io::stdin().lock().lines().map_while(Result::ok) {
        let mut args = line.split_whitespace();
        let result = match (args.next(), args.next(), args.next()) {
            (Some(n), Some(x), None) => n.parse().ok().zip(x.parse().ok())
                .and_then(|(n, x)| residual(n, x)),
            _ => None,
        };
        match result {
            Some(value) => println!("{value}"),
            None => println!("fallback"),
        }
    }
}
"""


def standalone(ops):
    calls = "\n".join(f"        x = short_answer({op}, x, {value})?;" for op, value in ops)
    return rust_cli("""fn residual(n: u64, mut x: u64) -> Option<u64> {
    if n > 1_000_000 || x > u64::MAX >> 1 { return None; }
    for _ in 0..n {
""" + calls + """
    }
    Some(x)
}
""")


def byte_loop(radix):
    return rust_cli(f"""fn residual(n: u64, mut x: u64) -> Option<String> {{
    use std::fmt::Write;
    if n > 4096 || x > u64::MAX >> 1 {{ return None; }}
    let mut out = String::with_capacity(n as usize * 2);
    for _ in 0..n {{
        let b = u8::try_from(short_answer(MOD, x, {radix})?).ok()?;
        write!(&mut out, "{{b:02x}}").ok()?;
        x = short_answer(DIV, x, {radix})?;
    }}
    Some(out)
}}
""")


def expose(ops):
    names = ", ".join(sorted(set(op for op, _ in ops)))
    return f"\n#[doc(hidden)]\npub mod mixie_ops {{ pub use crate::native::{{short_answer, {names}}}; }}\n"
