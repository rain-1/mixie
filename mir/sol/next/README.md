# After the self-applied optimizer

These investigations start from the [checked optimizer](../../STACK.md)
at revision `a666e5c`. They preserve its ELF and distinguish what we
can prove about it from what we can observe on individual runs.

## Reproduction

Use the [pinned Rattle toolchain](../../README.md#reproduce) and run
the following commands from the Mixie root. The first builds the native
projects and shared libraries. A previously verified build can be reused.

```sh
make -C mir analyzer-native-verify
make -C mir next-check
```

## From depth to successful exit

[Stack audit · RIV-61](stack/README.md) examines the actual prologues
and call sites. Given the certified caller bound, the conservative
estimate at the call into the wrapper is 6,960 bytes of guard headroom
and 6,968 bytes of mapped space including scratch. The call graph
tightens these estimates to 5,552 and 5,560 bytes. These figures
exclude startup. They are disassembly estimates, not launch theorems.

[Termination · RIV-62](termination/README.md) proves a counterexample
to unconditional success at the MIR level. Even a successfully
initialized machine can refuse its first frame in two steps. The
corresponding native question requires a resource argument about
the generated code and the host. A separate fairness argument is
needed to exclude endless executions.

### Optional model experiment

Run `python3 -B mir/sol/next/launch.py /path/to/x86-run` with AnTT on
PATH. The driver compares the ELF with the normalized proof image, runs
a copy of those bytes as `./mixie` with only `LC_ALL=C` in the
environment, and distinguishes invalid launches from process exits.
Our [Lean compatibility build](../paths-native/README.md) gave the
following results. Step counts are observations for this environment.

| Placement seed | 0 MiB | 1 MiB | 8 MiB |
| --- | --- | --- | --- |
| 61 | Launch refused | Exit 0 in 1,878,080 steps | Exit 0 in 1,878,080 steps |
| 62 | Launch refused | Exit 0 in 1,878,104 steps | Exit 0 in 1,878,104 steps |

The zero-limit case is rejected by the runner before the program runs.
The other four runs returned empty stdout. They establish neither a
minimum stack limit nor universal termination.

## Observable input and output

[Output · RIV-63](output/README.md) serializes and checks the 384-byte
client result from a replay with the self-optimized shared library.
[Inputs · RIV-67](inputs/README.md) exercises the shared libraries with
two independent clients and checks a rejected ABI. The certified ELF
still embeds its client and tests the residual internally.

## Replay cost and algorithm discovery

[AnTT profile · RIV-66](profile/README.md) reduces the checker example's
dependency set from 3,654 to 1,513 items per kernel. The target module
still takes 322 kernel steps. The experiment changes only temporary
copies, and compares all 11 declaration hashes. The next test is to
measure how many of the full optimizer's dependencies can be avoided.

[Inversion counting · RIV-68](discovery/README.md) recognizes the
repository's quadratic pair-counting recursion and proposes a merge
sort that counts inversions in O(n log n) comparisons. The candidate
passed 3,283 cases. Installing it as a verified pass still requires the
merge invariant and a connection to MIR.

## Portable proof and audit

[Certificate · RIV-64](certificate/README.md) exports the ELF and its
AnTT source projects into a self-contained directory. The reviewed
export includes 3,532 manifest entries. The following pin identifies
this particular snapshot with Rattle
`3237c1496bb7566637d2bacf51c67d8c984d4e56`. It includes the verifier
and README, so even documentation changes can change the digest.
Use an independently trusted checkout for the pin and verifier.

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
work=$(mktemp -d)
checker=mir/sol/next/certificate/check.py
pin=655089daed201f481444ff1052e215f7e2bbc5ece16c2817c85aa0cd20150759
python3 -B "$checker" export "$work/bundle"
python3 -B "$checker" tamper-test "$work/bundle" --manifest-sha256 "$pin"
python3 -B "$checker" replay "$work/bundle" --manifest-sha256 "$pin"
```

[Audit · RIV-65](audit/README.md) demonstrates why provenance matters.
Changing both a file and its manifest passes an unpinned consistency
check. Keeping the original digest catches that change. The audit
also distinguishes the abstract machine's allowed frame refusal from
a failure witnessed on Linux.

## Recommended sequence

1. Prove a byte-by-byte encoding lemma for the 48 returned words and
   connect a bounded write loop to acknowledged output. Start with the
   existing fixed client so captured bytes have a known oracle.
2. In parallel, lift the disassembly estimate to a theorem about the
   generated guard checks and prove fair progress separately.
3. Generalize the second input only after specifying refusal and short
   read behavior. Compare the output against the two independent clients
   and the malformed ABI case.
