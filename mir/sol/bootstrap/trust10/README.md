# Bootstrap trust policy

`policy.py` checks a two-generation synthetic bootstrap chain. Each candidate
supplies an execution observation. An independently pinned stock verifier
replays the candidate against the environment's fixed cases and checks the
claimed result. Admission requires both records. Generation two also requires
an accepted generation-one certificate.

## Replay

Run from the repository root with Python 3.9 or later.

```sh
d=mir/sol/bootstrap/trust10
python3 -B "$d/fixtures.py"
bundle=$(mktemp)
python3 -B "$d/fixtures.py" clean > "$bundle"
python3 -B "$d/policy.py" "$bundle"
python3 -B "$d/fixtures.py" copied-authorization > "$bundle"
python3 -B "$d/policy.py" "$bundle"  # exits 1
rm "$bundle"
```

The fixture command without an argument verifies both clean certificates and
all rejection controls. Pass a control name to emit its JSON bundle.

| Control | Rejection |
| --- | --- |
| `direct-self` | The candidate is its own verifier. |
| `transitive-self` | Generation three reuses the candidate from generation one through its parent lineage. |
| `candidate-alias` | Generation three uses another JSON encoding of generation one's program. |
| `missing-parent` | A referenced prior certificate is absent. |
| `stock-substitution` | A different binary has a valid content ID that disagrees with the environment pin. |
| `stock-tampering` | Different bytes are supplied under the pinned stock ID. |
| `certificate-tampering` | A certificate changes under its original content ID. |
| `copied-execution` | Execution evidence comes from a valid certificate for the same subject and generation in another environment. |
| `copied-authorization` | Authorization evidence comes from a valid certificate in another environment. |
| `wrong-execution-subject` | Execution evidence names an earlier subject. |
| `wrong-execution-generation` | Execution evidence names an earlier generation. |
| `wrong-authorization-execution` | Authorization binds an earlier execution record. |
| `wrong-authorization-parent` | Authorization omits the certificate's parent. |
| `execution-as-authorization` | An execution record is used in the authorization slot. |
| `false-observation` | The supplied output disagrees with independent replay. |
| `false-program-claim` | The claimed output is correct, but the candidate program computes a different value. |

## Trust base

[The local trust base](trust-base.json) pins the stock verifier for each approved
environment and lists its inputs and expected observations. The checker loads
that file from its own directory. The caller supplies only the bundle. SHA-256
addresses bind artifacts to exact bytes and bind evidence, certificates and
environments to canonical JSON. A distinct type prefix separates each record
kind. A parent always belongs to the immediately preceding generation. The
checker walks the parent chain, rejecting cycles and collecting the pinned
verifiers and accepted subjects that contribute to each new admission.
The fixture language requires canonical JSON candidate bytes. A revision is
part of the program's artifact identity, so distinct revisions may implement
the same addition.

The trusted components are the local trust base, the policy and its synthetic
replay implementation, the Python runtime and SHA-256 content addressing. The
stock byte strings are fixture identities. The trusted Python code implements
their replay over a small data language. Evidence hashes identify statements.
Admission comes from checking their bindings and recomputing the observation
under the pinned environment.

A deployment would provision reviewed stock executables, the policy and its
environment manifest through a trusted channel independent of the candidate.
The manifest should pin the stock binaries, dependencies, inputs and required
runtime configuration. The checker would verify the binaries it actually loads
and replay each observation with those provisioned tools. A deployment that
consumes recorded outcomes would need to authenticate independently issued
results against a separately provisioned authority. Candidate programs and
bundles would supply subjects and observations while the deployment controls the
admission decision and the trust base.
