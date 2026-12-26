# What Survives a Computation?

By Tyson Misson

Research Note 04. Interactive reader: [https://research-notes-nine.vercel.app/04](https://research-notes-nine.vercel.app/04)

The manuscript is titled *Exact Observability of Adjacent Products on a Zero-Padded Binary Register*. It studies a zero-padded binary register of width n, controlled by shift, adjacent XOR, adjacent AND and complement, starting from states whose final bit is zero. The question is how much of the starting state can still be recovered from what an observation shows, either at once or after further operations.

Two observations, AX and XAX, give identical output frequencies for uniform inputs. They still differ sharply in what later steps reveal.

## The theorems

1. **Theorem 1 (Matched Observations, Different Horizons).** On the final-zero starts, AX and XAX have the same fiber-size multisets at every positive width. For n ≥ 3, AX separates every start in 1 step, while XAX needs n − 1 steps. NAX also has horizon 1 for n ≥ 3.
2. **Theorem 2 (The Exact Partition Profile).** For n ≥ 4 and 1 ≤ d ≤ n − 3, the number of distinguishable classes of XAX on the final-zero starts is exactly C_d = 2^(n−1) − 2^(n−d−3). At depths n − 3 and n − 2 only the zero state and the leading unit vector remain together, and they split at depth n − 1.
3. **Theorem 3 (Optimal Trace Distinction).** For n ≥ 2, one preset run W = NX^(n−2) of n − 1 controls identifies every final-zero start from the XAX readings along the way. That length is optimal, even for adaptive protocols. For n ≥ 3, no fixed word of any length gives an injective terminal XAX reading.
4. **Theorem 4 (The Affine Update Obstruction).** For n ≥ 4 and B(y) = X^k(y) ⊕ v, no exact induced X-update exists on the final-zero starts using the observation X∘A∘B alone.
5. **Theorem 5 (The Suffix Congruence Classification).** On the full register, the equivalence relations preserved by each of shift, adjacent XOR, adjacent AND and complement are exactly the n + 1 common-suffix relations.

## Headline numbers at six bits

- Distinguishable classes of XAX over all words, depths 0 to 5: 12 → 28 → 30 → 31 → 31 → 32. The count stays at 31 from depth 3 to depth 4, then reaches 32.
- The only pair still together at depths 3 and 4: `000000` / `100000`.
- Distinct five-reading traces under the preset run NXXXX: 32 of 32 starts.
- Terminal XAX image sizes for the slices ending in 0 and in 1: 12 and 16.
- `000000` and `001100` share the same first and last XAX reading under NXXXX, but their readings at steps 2 and 4 differ.

These are finite-state observability statements, not a learning or reconstruction guarantee from a discarded state. Priority remains unestablished.

## Files

- `Manuscript-04.txt`: the full manuscript through Appendix A.
- `verify.py`: the six-bit checker.
- `six-bit.json`: the recorded six-bit companion data.
- `adjacent_products_reference_04.zip`: the reference package (`check_adjacent_products.py`, `adjacent_products_expected.json` and internal SHA-256 checksums), covering widths 1–12.

## Reproduce

Save `verify.py` and `six-bit.json` in one folder, then run:

```bash
python3 -S verify.py
```

It needs only standard Python 3 and no connection. It checks the digest of `six-bit.json`, all six-bit trajectories, intermediate calculations and class membership. A successful run ends with `All checks passed.`

For the reference package, extract the ZIP and run `python3 -S check_adjacent_products.py` with Python 3.10 or later, then compare its output with the included JSON. The finite checks cover widths 1–12. The proofs establish the general statements.

File SHA-256:

| File | SHA-256 |
| --- | --- |
| `Manuscript-04.txt` | `71636426d4721da84c77e2c5031f90162498b60f6343e58ecfddcb217d69f4e4` |
| `verify.py` | `d3ad50eac2c5cb775c8a3d95650564e315e2a417b5561beec15fce760be1d126` |
| `six-bit.json` | `b51238ef05c3e700e6cdf7781cb0229f03f09b8c9a525ed5a2eb5cf4a0aac7ad` |
| `adjacent_products_reference_04.zip` | `2fd2287ed717edf10c33d6467ea3c5cd8e7c4d8675304d33ba8718ff60c6b1e1` |
