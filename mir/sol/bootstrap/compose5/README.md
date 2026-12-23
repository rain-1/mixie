# Concrete second and third projection equations

From the repository root, with the rebuilt bootstrap driver at
`out/sw4/driver` and `antt` and `antt-core` on `PATH`, run

```sh
python3 -B mir/sol/bootstrap/compose5/check.py "out/sw4/$(cat out/sw4/latest.txt)"
```

The checker reads a sealed run directory, verifies its artifact commitments,
and checks the generator and compiler closures against their actual source and
bound operand. It reruns native specialization for the generator, both direct
compilers, and all six direct targets. It applies the generator to the two
interpreter images and applies both sets of compilers to the six client programs.
Each replay output and each stored artifact enters AnTT as a word vector. The
kernels check their equalities and the two compiler agreements without axioms.

The generated module includes the direct packet certificates from
[checked5](../checked5/Packet.antt) under the B1 observation semantics in
[law5](../law5/Semantics.antt). For each client, the second and third projection
equations use the corresponding stage's packet equality and decoded instructions
to transport its observation to the certified target. The third equation also
uses the agreement between the generated and direct compilers. The resulting
equalities compare each compiled target with the source interpreter bound to
that client. They quantify over dynamic input, initial memory, read and write
slices, and B1 fuel. They cover the status, output count, return word and final
memory under the direct B1 interpreter. The certificate also carries a separate
validated-entry theorem for each of the six packets.

The proof covers these six client programs and their concrete stage artifacts.
The host performs native execution, closure validation, and image decoding.
The kernels establish equality for the supplied stage words, certify the
direct packet's request and serialization, and check its B1 behavior and the
projection equations. This audit assumes the host faithfully supplies the
replayed outputs and decoded stage data. It requires no general law for native
graph specialization.
