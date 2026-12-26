# Checked fold/map fusion

Load `mini-antt/compiler.ss` and then `mini-antt/fusion/pass.ss`. Pass
a closed named expression to `fuse-fold-map`. It returns checked nameless
core suitable for `compile-core`.

The pass recognizes a right fold with a literal curried Nat step over a Nat
map expressed as a right fold. The map starts from `(empty Nat)` and
its step prepends `(app f x)` without reading the list accumulator in
that application. It composes this application with the consumer step
and folds over the input list. The original source is checked first.
The transformed core is checked again and the original core is returned
if checking fails or its normalized type differs.

Run `scheme --script mini-antt/fusion/test.ss` from the repository root.
