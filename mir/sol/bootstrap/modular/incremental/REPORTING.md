# Incremental audit report parsing

The reader collects the public signatures, staged law signatures and verified item count in one traversal of the audit report. It requires the new and proved kernel markers, two module summaries with zero skipped statement and duplicate files, one item total, a passed verdict, and an axiom-free evidence row per requested statement. Identical signature rows can repeat. A second distinct signature for a requested name fails.

The benchmark used the stock and staged cold joint audit logs in scale-ref2. Each parser included opening, reading and decoding the log. The comparator ran the existing axiom and verdict checks, scale item extraction and both signature scans. It shared the initial read between the axiom and scale item checks. Each parser ran once to verify equal signature maps and counts and warm the files, followed by seven timed runs with alternating order on CPU 3. Times use process CPU time and include result equality checks. Kernel execution and report generation were outside the timed interval.

| Report | Modules | Items | Prior median CPU | Single-pass median CPU |
| --- | ---: | ---: | ---: | ---: |
| Stock cold | 177 | 11,563 | 1,205 ms | 230 ms |
| Staged cold | 180 | 11,635 | 1,210 ms | 230 ms |

Raw samples are in reporting.json.
