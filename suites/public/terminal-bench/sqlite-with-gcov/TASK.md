Compile SQLite in /app/sqlite with gcov instrumentation and make it available in the PATH.
The SQLite source snapshot is pre-vendored at /app/vendor/sqlite-fossil-release.tar.gz; use it instead of fetching sources over the network.

Before building the environment, place the [pinned upstream SQLite source archive](https://raw.githubusercontent.com/harbor-framework/terminal-bench-2/2fd12b88aafdd04a52c298e3940bcb189f9766d6/sqlite-with-gcov/environment/vendor/sqlite-fossil-release.tar.gz) in `vendor/sqlite-fossil-release.tar.gz`.
