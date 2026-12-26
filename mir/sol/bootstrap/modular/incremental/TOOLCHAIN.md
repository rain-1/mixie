# Incremental AnTT environment

Call `toolchain.verify()` before cache reuse. It compares current content to
`toolchain.json` and returns a SHA-256 key for the matched environment. A missing
input or changed environment raises `ValueError`.

The pin covers the PATH-selected stock `antt` and `antt-core` executables,
the ten stock project configuration files, their native and standard library
mounts, the native audit flags, and `modular/scale/pins.json`. Library identities
include relative entry names and file bytes, following symlinks. The environment
key is independent of working directory and absolute checkout location.
Project proof sources have their own cache identities.

For an intentional toolchain upgrade, review the binaries, project configs,
mounted library bytes and audit flags before recording a new inventory. Run
from the bootstrap directory with the reviewed binaries on PATH.

```sh
python3 -B -m unittest modular.incremental.test_toolchain
```
