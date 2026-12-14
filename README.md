# Source Atlas

A static indexer for comparing software implementations across public source snapshots. Python 3.12+, standard library only. Run `python -m unittest` and use the manual Public corpus regression workflow to benchmark on pinned revisions. No model, source installation, target execution, writing to target repositories or scheduled runs.

The corpus contains public repository names and commits only. The benchmark checks archive handling, local name resolution, feature signal extraction and coverage accounting across languages. It reports per-revision failures explicitly. Passing CI means all revisions are accounted for, including failures. Inspect report.json.

Each batch emits summary JSONL and detail rows [repository, commit, path, SHA256, first signal lines, Python function count, Python parse error, up to 100 same-file name matches with call line, total matches]. Symbol matches can be shadowed. Signals include comments. Neither is proof of runtime behavior. The hashes identify files, not behavioral equivalence. Files over 750000 bytes, source beyond 160 MB per archive, archive downloads over 512 MiB and long scans have explicit limits. Unsupported extensions only contribute to file totals. Shards use two workers. Original source code is not redistributed.

Analyzer code is released under the MIT license. No rights to upstream software are granted.

Current manual workflow focuses on 93 no-read revisions from the first run. File type distributions distinguish unsupported formats from absent content. The original full suite is retained at a63b37f.
