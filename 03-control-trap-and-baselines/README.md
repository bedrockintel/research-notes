# When Beating the Baseline on Nearly Every Run Is Not Enough

By Tyson Misson

A learner can beat a neutral baseline on nearly every run, and beat a control with shuffled answers, and still be far behind a simple rule that never looked at a single answer. This page walks through that trap with one recorded experiment, and shows how to check the numbers yourself.

Run `python3 -S verify.py` to recheck everything that can be recomputed here. It uses only standard Python 3 and takes a few seconds. No installs needed.

## The setup in plain English

- Each test case is a candidate program that gives a yes/no answer at each of 64 positions. Somewhere among the positions it has not already checked, the candidate may be wrong.
- The task is to pick **one** unchecked position to look at first. If the candidate is wrong there, the mistake is caught straight away. That counts as a hit. If not, the question stays open.
- There are 4,241 test cases. In 9 of them the candidate is exactly right, so no first check can find a mistake. They are kept in the count.
- The experiment is repeated over 64 schedules. Each schedule draws its own training checks and its own random tie-breaking order. The schedules reuse the same related test cases, so they are repeated runs, not 64 independent experiments.
- Scores below are the average number of hits per schedule, out of 4,241. Higher is better.
- The **neutral choice** picks among the unchecked positions by the random tie order alone. It scores 1,259.84.

## The trap

A learner searched for a small rule about which position to check, using the answers it had seen during training. It had 28 simple building blocks and could combine two of them.

| Method | Mean hits | Share of 4,241 | Beat neutral (wins/ties/losses) |
|---|---:|---:|---:|
| Neutral choice | 1,259.84 | 29.71% | — |
| Search, answers withheld | 1,259.84 | 29.71% | 0/64/0 |
| Search, answers shuffled within each training case | 1,315.27 | 31.01% | 42/0/22 |
| Search, real answers | 1,495.84 | 35.27% | 63/0/1 |

Read on its own, this looks like learning:

- The real-answer search beat neutral by 236 hits on average, a gain of 18.73%.
- It beat the shuffled-answer search 51 times and lost 13 times. So the real answers did carry some useful signal beyond the shape of the training checks.

But "beat neutral" and "beat shuffled" only compare the learner with weak yardsticks.

## The zero-answer baselines

Each test case comes with a familiar base program, which the learner can see without checking anything. Three simple rules use only that base program and the positions already checked. None of them looks at any answer about whether the candidate is wrong.

- **base == 1**: prefer an unchecked position where the base program answers 1.
- **minority(base)**: among the unchecked positions, find whether the base program answers 1 or 0 less often, and prefer a position with that less common answer.
- **max diff-base neighbors**: prefer an unchecked position whose six neighboring positions (one bit of the position's address flipped) most often have a different base answer from its own.

| Method | Mean hits | Share of 4,241 | Beat the real-answer search (wins/ties/losses) |
|---|---:|---:|---:|
| Search, real answers | 1,495.84 | 35.27% | — |
| base == 1 | 1,726.83 | 40.72% | 60/0/4 |
| minority(base) | 2,061.55 | 48.61% | 64/0/0 |
| max diff-base neighbors | 2,119.80 | 49.98% | 64/0/0 |

All three zero-answer rules beat the neutral choice on all 64 schedules. Two of them also beat the real-answer search on all 64 schedules, and the best one scored 2,119.80 against 1,495.84. A learner can pass its usual controls and still lose clearly to a rule that learned nothing.

### Cases built on a base program not seen in training

Training used 31 cases built on 20 distinct base programs. Of the 4,241 test cases, 2,883 are built on a base program that was not among those 20. On those cases, the share of first checks that found a mistake was:

| Method | Hit rate on unseen-base cases |
|---|---:|
| Neutral choice | 31.56% |
| Search, answers shuffled | 32.68% |
| Search, real answers | 35.76% |

The real-answer search did better than neutral on these cases too. That is a real gain, but it does not change the comparison with the zero-answer rules above.

## What is recomputed

Recomputed by `verify.py` from the bundled files:

- The SHA-256 of each bundled file.
- Every first choice and hit for the neutral choice, the three searches (real, shuffled and withheld answers), and the three zero-answer rules, on all 4,241 cases and all 64 schedules. Each per-schedule score for the neutral choice and the searches is compared with the recorded score.
- All means, shares, schedule win/tie/loss records, and the unseen-base hit rates in the tables above.

The original run scored in the original coordinates, and separately confirmed that the scores survive renaming the coordinates (the position addresses were shuffled per case; the renaming keeps neighbors and tie order together, so it does not change any score). `verify.py` also scores in the original coordinates with the same tie stream, and its per-schedule scores match the recorded ones exactly.

`verify.py` replays and rescores the saved rules from `rules.json` rather than rerunning the two-step search that selected them.

## What this shows, and what it does not

What the data supports:

- On these 4,241 cases, the real-answer search beat neutral on 63 of 64 schedules and beat the shuffled-answer search on 51 of 64.
- On the same cases, simple rules that use no answers scored higher: 1,726.83, 2,061.55 and 2,119.80, against 1,495.84 for the real-answer search.
- So beating a neutral baseline, or a shuffled-answer control, is not enough to show that a learner gained something from the answers it saw. A zero-answer baseline built from the structure of the task belongs in the comparison.

What it does not show:

- It does not show that the search learned nothing. The real answers did help compared with shuffled answers.
- The zero-answer rules were picked with knowledge of this task's structure. They are a check on the learner, not a claim that they are the best possible method or that they were found without looking.
- The 64 schedules reuse the same test cases, so schedule counts are not independent replications.
- The task is synthetic: 64 yes/no positions, one first check, a small set of building blocks chosen by the experimenter.

## Reproduce

```bash
python3 -S verify.py
```

`verify.py`:

1. Checks the SHA-256 of `bank.json`, `familiar.json`, `rules.json`, `scores.json` and `audit.json`.
2. Rebuilds each test case from `bank.json` and `familiar.json`: the candidate, the true answers, the familiar base program, and the positions already checked.
3. Rebuilds the tie order for each schedule with the same random generator the recorded runs used, written in plain Python.
4. Applies each recorded search rule from `rules.json`, and each zero-answer rule, and counts hits.
5. Compares every per-schedule score with `scores.json`, checks the means in `audit.json`, and checks the headline figures.

It prints summary tables and exits with code 0 when every check passes.

File SHA-256:

- `bank.json`: `b616d29b99c31336b406ff7982494a8490c879dd639136ba6e912550e3dff210`
- `familiar.json`: `9256eb6af31d5811b7503746e4eeeca4c061086dc5efc2b8879b7a34cccc6ef0`
- `rules.json`: `3caace0bde29d9b9d9e12787fecd1fb1a4f20d9e06238fd453ba1924fc7def3a`
- `scores.json`: `e242f8e1597df1c22d7e844f2e11187b924f4be11feeec2f5092fd3b1d8f7741`
- `audit.json`: `bac7c3f9a8b0522cc93ea0ebe61454d58b8017f84e6421f60dfa9a978c4f43bb`

These five files are unchanged copies from the recorded offline archive of the 4,241-case experiment (archive SHA-256 `03a4598e4c3f16a520218282a3c5f83d1ed837261ba5d18c84cd2cc4a94781b4`). They keep their original archive field names (for example, `parent` is the neutral choice) untouched, so the SHA-256 hashes stay authentic.
