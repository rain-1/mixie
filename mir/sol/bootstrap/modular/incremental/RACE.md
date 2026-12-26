# Incremental object publication race tests

From the bootstrap directory containing the incremental implementation, run:

```sh
python3 -m modular.incremental.test_race -v
```

Set `OANTT_RACE_FIXTURES` to an existing compiler cache to use four distinct real
`.oantt` files. The test reads the originals and uses private copies. If the
variable is unset, it generates deterministic byte fixtures.

In each of three rounds, six independent publishers wait at their first rename
and then install overlapping digest sets. The shared digest starts with
truncated contents. The test verifies all final identities and alters each
restored copy to verify that the stored bytes are independent.

Another publisher pauses immediately after its first atomic rename. The parent
sends SIGKILL before the second rename and checks that restore returns only the
first verified object, even though the second object exists in staging and its
final path contains truncated bytes. A retry publishes the missing object.
The test models process interruption. It makes no claim about power-loss
durability or transaction-wide atomicity.
