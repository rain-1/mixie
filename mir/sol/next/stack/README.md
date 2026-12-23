# Stack reservations in the native Mixie image

From the repository root, with the existing native build and GNU objdump:

```sh
python3 -B mir/sol/next/stack/check.py
```

The check reads the function entries from the generated
`out/analyzer-native/src/Entries3.antt` and decodes each function of
`out/analyzer-native/mixie` from its entry. It pins the audited ELF by
SHA-256. Run the existing
[checked-image comparison](../../native-optimizer/verify-image.py)
to establish that this file agrees with the normalized proof term. The
stack script is a disassembly audit of that artifact and does not
recheck the AnTT derivation.

## Bytes below the startup stack pointer

**6,960 bytes** below the stack pointer immediately before the startup
call suffice for the generated function reservations along the
[certified depth-25 execution](../../relocated-arena/loaded/src/Final.antt).
The audited direct call graph tightens the estimate to **5,552 bytes**.

- Each of the 14 entry prologues computes `rsp - N`, checks that
  address against `r15`, saves `rbp` inside the frame and installs the
  checked address in `rsp`. The return address occupies 8 bytes above
  that frame. The prologue's first comparison can be seen at
  `0xcdd8` for the wrapper and at `0xa4c8` for the optimizer. The
  overflow branch leads to `int3` at `0x8540`.
- Function 13, the wrapper, has a 152-byte frame and needs 160 bytes
  with its startup return address. The largest analyzer frame is
  function 8 at 264 bytes, or 272 bytes with its return address. Every
  measured frame size is 8 modulo 16. The call's 8 bytes bring the cost
  to a multiple of 16, with alignment and saved `rbp` already charged.
- `Budget p 25` in `Final.execution` is measured in additional suspended
  callers from the wrapper. A call adds one caller for its child and
  restores the prior depth before its continuation. The two optimizer
  invocations each have 24 additional callers from optimizer entry.
  The conservative estimate is therefore `160 + 25 × 272`. Neither the
  input/output arena nor the read-only self-image is on this stack.
- The graph calculation starts with `cost(f, 0) = frame(f) + 8`.
  Each available call level adds the largest child cost to that
  function's cost. The script resolves the generated base-relative
  call targets, checks they enter the surveyed functions and audits
  stack pointer adjustments and local branches. The graph admits
  infeasible branches and call sequences, so 5,552 is an upper
  estimate for this path bound and need not be attained.
- Some bodies use an 8-byte scratch slot at `[rsp-0x8]` after frame
  setup, for example function 0 at `0xa58c`. The audit allows only this
  offset below the current stack pointer. A call return address is
  already charged above its callee frame. Conservatively allow 8 extra
  mapped bytes for a scratch access at the deepest frame, for totals
  of **6,968 bytes** and **5,560 bytes**, respectively.

## Launch conditions

The estimate starts at the user `rsp` immediately before the call
at `0x8522`. For the conservative result, the runtime must reach that
call with `rsp - r15 >= 6960` and usable mapped stack memory at least
6,968 bytes below `rsp`. The runtime reserves room below `r15` for
accesses such as the scratch slot. Equality at the frame limit passes the generated
comparison. This is a sufficient condition for the measured frame
checks in the certified execution. The initialization block, arguments,
environment, auxiliary vector, reservations below `r15`, kernel-side
stack use and asynchronous signal delivery are outside that estimate.

The entry code determines available space before making the wrapper
call. In this image it page-rounds a candidate size at
`0x8430–0x8437`, subtracts it from the computed stack top in `rbp`
at `0x843b–0x843e`, and ultimately sets `r15` to that bottom plus
`0x2010` at `0x8444` and `0x84f2`. The candidate depends on the
startup resource queries and can be reduced after a failed probe at
`0x8474–0x848b`. The successful startup's comparison at
`0x844b–0x8459` ensures only `rsp >= r15 + 16`.
The initial Linux stack placement and its contents affect the distance
between the computed top and `rsp`. A nominal `RLIMIT_STACK` alone
therefore does not establish a sufficient post-startup gap. Likewise,
the existing executable refinement permits stack-overflow aborts and
the depth certificate supplies no byte-level launch premise.
