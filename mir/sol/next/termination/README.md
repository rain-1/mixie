# Termination of the self-applied optimizer

The exact ELF already has a source execution certificate and an ordinary-exit
theorem. The remaining target is eventual ordinary exit with code zero under
a fair modeled Linux run and a sufficient resource premise.

## Existing premises

1. [Final.execution](../../relocated-arena/loaded/src/Final.antt) constructs the
   wrapper path from each successful loader state. It accounts for 25 additional
   callers, both optimizer results, the client readback and clean final memory.
   [AnalyzerStack.ready](../../../native/AnalyzerStack.antt) and
   [SoloSafe.follow](../../../src/SoloSafe.antt) lift the path to a finite
   `Ready` rank over the launched MIR, including the entry call and frame
   reservation. `Ready` supplies both the rank `n` and `Good n`.
2. [Final.runs_as](../../relocated-arena/loaded/src/Final.antt) applies
   `Build.Checked.executable.is_executable.runs` to the exact file and the launch
   safety proof. It requires a valid launch, `IsHost`, `IsStart` for the file and
   launch, and a model allocator. `RunsAs.is_explained` works on individual
   reachable states. `RunsAs.is_allowed` works on a `Run-Fair`,
   `IsNeverKilled` execution and yields a truncated MIR explanation with
   `StartsIn`, `IsFair (in_calls hang)`, and a monotone, cofinal clock.
3. In the pinned Rattle checkout, `RattleBehavior.Proofs.Behavior.keeps_termination`
   uses clock cofinality to turn an unfinished executable run into a
   `NeverHalts` MIR run. The upstream example
   `compiler/backend/refinement/linux/tests/lemmas/Consequences.antt`
   contains the `ends_if_mir_does` proof pattern. It derives
   `IsNeverKilled` under the hypothetical always-unfinished process,
   excludes crashes via the explanation, and eliminates the truncation into
   a contradiction. This yields a negation of endlessness. A positive
   finite-time witness needs a constructive bound or a principle that
   turns that negation into existence.

## Two proof obligations

**Fair MIR progress.** Strengthen the running case of the
[SoloSafe](../../../src/SoloSafe.antt) step argument to preserve the explicit
rank through a pause and decrease it on every scheduled transition that
continues running. A `Good` world operation yields the continuation at the
predecessor rank for all request choices. Empty sleepers rule out wake-ups,
and the only possible scheduled thread is thread zero. The `Good` cases
exclude awaiting a platform reply, so `in_calls hang` never excuses that
thread. In `RattleMachine.Fairness`, `has_ended` exempts only non-main
threads. Thus even a clean main thread at its final return remains runnable.
Using `IsFair.to_threads`, wait until a scheduled step or an earlier rank
decrease. Induction on the rank rules out `NeverHalts`, including for runs
that may take a stack overflow transition. This argument needs only thread
fairness. `Exploring.antt` in the upstream behavior tests gives the analogous
finite-rank argument in `since` and `has_to_end`.

**Sufficient stack for the exact target.**
[Overflow.entry_overflow](src/Overflow.antt) derives a two-step path in the
actual optimized MIR from the initial main-thread configuration in an
awake world. The first step enters main. The second takes
`M.StepBy.exhausts` at its first `reserve for_frame`, before either lookup.
`Overflow.initialized_overflow` specializes the path to any successful MIR
memory initialization. The path is independent of launch stack size. It rules
out proving zero return for every fair ordinary MIR run from initialization.
The path also exposes the resource premise needed by a target theorem.

The source machine allows reservation failure without a byte bound and the
current refinement permits the target to exhibit that failure. The additional-caller budget is
a MIR depth bound. Converting it to a Linux limit requires compiled stack
costs and a reserve-success result. Upstream
`RattleBehavior.Budget.RuntimeConfig` and `Rattle.linux.specs.Settings.config_at`
describe the configured stack and overhead but supply no such implication.

A testable next theorem has two parts. First prove
`¬ NeverHalts run` for any fair run of the launched MIR from `StartsIn`,
using the rank obtained from `Final.ready` via `AnalyzerLaunch.started`.
Apply the cofinal explanation to derive
`¬ ((time : ℕ) → (run.state time).status ≡ none)` for the modeled ELF.
For ordinary exit, prove a target lemma that under an explicit stack
headroom bound every reached reservation along the certified wrapper path
takes its continuation. The bound must account for the emitted frame size
at each simultaneously live activation, startup and return machinery,
alignment and the required guard or probe room. State the modeled launch,
allocator and signal conditions under which it holds. Check the bound
against the exact compilation artifacts and reject a mutation that removes
a needed live frame from the sum. Combine the lemma with no external kill,
the fair progress result and `Final.normal_exit` to obtain eventual exit zero
with the intended constructive strength.

## Reproduce

Build the native project with `make -C mir analyzer-native-test` if needed.
With the pinned AnTT tools on `PATH`, run from the repository root:

```sh
python3 -B mir/sol/next/termination/check.py
python3 -B mir/sol/next/termination/check.py --kernels
python3 -B mir/sol/next/termination/check.py --model /path/to/x86-run
```

The optional run first compares the complete ELF to `Build.Checked.image`.
With seed 23 and the model's default 8 MiB stack it exited zero in 1,879,670
steps. This witnesses one modeled launch.
