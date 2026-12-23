# Frozen projection capacity checks

Run from the repository root with the SW4 artifacts and native driver already built.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 mir/sol/bootstrap/limits4/check.py
```

The check reads `out/sw4/s.bin` and `out/sw4/cogen.bin` without rebuilding them. It runs the frozen cogen graph on the five-slot interpreter image and compares the resulting compiler word for word with the native projection. It uses that compiler graph to compile and execute a client whose first instruction returns its input.

| Stage | Exact output words | Exact work words |
| --- | ---: | ---: |
| Cogen | 7,429 | 21,194 |
| Compiler | 1,293 | 3,899 |

The cogen output is a three-word closure header, the subject graph, and the prepared interpreter. The prepared interpreter contains five header words, the original image, and three words per static slot. The cogen work threshold comes from the bind guard in [project.rt](../futamura/project.rt).

The compiler output is a three-word residual header, the populated request, a variant length word, and the residual interpreter image. The first client instruction reaches five opcode checks, each shrinking a five-word branch to a three-word jump. Its two reachable static loads become same-width constants. The compiler work threshold comes from [template.rt](../template/template.rt) and includes the prepared request, a staged slice sized to the output, memo and binding vectors, fact rows, and the analysis queue.

With one word removed from output capacity only, each graph refuses with status 3. With one word removed from work capacity only, each refuses with status 6. The compiler also refuses a missing program word with status 1. `backend.apply` checks the reported used count and every canary word before surfacing these statuses. The compiler output-capacity case reaches the emitter after it has started staging the residual, so it checks whether that staged prefix leaks into caller output. Dropping the last word of either closure triggers framing rejection before graph execution.
