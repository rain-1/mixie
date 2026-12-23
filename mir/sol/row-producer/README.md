# Checked rolling-grid code producer

The producer is a call-free MIR function that copies a staged postfix Words
image into the output half of an arena. Its two instantiations emit the
existing rolling-row tables for Paths and Delannoy. A caller stages the
selected template starting at word address 0 and reserves the output starting
at word address 32768. The MIR entry takes an unused first word argument and
an output capacity in words as its second argument. It returns the number of
words written. If the capacity is too small, it returns zero and preserves the
entire arena.

`Grid.staged-template` establishes the input relation for the concrete encoding
of either grid. `Grid.image-correct` proves that reading the number of words
actually returned by MIR at word address 32768 yields that encoding.
`Grid.output-table` decodes those bytes to the exact `Mixer.DPGrid.table`
certified for that grid. `Grid.outside` proves that all in-arena word reads
outside the output span agree with the input arena.

`Grid.verified` combines physical readback, strict frontend decoding, and
the existing DP simulation. It applies to a frontend-admitted source table
whose complete image matches the selected grid and to grid dimensions
satisfying `x + y ≤ 40`. It connects that input directly to the rolling
table decoded from the producer's actual output. The low-level producer
specializes only on the template length. The caller supplies the selected
template and the source-match evidence.

Run from the Mixie root with the sibling AnTT executables built:

```sh
python3 -B mir/sol/row-producer/check.py
```

The check elaborates in a fresh cache and requires axiom-free reports from
both kernels for the copy, insufficient-capacity, readback, decoding,
simulation, footprint, and concrete staging theorems.
