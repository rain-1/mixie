# Project impact

`affected(projects, original)` accepts the prepared stock scale projects and
the `sources` map from the stock cold receipt. It hashes the current relative
`.antt` paths and contents using the scale workload's source identity. An
added, edited, or removed input invalidates its project. Every consumer of an
invalidated mount is also invalidated, with results in workload order.

The prepared projects must have disjoint canonical paths, ordinary source
directories, and the stock configurations with mounts wired to their prepared
targets. The toolchain mounts are fixed to the scale workload's configured
locations. The impact check assumes the caller has verified the environment
fingerprint for those shared libraries.
