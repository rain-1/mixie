# Packed evaluator native proof plan

1. Compile the existing wide-handle variant of `mvp/mixie.word`, preserving
   function ids 0 through 5. Append a no-argument Linux main at id 6.
   Require all seven survey entries to be real code.
2. Use a writable 16-word static. Place the initial program and data in
   its ELF initializer. Run dynamic recursion on a binary input, static
   recursion on a binary shape and evaluator recursion on both arms of a
   branch. Construct three new pairs. Use the returned handle to read
   the final pair and expose the left child as the exit code.
3. Prove the generated MIR implements the six effect equations for any
   relocated arena. Derive a bounded trace from the input, with every
   actual access below 16. Connect that trace to the tree interpreter.
4. Prove the Linux loader supplies those input words at every successful
   placement, with the input statics protected. Preserve a single-thread
   execution invariant through loads, stores, calls, returns and denied
   reservations. Establish safety even when the machine pauses.
5. Check every executable piece, discharge Rattle's safety premise, and
   prove the normal exit status for all modeled runs. Test the real ELF,
   reject corruptions, and recheck both kernels. Keep the arithmetic
   example as a regression test.

See [the checked example](../../PACKED_NATIVE.md) for results and limits.
