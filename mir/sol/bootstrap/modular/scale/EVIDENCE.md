# Scale evidence archive

Pass the ordered raw JSON rows and the calibrated `pins.json` object to
`evidence.validate(rows, pins)` before aggregating. The validator requires
four complete rounds of 16 rows each, ordered by round, arm and event as
specified in the protocol. It checks the CPU rotation, row schema,
positive integer measurements, generated-source hits, both reported
kernel names and counts and identities derived from the matching pins.

This offline check verifies the structure and consistency of the supplied
records. It cannot authenticate their origin, prove that invocations ran,
or produce a kernel verdict. In the live workload, each event checks its
source and elaborated object identities and runs both kernels on the
named proof obligations.
