# Prepared B1 requests

From `mir/sol/bootstrap`, run `python3 -B templatelaw5/check.py DIRECTORY`
with `antt` and `antt-core` on PATH. Supply a sealed run directory with the
accumulator and stack fixtures from `make -C mir source-futamura`. Use a writable temporary directory.

The Rattle template stores the B1 header and interpreter image followed
by one `[slot, 1, 0]` row per static word. Compilation copies the prepared
request and replaces the last word of each row with the corresponding
client word. AnTT proves that this produces the same request as writing a
direct B1 packet for every client of the required arity. Congruence gives
equal results for a shared emitter supplied with the same remaining inputs.

The checker verifies the sealed store and extracts the prepared payloads
from both generated compilers for each interpreter. AnTT checks each payload
against the preparation model and instantiates the binding theorem for its
concrete serialized words. It also checks the B1 requests embedded in the
six frozen first-projection residuals and compares them with the requests
embedded in the matching second- and third-projection residuals.

The checked equality is at the word-list level. The Python verifier decodes
the little-endian artifacts, checks closure and residual framing, extracts
requests, and supplies concrete literals to AnTT. The general law relies on
the correspondence between the Rattle copy and overwrite loops and the
AnTT word-list definitions. The Rattle compiler, the B1 emitter, capacity
and fuel behavior, and the graph bodies are outside this proof. Store
commitments check consistency with the supplied manifest. The same template
and request shape checks also apply when the artifacts have been resealed.
