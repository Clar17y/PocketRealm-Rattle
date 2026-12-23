# Checking saved measurements

Run `python -B regen/results/check.py` or `python -B raid/results/check.py` to
validate the saved samples, grids, source lists and checksum formats and print
the statistics. Both accept a positional JSON path, such as
`python -B regen/results/check.py regen/results/replication.json`.
Add `--verify-sources` to require every listed file in the checkout to match
its recorded SHA-256.

Run `python -B evidence/check.py --verify-history` with the pinned commits
available locally. The audit compares each saved JSON file byte for byte with
its Git blob and checks each listed source against the blob at that same
commit. A shared file counts once per measurement. The report lists changed
or missing working sources once each. These differences are informational.
Missing history, altered results or invalid recorded sources fail verification.
The first spending measurement has no source manifest. The audit checks its saved JSON and the study build records against their pinned Git blobs without counting those as measured source references. Git must have a complete local copy of the pinned commits. The audit never fetches missing objects.
