# Which parts of a memo record does its address already tell us?

[Experimental pass](../../refinement/address.ss) · [Reproduction and tests](../../refinement/test-address.ss) · [Original search](../../REFINEMENT.md)

The [Lambweh flow analysis](https://github.com/rain-1/lambweh/blob/master/reports/138-lazy-flow.md) asks what every possible occupant of an address must satisfy. Here we turn that question around. Given a hit at a known address, which arguments can we recover without reading them from the record?

The existing Scheme compiler learns cache sites and keys from probes. It checks every varying live argument on a hit. For example, two different calls to `burst-chain` can have the same encoded address even though they describe different intervals. A simple calculation lets us omit one check while still rejecting collisions. A fixed point over recursive calls lets us omit more. This experiment preserves evaluation order, cache sites, keys and numeric addresses. It is an optional postpass on the compiler output.

## Three rules

1. **Cancel a coordinate.** For a given procedure the address is its ID plus a positive salt times a polynomial in radix 1,000,003. Its digits are selected arguments. If the address and all other digits agree, one remaining digit must agree as well. This works even for negative or fractional digits and even when one digit exceeds the radix. Omit the first key argument from the record and guard. Keep all other live checks, including arguments absent from the key.
2. **Merge equal arguments.** Partition each procedure's formals, initially placing them all together. For each incoming call split each class by the symbolic expressions passed at that site, treating caller formals in the same class as identical. Intern expression trees after resolving local bindings, preserving branch tests and both arms. Iterate until no class splits. The one external argument is the integer cursor zero. Induction on the concrete call history proves that every retained equality holds at procedure entry. Keep one representative per class. An omitted class occurring multiple times in the key has a positive sum of coefficients, so cancellation still applies.
3. **Recover the procedure ID.** In parallel, start by hypothesizing that all formals and procedure results are integers. Remove unsupported claims on each transition and result expression. Exact integer literals, size, integer arithmetic, bit operations on valid operands and conditionals with two integral branches support a claim. A read from the immutable input supplies no guarantee. The stable facts hold by induction on finite executions with the entry assumption, using already finished subcalls for result facts. If every cached procedure has only integral key digits, its ID is the address modulo the number of procedures. Drop all tags. A single cached procedure needs no tag either. Otherwise retain all tags.

An empty list marks a missing entry when tags are removed. A scalar result can be false, so testing its truth as a cache hit would be wrong. The guest hash table compares full exact keys inside buckets. Cancellation relies on equality of those keys. Equality of bucket hashes alone would be insufficient.

## Guest work

Run from the root with `scheme --script refinement/test-address.ss`. The script reopens the same 14 prior declines, rediscovers all six plans, and checks their unmodified costs against the saved baseline. The table uses the existing shared input at each task's own size. Each column includes earlier passes.

| Program | Original plan | Cancel | Merge equalities | Drop safe tags |
|---|---:|---:|---:|---:|
| prefix-repairs | 595,127 | 565,902 | 565,902 | 549,163 |
| merge-piles | 86,116 | 78,401 | 78,401 | 73,428 |
| burst-chain | 92,485 | 83,870 | 83,870 | 77,925 |
| palindrome-pieces | 122,697 | 113,617 | 113,617 | 107,843 |
| longest-palindrome | 165,496 | 157,372 | 157,372 | 152,776 |
| four-sum | 351,760 | 337,452 | 337,452 | 329,300 |
| Five identical lanes, length 10 | 53,892 | 50,497 | 39,617 | 38,232 |
| Hidden branch at 99 | 123,095 | 113,329 | 113,329 | 106,251 |
| Radix collision | 4,456 | 4,228 | 4,228 | 4,046 |
| Fractional collision between procedures | 8,849 | 8,393 | 8,393 | 8,393 |
| Key selector itself, eight features | 34,597 | 32,961 | 32,961 | 32,021 |

The six task savings range from 6.4% to 15.7%. Equalities saved no extra work on those six. They mattered for the deliberately redundant lanes in [the examples](../../refinement/examples.ss). The hidden branch increments two lanes differently on input 99. Their equality holds on the discovery probes but fails the static test, so the extra guard stays.

The selector is the Scheme program that solves the search's separating-set problem. We ran its compiled plan on four disjoint two-feature constraints. This measures one call to the selector and does not establish a faster end-to-end search.

## Why keep the tags sometimes?

The test has two helpers with distinct return rules and three procedures overall. Let $R=1{,}000{,}003$. The first helper's tuple $(1/(3R),1)$ has address $0+3(R/(3R)+1)=4$. The second helper's tuple $(0,1)$ has address $1+3(0+1)=4$. The retained digit is 1 in both. On `(1/3000009 0)`, forcing tag removal changes the correct answer $120000364/3000009$ to $20000062/1000003$. The integer analysis retains the tags.

## Scope

All 874 differential cases agreed with the reference evaluator or, for six selector cases using bit operations, its original guest procedure. We tested on tiamat with Chez Scheme 10.0.0. Work counts guest transitions and collection charges, excluding compilation time and integer bit costs. The final column includes a changed sentinel test when tags disappear. This is a local improvement on these inputs. The growth streams and the full 220-task score were not rerun. In particular, `prefix-repairs` still costs more than its original uncached source on the shared input.

Assumptions are those of the existing refinement pass, including pure terminating well-defined inputs with exact numbers and the existing guards correctly accounting for fixed or dead fields. The postpass depends on the current form of `rf-code` and is deliberately separate from the frozen compiler and replay manifests.
