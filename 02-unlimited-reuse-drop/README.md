# When Unlimited Reuse Makes a System Solve Less

By Tyson Misson

A search experiment about saved shortcuts. Giving a search a shortcut it learned earlier does not automatically help it solve more tasks. Here, letting the search reuse its shortcut freely made it solve fewer tasks than it solved with no shortcut at all, and it spent more of its budget doing so. Limiting the reuse won most of that back, but not all of it.

Everything below comes from one recorded results file, `data.json`. Run `python3 -S verify.py` to recheck it. No installs needed.

## The setup in plain English

- The search builds small programs out of four basic steps. Each program transforms a short history of bits, and the goal on each task is to find a program that produces the right output.
- There are 113 target programs. The experiment runs 12 times (seeds). In each run the search first learns one shortcut: a pair of basic steps saved as a single new step. It then tries the other 112 targets. That gives 12 × 112 = 1,344 tasks per arm.
- Each task has a budget of 4,000 cost units. A task counts as solved only if the returned program matches the target on held-out checks, not just on the training examples. Cost here is a modeled step counter, not measured CPU time.
- Three arms try the same 1,344 tasks:
  - **Fixed toolkit**: only the four basic steps.
  - **Unlimited reuse**: the four basic steps plus the learned shortcut, which can be used freely.
  - **Capped reuse**: the same shortcut with a restriction on how it can be combined. In the recorded results, capped reuse never returned a program longer than 4 basic steps, the same limit as the fixed toolkit. Unlimited reuse returned 5 programs of 5 or 6 basic steps, and all 5 were wrong.
- Learning the shortcut cost 1,529 units across the 12 runs. That cost is the same for every arm and is not included in the totals below.

## Result: free reuse solved fewer tasks and cost more

| Arm | Solved (of 1,344) | Fit training, wrong on held-out | No program (budget used up) | Total cost | Cost per solved task |
|---|---:|---:|---:|---:|---:|
| Fixed toolkit | 1,197 (89.1%) | 117 | 30 | 1,799,647 | 1,503.5 |
| Unlimited reuse | 961 (71.5%) | 108 | 275 | 2,343,359 | 2,438.5 |
| Capped reuse | 1,124 (83.6%) | 116 | 104 | 2,087,974 | 1,857.6 |

Comparing the same tasks one by one:

| Comparison | Lost (solved before, missed after) | Gained | Net |
|---|---:|---:|---:|
| Unlimited reuse vs fixed | 240 | 4 | -236 |
| Capped reuse vs fixed | 77 | 4 | -73 |
| Unlimited reuse vs capped reuse | 163 | 0 | -163 |

What this shows:

- Unlimited reuse solved 236 fewer tasks than the fixed toolkit (1,197 → 961) and spent 543,712 more cost units.
- Capped reuse recovered 163 of the 236 lost tasks (961 → 1,124), but it still solved 73 fewer than the fixed toolkit and still cost more (2,087,974 vs 1,799,647). Even capped reuse was not free here.
- Every task capped reuse lost was also lost by unlimited reuse. Capped reuse never solved a task that unlimited reuse missed.
- Both reuse arms solved fewer tasks than the fixed toolkit on all 12 seeds.

### Where the shortcut did help

On tasks that both arms solved, the shortcut sometimes made the search cheaper:

| Comparison | Both solved | Reuse cheaper | Same cost | Reuse costlier |
|---|---:|---:|---:|---:|
| Unlimited reuse vs fixed | 957 | 224 | 60 | 673 |
| Capped reuse vs fixed | 1,120 | 228 | 60 | 832 |

So reuse was not useless. It sped up some tasks, but on most shared successes it cost more, and the tasks it lost outweigh the ones it gained.

## Where the losses came from

Almost every loss was a task the search ran out of budget on before it found a program that fit the training examples.

| Arm | Lost tasks | Returned no program | Returned a shortcut program that fit training but was wrong |
|---|---:|---:|---:|
| Unlimited reuse | 240 | 234 | 6 |
| Capped reuse | 77 | 73 | 4 |

By how hard the task was for the fixed toolkit:

| Fixed toolkit cost on the task | Tasks the fixed toolkit solved | Lost by unlimited reuse | Lost by capped reuse |
|---|---:|---:|---:|
| 0 to 1,000 | 590 | 1 (0%) | 0 (0%) |
| 1,000 to 2,000 | 306 | 5 (2%) | 1 (0%) |
| 2,000 to 3,000 | 185 | 137 (74%) | 4 (2%) |
| 3,000 to 4,000 | 116 | 97 (84%) | 72 (62%) |

The losses land almost entirely on tasks that were already close to the budget. Easy tasks were barely touched. Capped reuse held on to most tasks in the 2,000 to 3,000 band that unlimited reuse lost, but it still lost most of the tasks above 3,000.

By target depth (the shortest number of basic steps that builds the target):

| Depth | Tasks | Fixed | Unlimited | Capped |
|---|---:|---:|---:|---:|
| 0 | 12 | 12 | 12 | 12 |
| 1 | 48 | 48 | 48 | 48 |
| 2 | 120 | 120 | 120 | 120 |
| 3 | 336 | 324 | 323 | 324 |
| 4 | 828 | 693 | 458 | 620 |

All 4 gained tasks, 239 of the 240 unlimited-reuse losses, and all 77 capped-reuse losses are depth-4 tasks.

On the 1,069 unlimited-reuse tasks whose returned program did not contain the shortcut, the arm still spent 695,294 more units than the fixed toolkit, and none of those tasks was cheaper. The recorded flag only says whether the returned program contains the shortcut. It does not record which candidates were tried along the way, so this extra cost is not proof that unused shortcuts caused it.

## The 4 gained tasks are not 4 independent wins

Reuse solved 4 tasks the fixed toolkit missed. Each one has a twin task in the same seed:

| Rescued task (seed:target) | Twin task | Program the fixed toolkit returned | Program reuse returned |
|---|---|---|---|
| 0:93 | 0:66 | `shift and and and` | `and xor and and` |
| 3:102 | 3:98 | `and and xor not` | `and and not and` |
| 3:104 | 3:95 | `and xor not and` | `and not and and` |
| 7:97 | 7:65 | `shift and and xor` | `and and xor and` |

In the recorded results, each rescued task and its twin share the same returned programs, the same costs and the same candidate counts. The fixed toolkit returned the first program and reuse returned the second. On the rescued task the second program was the target; on the twin the first one was. All 4 twins are among the tasks reuse lost. So the 4 gains came with 4 matching losses, and they are not separate evidence that reuse tells these targets apart better.

## By seed

| Seed | Learned shortcut | Fixed | Unlimited | Capped |
|---|---|---:|---:|---:|
| 0 | xor and | 100 | 83 | 90 |
| 1 | xor xor | 107 | 88 | 102 |
| 2 | xor not | 107 | 87 | 97 |
| 3 | and not | 103 | 90 | 97 |
| 4 | shift shift | 100 | 78 | 97 |
| 5 | shift and | 105 | 80 | 102 |
| 6 | shift xor | 101 | 78 | 94 |
| 7 | xor and | 97 | 84 | 92 |
| 8 | and not | 83 | 70 | 81 |
| 9 | shift not | 100 | 77 | 92 |
| 10 | shift not | 104 | 80 | 97 |
| 11 | shift shift | 90 | 66 | 83 |

Each seed has 112 tasks.

## What this proves, and what it does not

What the recorded data supports:

- On these 1,344 tasks, under a 4,000-unit budget per task, letting the search reuse its learned shortcut freely cut solved tasks from 1,197 to 961 and raised total cost from 1,799,647 to 2,343,359.
- Capping the reuse brought solved tasks back to 1,124 and cost down to 2,087,974. That is still worse than the plain fixed toolkit on both counts.
- The damage fell on tasks that were already expensive for the fixed toolkit, and mostly showed up as running out of budget.

What it does not show:

- It does not show that learned shortcuts are bad in general. Reuse made 224 shared successes cheaper, and it can help on other task sets or with other budgets.
- The results show what happened, not the full mechanism. The original search code is not part of this package, so the exact rule behind "capped" is described only by what the recorded programs show.
- The flag for shortcut use only describes the returned program, not every candidate the search tried.
- Cost is a modeled counter, not CPU time or memory.
- The world is small: four basic steps, programs of a few steps, one learned shortcut per run.
- The 12 seeds share the same 113 targets, so they are not 12 fully independent experiments.

## Reproduce

```bash
python3 -S verify.py
```

`verify.py` uses only the Python 3 standard library. It:

1. Checks the file's SHA-256, the row count (4,032), the 1,344 tasks, the three arm names, and the 4,000 budget.
2. Checks that each seed leaves out exactly the target it learned as its shortcut, and that expanding the shortcut in each returned program gives the recorded program.
3. Recomputes solved, wrong, and no-program counts, total cost, and candidates tried for each arm.
4. Recomputes the paired lost and gained tasks for every pair of arms, and what happened on the lost tasks.
5. Recomputes the breakdowns by target depth, by fixed-toolkit cost, and by seed, the cost comparison on shared successes, and the 4 rescued tasks with their twins.

It prints summary tables and exits with code 0 when every check passes.

`data.json` sha256: `ee52443ba86575f03e7603c9d8e97168a64b4d56e33359dbaf4915a53dd96d7d`

`data.json` keeps its original archive field names untouched, so its SHA-256 stays authentic.
