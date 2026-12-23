# Mixie proof explorer

[Open the explorer](https://rain-1.github.io/rattle-mixie/explorer/).
The page shows the relocated client before and after optimization and
the entry code of the self-applied optimizer executable. The client
inputs drive an illustrative calculation in JavaScript. No user file
is executed or sent to a server.

From the repository root with the [native toolchain](../STACK.md)
available, run the following commands. The last argument points to an
explorer directory inside the Rattle Mixie website, next to its shared
style.css, fonts and logo. The generator needs GNU objdump.

```sh
make -C mir analyzer-native-verify
python3 -B mir/explorer/generate.py /path/to/rattle-mixie/explorer
```

The build checks both kernels and tests a mutated piece. The generator
independently normalizes Build.Checked.image and refuses a different
ELF. It embeds the reference bytes, disassembly, optimizer source,
client MIR and word streams in data.js.

Use the final stage to compare a file against this published snapshot.
To check independently against your own proof project, run
`python3 -B mir/sol/native-optimizer/verify-image.py --binary PATH`.
The [launch theorem](../sol/relocated-arena/loaded/src/Final.antt)
distinguishes the returned arena contents in MIR from the observable
process exit status.
