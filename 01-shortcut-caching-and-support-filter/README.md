# Caching a Shortcut, and Filtering Out Fake Matches

By Tyson Misson

A small search experiment about saved tools. Giving a search one real, useful shortcut does not automatically help it. What matters is what the shortcut costs to use, and whether the new matches it produces are real.

Everything below comes from one recorded results file, `data.json`. Run `python3 -S verify.py` to recheck it. No installs needed.

## The setup in plain English

- A program builds small formulas out of a number `n`, the constants 0, 1 and 2, and `+`, `-`, `*`, `/`. Formulas are at most 7 pieces long.
- Each formula is run on nine inputs, `n = 0` through `8`. The list of nine answers is its fingerprint. Two formulas with the same fingerprint count as the same pattern. Division only counts when it comes out a whole number, and `_` below means "undefined at this input".
- The shortcut is a saved function `A`. `A(n)` gives the triangular numbers: 0, 1, 3, 6, 10, 15, 21, 28, 36. It was supplied by hand. The search did not discover it.
- Three runs:
  - **Baseline**: no shortcut.
  - **Shortcut, uncached**: the shortcut is available, but every use re-runs the shortcut's own steps, and those steps count against the budget.
  - **Shortcut, cached**: the same shortcut, but its answers are saved and looked up.
- Budget: the uncached shortcut run was stopped at a cap of 8,000,001 steps. The other two ran until every formula had been tried.

## Result 1: the cost of the shortcut decides whether it helps

Patterns are sorted by how well they are supported on the nine inputs:

| Bucket | Meaning |
|---|---|
| total | changes with `n`, defined on all 9 inputs |
| high | changes with `n`, defined on 5 to 8 inputs |
| low | changes with `n`, defined on 1 to 4 inputs |
| const | same value wherever it is defined |

| Run | total | high | low | const | All distinct patterns | Steps used | Shortcut body steps | Ended |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Baseline | 199 | 106 | 315 | 125 | 746 | 5,102,164 | 0 | all formulas tried |
| Shortcut, uncached | 372 | 306 | 995 | 212 | 1,886 | 8,000,001 | 3,001,026 | hit the step cap |
| Shortcut, cached | 398 | 345 | 1,158 | 226 | 2,128 | 7,658,143 | 63 | all formulas tried |

(Each row also has 1 all-undefined pattern.)

What this shows:

- Caching worked as a cost saver. The uncached run spent 3,001,026 steps re-running the shortcut's body and ran out of budget before finishing. The cached run spent only 63 shortcut-body steps (across 9 cached evaluations, `memo_writes` = 9) and finished in 7,658,143 steps.
- The cached run found 398 fully supported patterns, against 372 uncached and 199 at baseline. Of those, 199 were not in the baseline at all, against 184 for the uncached run.
- **On this 9-point run the uncached shortcut did not fall below the baseline.** It still found more than the baseline (372 vs 199), even though it ran out of budget.

### Companion note: a separate run on a bigger grid (reported, not recomputed here)

A separate run on a two-variable grid with 81 points, under a fixed budget, is reported as:

| Run | Distinct patterns found |
|---|---:|
| Baseline | 1,443 |
| Shortcut, uncached | 1,310 |
| Shortcut, cached | 2,194 |

There the uncached shortcut fell below the baseline, and caching turned the same shortcut into a large gain. That companion data file was not available for this package, so `verify.py` does not recompute these three numbers. They are included because they are the clearest case of a shortcut that costs more than it gives back.

## Result 2: a support filter removes accidental matches

With the shortcut, 183 patterns got a shorter formula than the baseline could write. Many of them look like matches only because both formulas are undefined in most places on the nine inputs. To test them, both formulas were re-run on 12 outside points: `-5, -3, -2, 9, 10, 12, 1/2, 1/3, 2/3, 3/5, -3/4, 7/2`. On these points the arithmetic uses ordinary division and `A` works on fractions. If the two formulas disagree on any outside point, the match was accidental.

| Bucket | Shorter forms | Real | Accidental |
|---|---:|---:|---:|
| total | 52 | 52 | 0 |
| high | 7 | 7 | 0 |
| low | 82 | 55 | 27 |
| const | 42 | 24 | 18 |
| **All** | **183** | **138** | **45** |

The support filter keeps only the total and high buckets. That leaves 59 shorter forms, and all 59 are real (59/59). All 45 accidental matches sit in the low and constant buckets, which the filter drops. Dropping low and const removes all 45 accidental matches (27 in low + 18 in const), at the cost of also discarding 79 shorter forms that agreed on all 12 outside points (55 in low + 24 in const).

The same filter was applied to pairs of formulas that agree wherever both are defined but are undefined in different places:

| Run | Pairs before filter | Pairs after filter | Agree on all outside points |
|---|---:|---:|---:|
| Baseline | 8,085 | 59 | 59/59 |
| Shortcut, cached | 54,971 | 133 | 133/133 |

The filtered pairs from both runs add up to 59 baseline + 133 cached = 192 pairs, and all 192 agreed on the outside points (192/192 real, 0 accidental). Separately, all 59 filtered shorter forms were real too (59/59).

### Three accidental matches

Each pair below has the same fingerprint on the nine inputs, yet the two formulas differ on all 12 outside points.

| Baseline formula | Shorter formula with shortcut | Fingerprint on n = 0..8 | Why it matched |
|---|---|---|---|
| `2-(n-(2/n))` | `A(2/n)` | `[_, 3, 1, _, _, _, _, _, _]` | `2/n` is a whole number in 0..8 only at n = 1 and 2 |
| `(1-n)/(n+1)` | `A(1-n)` | `[1, 0, _, _, _, _, _, _, _]` | `1-n` is negative from n = 2 on, where `A` is undefined |
| `n/(n+(n-1))` | `A(A(A(A(n))))` | `[0, 1, _, _, _, _, _, _, _]` | nesting `A` four times grows past 8, where `A` is undefined |

By contrast, these are real compressions that hold off the grid too:

| Baseline formula | Shorter formula with shortcut | Fingerprint |
|---|---|---|
| `(n+(n*n))/2` | `A(n)` | `[0, 1, 3, 6, 10, 15, 21, 28, 36]` |
| `n+(n*n)` | `2*A(n)` | `[0, 2, 6, 12, 20, 30, 42, 56, 72]` |

## An honest split: not every "win" uses the shortcut on n

`A(2) = 3`, so a formula can get shorter just by writing `A(2)` in place of `1+2`. That saves one piece, but it does not use `A` as a function of `n`. Splitting the shorter forms:

| Bucket | Shorter forms | `A(constant)` alias | Genuine `A(expression with n)` |
|---|---:|---:|---:|
| total | 52 | 39 | 13 |
| high | 7 | 3 | 4 |
| low | 82 | 47 | 35 |
| const | 42 | 20 | 22 |
| All | 183 | 109 | 74 |

So of the 52 fully supported shorter forms, 39 are constant-alias rewrites such as `n+(1+2)` becoming `n+A(2)`, and 13 genuinely apply `A` to something involving `n`, such as `(n+(n*n))/2` becoming `A(n)`. The constant aliases are still real equalities (all 52 agree on the outside points). They just show a cheaper way to write a constant, not a new use of the shortcut.

## What this proves, and what it does not

What the recorded data supports:

- On this small search, saving a shortcut's answers instead of recomputing them cut its cost sharply (3,001,026 body steps down to 63) and let the search finish and find more fully supported patterns (398 vs 372).
- A simple support filter (keep patterns defined on at least 5 of the 9 inputs and not constant) removed every accidental match among the checked hits: 59/59 shorter forms and 192/192 filtered pairs (59 baseline + 133 cached) held up on the outside points.

What it does not show yet:

- The shortcut was supplied by hand. The search did not invent it or decide to cache it.
- The search space is a toy: formulas of at most 7 pieces over one variable.
- Matching fingerprints on nine inputs is not proof that two formulas are the same function. Agreement on 12 outside points is strong evidence, not a proof.
- Each record keeps the first shortest formula per fingerprint, not every formula.
- Only 13 of the 52 fully supported shorter forms use `A` on an expression involving `n`.
- The 81-point companion result (1,443 → 1,310 → 2,194) is reported from that run and is not recomputed by this package.

## Reproduce

```bash
python3 -S verify.py
```

`verify.py` uses only the Python 3 standard library. It:

1. Checks the SHA-256 of `data.json`, checks that the bucket counts of all three runs add up to each run's distinct-pattern count, and checks the headline arm counts (distinct patterns, fully supported patterns, high plus fully supported patterns, shortcut body steps and steps used) against the recorded values.
2. Re-evaluates all 183 shorter forms and all filtered pairs (59 baseline, 133 cached) from their formulas on the nine inputs, and compares them with the stored fingerprints.
3. Recomputes every bucket label from the fingerprints.
4. Splits the shorter forms into `A(constant)` and `A(expression with n)`.
5. Re-evaluates every shorter form and filtered pair on the 12 recorded outside points, and checks the three accidental matches above.

It prints summary tables and exits with code 0 when every check passes.

The per-run bucket counts are stored as totals. The file does not list every pattern in each run, so those counts are checked against the recorded values and the file hash, not rebuilt from scratch.

`data.json` keeps its original archive field names untouched, so its SHA-256 stays authentic.

`data.json` sha256: `1c5cfc06ea22d23aae0bce2c894c4a25b435e2328ea57638daf0fadb19348b80`
