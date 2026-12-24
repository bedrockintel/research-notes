#!/usr/bin/env python3
"""Recheck every number in README.md from data.json. Python 3 standard library only.

Usage:  python3 verify.py        (or: python3 -S verify.py)
Exit code 0 means every check passed.
"""
import collections
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data.json')
EXPECTED_SHA256 = 'ee52443ba86575f03e7603c9d8e97168a64b4d56e33359dbaf4915a53dd96d7d'

ARMS = ['fixed', 'reuse', 'reuse_capped']
LABEL = {'fixed': 'Fixed toolkit', 'reuse': 'Unlimited reuse', 'reuse_capped': 'Capped reuse'}
SHORTCUT = 'M'  # token used in a returned program's syntax for the saved shortcut

failures = []


def check(ok, label):
    if not ok:
        failures.append(label)
    return ok


def table(header, rows):
    rows = [[str(c) for c in r] for r in rows]
    widths = [max(len(header[i]), *(len(r[i]) for r in rows)) for i in range(len(header))]
    def line(cells):
        out = []
        for i, c in enumerate(cells):
            out.append(c.ljust(widths[i]) if i == 0 else c.rjust(widths[i]))
        return '  '.join(out)
    print(line(header))
    print('  '.join('-' * w for w in widths))
    for r in rows:
        print(line(r))


def commas(n):
    return '{:,}'.format(n)


def outcome(x):
    if x['heldout_exact']:
        return 'solved'
    if x['training_pass']:
        return 'wrong'
    return 'none'


def main():
    raw = open(DATA, 'rb').read()
    sha = hashlib.sha256(raw).hexdigest()
    print('data.json sha256: %s' % sha)
    check(sha == EXPECTED_SHA256, 'data.json sha256 differs from the recorded original')
    d = json.loads(raw)
    rows = d['rows']
    acq = d['acquisitions']
    budget = d['budget']

    # ---- structure -------------------------------------------------------
    check(sorted(d.keys()) == ['acquisitions', 'budget', 'depth_counts', 'rows', 'seed_count', 'target_count'], 'unexpected top-level keys')
    check(budget == 4000, 'budget is not 4000')
    seeds = sorted(set(x['seed'] for x in rows))
    check(seeds == list(range(d['seed_count'])) and len(seeds) == 12, 'seed list mismatch')
    check(d['target_count'] == 113, 'target_count is not 113')
    modes = collections.Counter(x['mode'] for x in rows)
    check(sorted(modes) == sorted(ARMS), 'unexpected arm names: %s' % sorted(modes))
    for m in ARMS:
        check(modes[m] == 1344, 'arm %s does not have 1344 rows' % m)
    check(len(rows) == 4032, 'row count is not 4032')

    tasks = collections.OrderedDict()
    for x in rows:
        tasks.setdefault((x['seed'], x['target']), {})[x['mode']] = x
    check(len(tasks) == 1344, 'unique (seed, target) tasks is not 1344')
    check(all(sorted(v) == sorted(ARMS) for v in tasks.values()), 'some task is missing an arm')
    for s in seeds:
        tg = set(k[1] for k in tasks if k[0] == s)
        check(len(tg) == 112, 'seed %d does not have 112 tasks' % s)

    # the one target left out of each seed's task list is that seed's learned shortcut
    target_prog = {}
    for x in rows:
        target_prog.setdefault(x['target'], tuple(x['target_program']))
    check(all(target_prog[x['target']] == tuple(x['target_program']) for x in rows), 'target id maps to more than one program')
    check(len(target_prog) == 113, 'not 113 distinct targets')
    shortcut = {}
    for a in acq:
        shortcut[a['seed']] = tuple(a['macro'])
        check(a['teacher'] == a['macro'], 'seed %d: learned shortcut differs from its teacher' % a['seed'])
        check(a['heldout_exact'] is True, 'seed %d: learned shortcut failed held-out check' % a['seed'])
        missing = set(range(113)) - set(k[1] for k in tasks if k[0] == a['seed'])
        check(len(missing) == 1 and target_prog[missing.pop()] == tuple(a['teacher']),
              'seed %d: left-out target is not the learned shortcut' % a['seed'])
    check(len(acq) == 12, 'not 12 acquisition records')
    acq_cost = sum(a['cost'] for a in acq)
    check(acq_cost == 1529, 'acquisition cost total is not 1529')

    # consistency of flags and fields
    for x in rows:
        check(not (x['heldout_exact'] and not x['training_pass']), 'held-out exact without training pass')
        check((x['program'] is None) == (not x['training_pass']), 'program null does not match training failure')
        check((x['syntax'] is None) == (x['program'] is None), 'syntax null does not match program null')
        check(x['uses_macro'] == (x['syntax'] is not None and SHORTCUT in x['syntax']), 'uses_macro flag mismatch')
        check(x['cost'] <= budget, 'cost above budget')
        check(x['min_depth'] == len(x['target_program']), 'min_depth differs from target program length')
        if x['program'] is None:
            check(x['cost'] == budget, 'task with no program did not use the full budget')
    # expanding the shortcut token in the syntax must give the recorded program
    for x in rows:
        if x['syntax'] is None:
            continue
        expanded = []
        for t in x['syntax']:
            expanded += list(shortcut[x['seed']]) if t == SHORTCUT else [t]
        check(expanded == x['program'], 'syntax expansion mismatch at seed %d target %d %s' % (x['seed'], x['target'], x['mode']))
    maxlen = {m: max(len(x['program']) for x in rows if x['mode'] == m and x['program'] is not None) for m in ARMS}
    check(maxlen == {'fixed': 4, 'reuse': 6, 'reuse_capped': 4}, 'max expanded program lengths differ: %s' % maxlen)
    longer = [x for x in rows if x['program'] is not None and len(x['program']) > 4]
    check(len(longer) == 5 and all(x['mode'] == 'reuse' and not x['heldout_exact'] for x in longer),
          'programs longer than 4 steps are not the 5 expected unlimited-reuse misses')

    print()
    print('SETUP')
    print('  %d rows = %d tasks x %d arms; %d seeds x 112 targets (each seed leaves out the one target it learned as its shortcut)'
          % (len(rows), len(tasks), len(ARMS), len(seeds)))
    print('  budget per task: %s cost units; shortcut learning cost, all 12 seeds: %s (charged once, same for every arm)'
          % (commas(budget), commas(acq_cost)))
    print('  longest returned program, expanded to basic steps: fixed %d, unlimited %d, capped %d'
          % (maxlen['fixed'], maxlen['reuse'], maxlen['reuse_capped']))

    # ---- per-arm totals --------------------------------------------------
    stats = {}
    for m in ARMS:
        R = [x for x in rows if x['mode'] == m]
        oc = collections.Counter(outcome(x) for x in R)
        stats[m] = dict(solved=oc['solved'], wrong=oc['wrong'], none=oc['none'],
                        cost=sum(x['cost'] for x in R), cand=sum(x['candidates'] for x in R),
                        macro=sum(x['uses_macro'] for x in R))
    exp = {'fixed': (1197, 117, 30, 1799647, 155114, 0),
           'reuse': (961, 108, 275, 2343359, 198977, 275),
           'reuse_capped': (1124, 116, 104, 2087974, 227073, 270)}
    for m in ARMS:
        got = tuple(stats[m][k] for k in ['solved', 'wrong', 'none', 'cost', 'cand', 'macro'])
        check(got == exp[m], '%s totals differ: %s vs %s' % (m, got, exp[m]))
        check(stats[m]['solved'] + stats[m]['wrong'] + stats[m]['none'] == 1344, '%s outcomes do not add to 1344' % m)

    print()
    print('RESULTS BY ARM (1,344 tasks each)')
    table(['arm', 'solved', 'solved %', 'fit training, wrong', 'no program (budget used up)', 'total cost', 'cost per solved', 'candidates tried', 'returned shortcut'],
          [[LABEL[m], commas(stats[m]['solved']), '%.1f%%' % (100.0 * stats[m]['solved'] / 1344), stats[m]['wrong'], stats[m]['none'],
            commas(stats[m]['cost']), '%.1f' % (stats[m]['cost'] / stats[m]['solved']), commas(stats[m]['cand']), stats[m]['macro']] for m in ARMS])

    # ---- paired flips ----------------------------------------------------
    def flips(a, b):
        lost = [k for k, v in tasks.items() if v[a]['heldout_exact'] and not v[b]['heldout_exact']]
        gained = [k for k, v in tasks.items() if not v[a]['heldout_exact'] and v[b]['heldout_exact']]
        return lost, gained

    lost_u, gain_u = flips('fixed', 'reuse')
    lost_c, gain_c = flips('fixed', 'reuse_capped')
    lost_cu, gain_cu = flips('reuse_capped', 'reuse')
    check((len(lost_u), len(gain_u)) == (240, 4), 'unlimited vs fixed flips differ')
    check((len(lost_c), len(gain_c)) == (77, 4), 'capped vs fixed flips differ')
    check((len(lost_cu), len(gain_cu)) == (163, 0), 'unlimited vs capped flips differ')
    check(set(lost_c) <= set(lost_u), 'capped losses are not a subset of unlimited losses')
    check(gain_u == gain_c, 'the rescued tasks differ between the two reuse arms')
    for a, b, lost in [('fixed', 'reuse', lost_u), ('fixed', 'reuse_capped', lost_c)]:
        check(stats[a]['solved'] - len(lost) + len(flips(a, b)[1]) == stats[b]['solved'], 'flip arithmetic does not reconcile for %s' % b)

    print()
    print('PAIRED TASK-BY-TASK COMPARISON (same 1,344 tasks)')
    table(['comparison', 'lost (solved before, missed after)', 'gained', 'net'],
          [['Unlimited reuse vs fixed', len(lost_u), len(gain_u), len(gain_u) - len(lost_u)],
           ['Capped reuse vs fixed', len(lost_c), len(gain_c), len(gain_c) - len(lost_c)],
           ['Unlimited reuse vs capped reuse', len(lost_cu), len(gain_cu), len(gain_cu) - len(lost_cu)]])

    # what happened on the lost tasks
    print()
    print('WHAT HAPPENED ON THE LOST TASKS')
    lrows = []
    for b, lost in [('reuse', lost_u), ('reuse_capped', lost_c)]:
        c = collections.Counter((tasks[k][b]['program'] is None, tasks[k][b]['uses_macro'], tasks[k][b]['training_pass']) for k in lost)
        none = c[(True, False, False)]
        wrong_macro = c[(False, True, True)]
        check(none + wrong_macro == len(lost), 'lost-task breakdown does not add up for %s' % b)
        lrows.append([LABEL[b], len(lost), none, wrong_macro])
    check([r[1:] for r in lrows] == [[240, 234, 6], [77, 73, 4]], 'lost-task breakdown differs: %s' % lrows)
    table(['arm', 'lost tasks', 'returned no program', 'returned a shortcut program that fit training but was wrong'], lrows)
    print('  (uses_macro only records whether the returned program contains the shortcut; it says nothing about candidates tried along the way.)')

    # ---- speed among shared successes -----------------------------------
    print()
    print('COST ON TASKS BOTH ARMS SOLVED')
    srows = []
    shared_exp = {'reuse': (957, 224, 60, 673), 'reuse_capped': (1120, 228, 60, 832)}
    for b in ['reuse', 'reuse_capped']:
        c = collections.Counter()
        for v in tasks.values():
            if v['fixed']['heldout_exact'] and v[b]['heldout_exact']:
                c['faster' if v[b]['cost'] < v['fixed']['cost'] else 'equal' if v[b]['cost'] == v['fixed']['cost'] else 'slower'] += 1
        got = (sum(c.values()), c['faster'], c['equal'], c['slower'])
        check(got == shared_exp[b], 'shared-success cost comparison differs for %s: %s' % (b, got))
        srows.append([LABEL[b] + ' vs fixed', got[0], got[1], got[2], got[3]])
    table(['comparison', 'both solved', 'reuse cheaper', 'same cost', 'reuse costlier'], srows)

    # ---- tasks whose returned program did not use the shortcut ------------
    print()
    print('TASKS WHOSE RETURNED PROGRAM DID NOT CONTAIN THE SHORTCUT')
    nrows = []
    nm_exp = {'reuse': (1069, 695294, 234), 'reuse_capped': (1074, 446869, 73)}
    for b in ['reuse', 'reuse_capped']:
        nm = [k for k, v in tasks.items() if not v[b]['uses_macro']]
        extra = sum(tasks[k][b]['cost'] - tasks[k]['fixed']['cost'] for k in nm)
        changed = sum(1 for k in nm if tasks[k][b]['heldout_exact'] != tasks[k]['fixed']['heldout_exact'])
        cheaper = sum(1 for k in nm if tasks[k][b]['cost'] < tasks[k]['fixed']['cost'])
        check((len(nm), extra, changed) == nm_exp[b], 'no-shortcut-returned stats differ for %s' % b)
        check(cheaper == 0, 'some no-shortcut-returned task was cheaper than fixed for %s' % b)
        nrows.append([LABEL[b], len(nm), commas(extra), changed, cheaper])
    table(['arm', 'tasks', 'extra cost vs fixed', 'outcome changed vs fixed', 'tasks cheaper than fixed'], nrows)
    print('  Extra cost here is not proof that unused shortcuts caused it; the flag only describes the returned program.')

    # ---- by target depth -------------------------------------------------
    print()
    print('BY TARGET DEPTH (shortest number of basic steps that builds the target)')
    drows = []
    depth_exp = {0: (12, 12, 12, 12), 1: (48, 48, 48, 48), 2: (120, 120, 120, 120), 3: (336, 324, 323, 324), 4: (828, 693, 458, 620)}
    for dep in range(5):
        ks = [k for k, v in tasks.items() if v['fixed']['min_depth'] == dep]
        got = (len(ks),) + tuple(sum(tasks[k][m]['heldout_exact'] for k in ks) for m in ARMS)
        check(got == depth_exp[dep], 'depth %d breakdown differs: %s' % (dep, got))
        lu = sum(1 for k in ks if k in set(lost_u)); gu = sum(1 for k in ks if k in set(gain_u))
        lc = sum(1 for k in ks if k in set(lost_c)); gc = sum(1 for k in ks if k in set(gain_c))
        costs = [sum(tasks[k][m]['cost'] for k in ks) for m in ARMS]
        drows.append([dep, len(ks)] + [got[i + 1] for i in range(3)] + ['%d / %d' % (lu, gu), '%d / %d' % (lc, gc)] + [commas(c) for c in costs])
    check(sum(1 for k in lost_u if tasks[k]['fixed']['min_depth'] == 4) == 239, 'unlimited depth-4 losses not 239')
    check(sum(1 for k in lost_c if tasks[k]['fixed']['min_depth'] == 4) == 77, 'capped depth-4 losses not 77')
    table(['depth', 'tasks', 'fixed', 'unlimited', 'capped', 'unlimited lost/gained', 'capped lost/gained', 'cost fixed', 'cost unlimited', 'cost capped'], drows)

    # ---- by how hard the task was for the fixed toolkit -------------------
    print()
    print('BY HOW MUCH OF THE BUDGET THE FIXED TOOLKIT NEEDED (tasks the fixed toolkit solved)')
    brows = []
    bucket_exp = [(0, 1000, 590, 1, 0), (1000, 2000, 306, 5, 1), (2000, 3000, 185, 137, 4), (3000, 4000, 116, 97, 72)]
    for lo, hi, n, lu_e, lc_e in bucket_exp:
        S = [k for k, v in tasks.items() if v['fixed']['heldout_exact'] and lo <= v['fixed']['cost'] < hi]
        lu = sum(1 for k in S if not tasks[k]['reuse']['heldout_exact'])
        lc = sum(1 for k in S if not tasks[k]['reuse_capped']['heldout_exact'])
        check((len(S), lu, lc) == (n, lu_e, lc_e), 'fixed-cost bucket %d-%d differs' % (lo, hi))
        brows.append(['%s-%s' % (commas(lo), commas(hi)), len(S), '%d (%.0f%%)' % (lu, 100.0 * lu / len(S)), '%d (%.0f%%)' % (lc, 100.0 * lc / len(S))])
    check(sum(b[2] for b in bucket_exp) == 1197, 'buckets do not cover all fixed successes')
    table(['fixed cost', 'fixed solved', 'lost by unlimited', 'lost by capped'], brows)

    # ---- by seed ----------------------------------------------------------
    print()
    print('BY SEED (112 tasks each)')
    seedrows = []
    seed_exp = {0: (100, 83, 90), 1: (107, 88, 102), 2: (107, 87, 97), 3: (103, 90, 97), 4: (100, 78, 97), 5: (105, 80, 102),
                6: (101, 78, 94), 7: (97, 84, 92), 8: (83, 70, 81), 9: (100, 77, 92), 10: (104, 80, 97), 11: (90, 66, 83)}
    worse_u = worse_c = 0
    for s in seeds:
        ks = [k for k in tasks if k[0] == s]
        got = tuple(sum(tasks[k][m]['heldout_exact'] for k in ks) for m in ARMS)
        check(got == seed_exp[s], 'seed %d solved counts differ: %s' % (s, got))
        worse_u += got[1] < got[0]
        worse_c += got[2] < got[0]
        costs = [sum(tasks[k][m]['cost'] for k in ks) for m in ARMS]
        seedrows.append([s, '-'.join(shortcut[s]), len(ks)] + list(got) + [commas(c) for c in costs])
    check(worse_u == 12 and worse_c == 12, 'reuse did not score below fixed on every seed')
    table(['seed', 'learned shortcut', 'tasks', 'fixed', 'unlimited', 'capped', 'cost fixed', 'cost unlimited', 'cost capped'], seedrows)
    print('  Both reuse arms solved fewer tasks than the fixed toolkit on all 12 seeds.')

    # ---- rescued tasks and their twins ------------------------------------
    print()
    print('THE 4 TASKS REUSE SOLVED THAT THE FIXED TOOLKIT MISSED, AND THEIR TWINS')
    twins = {(0, 93): (0, 66), (3, 104): (3, 95), (3, 102): (3, 98), (7, 97): (7, 65)}
    check(sorted(gain_u) == sorted(twins), 'rescued task list differs: %s' % sorted(gain_u))
    trows = []
    for g, t in sorted(twins.items()):
        G, Tw = tasks[g], tasks[t]
        check(G['fixed']['program'] == Tw['fixed']['program'] and G['reuse']['program'] == Tw['reuse']['program'], 'twin programs differ for %s' % (g,))
        check(G['fixed']['cost'] == Tw['fixed']['cost'] and G['reuse']['cost'] == Tw['reuse']['cost'], 'twin costs differ for %s' % (g,))
        check(tuple(G['fixed']['target_program']) == tuple(Tw['reuse']['program']), 'rescued target is not the reuse program')
        check(tuple(Tw['fixed']['target_program']) == tuple(Tw['fixed']['program']), 'twin target is not the fixed program')
        check(t in lost_u and t in lost_c, 'twin %s is not a loss for both reuse arms' % (t,))
        check(G['reuse']['uses_macro'] and G['reuse_capped']['uses_macro'], 'rescued task did not return the shortcut')
        check(G['fixed']['candidates'] == Tw['fixed']['candidates'] and G['reuse']['candidates'] == Tw['reuse']['candidates'], 'twin candidate counts differ for %s' % (g,))
        trows.append(['%d:%d' % g, '%d:%d' % t, ' '.join(G['fixed']['program']), ' '.join(G['reuse']['program']),
                      '%s / %s / %s' % (commas(G['fixed']['cost']), commas(G['reuse']['cost']), commas(G['reuse_capped']['cost']))])
    table(['rescued task (seed:target)', 'twin task', 'program fixed returned', 'program reuse returned', 'cost fixed / unlimited / capped'], trows)
    print('  In the recorded results, each rescued task and its twin share the same returned programs, costs and candidate counts; only which returned program was the target differs.')

    print()
    if failures:
        print('FAILED (%d):' % len(failures))
        for f in failures:
            print('  - ' + f)
        return 1
    print('All checks passed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
