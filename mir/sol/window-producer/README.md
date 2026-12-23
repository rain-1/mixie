# Reverse-window MIR producer

The producer handles Nonadjacent, Stair Cost, Take Ends of Pair, Segment
Products, Pair or Pay, Broken Bridge, Tilings With Holes, and Decode Digits.
It accepts schedule code 1 and a canonical recursive Words packet. The
shape check fixes the two recursive calls and their result registers. The
score check permits live input operands and scratch writes, and requires
each branch to reach a score return.

[Producer](src/Producer.antt) captures the singleton and general score
returns into local 16. The reverse scan then moves the old answer from 9
to 12, the new answer from 16 to 9, and the head from 5 to 6. The cursor
and remaining count bound the scan. [Cells](src/Cells.antt) supplies a MIR
scalar circuit for the two changed return fields. Its denotation theorem
relates the circuit to the numeric field computation used in assembly.

[Agreement.factory](src/Agreement.antt) specializes a Rattle MIR emitter
from the assembled stream. The emitted function takes an arena pointer,
the schedule code and an output capacity in words. It writes the output
starting at arena word 32768 and returns its word count. The emitted
store operands carry the serialized words. The guest does not require
the caller to stage a second copy of those words. Packet parsing and
assembly run during specialization.

[Emit](src/Emit.antt) proves that a rejected runtime schedule or insufficient
capacity returns zero with the arena unchanged. On the eight source
packets, [Agreement](src/Agreement.antt) proves that the successful
emitter's physical output bytes decode to the corresponding complete,
call-free rolling table. The rolling table inherits the original
source's conditional result and memory contract under the existing
slice and arithmetic premises.

From the repository root, with the sibling Rattle tools built, run

```sh
python3 -B mir/sol/window-producer/check.py
```
