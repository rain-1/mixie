# Joint object cache verification

Call `union({project_name: objects, ...})` with the raw objects maps from
reuse or prepare. Each map must be nonempty and give a lowercase SHA-256
digest per flat `.oantt` filename. A shared filename may appear in multiple
projects when each project claims the same digest.

Call `check(cache_path, expected)` on the completed cache with the combined
map. It compares all top-level object filenames and hashes every object.
Regular metadata and directories such as `records/` can coexist with the
objects. The check raises on discrepancies or a filesystem failure.
