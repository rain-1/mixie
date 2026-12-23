# B1 stack VM

`vm.py` exports `INTERPRETER`, a fixed B1 image with 875 serialized words, 12
static word slots, and two dynamic inputs. Put `bootstrap/semantics` on the Python
module path when importing it. Each client supplies six instruction pairs as
a flat list of words. In each pair the first word is the opcode and the second
is the operand. Only `PUSH` uses its operand.

The first input starts at the top of the stack and the second starts below it.
The stack retains two words. Pushing drops the deepest word and popping fills
the vacant deepest position with zero.

| Word | Opcode | Action |
| --- | --- | --- |
| 0 | `PUSH` | Push the literal operand. |
| 1 | `ADD` | Replace both words with their checked unsigned sum, padded with zero. |
| 2 | `LOAD` | Replace the top word with the read-span word at that offset. |
| 3 | `EMIT` | Buffer the top word for output and pop it. |
| 4 | `SKIP_ZERO` | Skip the next instruction if the top word is zero. |
| 5 | `RETURN` | Commit buffered output and return the top word. |
| 6 | `REFUSE` | Refuse execution. |

Unknown opcodes and running out of instruction pairs also refuse execution.
Load bounds, emission capacity, and checked addition follow the B1 execution
contract. An error leaves memory unchanged.

`oracle(program, dynamic, memory, read, write)` directly executes the client
against a Python stack and returns a `reference.Result`. The interpreter dispatch
uses only bound opcode words. The skip uses the top stack word.
