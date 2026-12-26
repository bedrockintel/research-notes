# Research Notes

By Tyson Misson

These are self-contained computational research notes. Each note bundles its own raw data and a zero-dependency Python checker (`python3 -S verify.py`), so anyone can recheck the numbers without installing anything.

## Notes

| Folder | Title |
| --- | --- |
| [`01-shortcut-caching-and-support-filter/`](01-shortcut-caching-and-support-filter/) | *Caching a Shortcut, and Filtering Out Fake Matches* |
| [`02-unlimited-reuse-drop/`](02-unlimited-reuse-drop/) | *When Unlimited Reuse Makes a System Solve Less* |
| [`03-control-trap-and-baselines/`](03-control-trap-and-baselines/) | *When Beating the Baseline on Nearly Every Run Is Not Enough* |
| [`04-what-survives-a-computation/`](04-what-survives-a-computation/) | *What Survives a Computation?* |

## How to verify

Run the checker inside each folder. It needs only standard Python 3 and takes a few seconds.

```bash
cd 01-shortcut-caching-and-support-filter && python3 -S verify.py
cd ../02-unlimited-reuse-drop && python3 -S verify.py
cd ../03-control-trap-and-baselines && python3 -S verify.py
cd ../04-what-survives-a-computation && python3 -S verify.py
```

Each checker recomputes the headline numbers from the bundled raw files and confirms those files match their recorded SHA-256 hashes. If it prints `All checks passed.`, the numbers in that note match the data.
