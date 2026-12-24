#!/usr/bin/env python3
"""Recheck the numbers in README.md from the bundled offline files.

Python 3 standard library only.
Usage:  python3 verify.py        (or: python3 -S verify.py)
Exit code 0 means every check passed.
"""
import hashlib
import json
import os
import sys
import time
from multiprocessing import Pool

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))

SHA256 = {
    'bank.json': 'b616d29b99c31336b406ff7982494a8490c879dd639136ba6e912550e3dff210',
    'familiar.json': '9256eb6af31d5811b7503746e4eeeca4c061086dc5efc2b8879b7a34cccc6ef0',
    'rules.json': '3caace0bde29d9b9d9e12787fecd1fb1a4f20d9e06238fd453ba1924fc7def3a',
    'scores.json': 'e242f8e1597df1c22d7e844f2e11187b924f4be11feeec2f5092fd3b1d8f7741',
    'audit.json': 'bac7c3f9a8b0522cc93ea0ebe61454d58b8017f84e6421f60dfa9a978c4f43bb',
}

N_CASES = 4241
N_SEEDS = 64
ALL = (1 << 64) - 1
NAMES = ['candidate', 'base', 'paid', 'anchor']
SEARCH = {'real': 'realsearch', 'shuffled': 'shuffledsearch', 'withheld': 'withheldsearch'}

failures = []


def check(ok, label):
    if not ok:
        failures.append(label)
    return ok


# ---------------------------------------------------------------- random ties
# The recorded runs drew each case's tie order from numpy's default generator
# (SeedSequence + PCG64). This reproduces that stream with plain integers.
M32 = 0xFFFFFFFF
M64 = (1 << 64) - 1
M128 = (1 << 128) - 1
PCG_MUL = (2549297995355413924 << 64) | 4865540595714422341


def seed_words(seed):
    hc = [0x43b0d7e5]

    def h(v):
        v = (v ^ hc[0]) & M32
        hc[0] = (hc[0] * 0x931e8875) & M32
        v = (v * hc[0]) & M32
        return v ^ (v >> 16)

    def mix(x, y):
        r = (0xca01f9dd * x - 0x4973f715 * y) & M32
        return r ^ (r >> 16)

    ent = [seed & M32] + ([seed >> 32] if seed >> 32 else [])
    pool = [h(ent[i] if i < len(ent) else 0) for i in range(4)]
    for src in range(4):
        for dst in range(4):
            if src != dst:
                pool[dst] = mix(pool[dst], h(pool[src]))
    hc2 = 0x8b51f9dd
    out = []
    for i in range(8):
        v = (pool[i % 4] ^ hc2) & M32
        hc2 = (hc2 * 0x58f38ded) & M32
        v = (v * hc2) & M32
        out.append(v ^ (v >> 16))
    return out


def pcg_init(seed):
    w = seed_words(seed)
    q = [w[2 * i] | (w[2 * i + 1] << 32) for i in range(4)]
    init_state = (q[0] << 64) | q[1]
    init_seq = (q[2] << 64) | q[3]
    inc = ((init_seq << 1) | 1) & M128
    st = 0
    st = (st * PCG_MUL + inc) & M128
    st = (st + init_state) & M128
    st = (st * PCG_MUL + inc) & M128
    return st, inc


# ---------------------------------------------------------------- data
def bits_of(seq):
    return sum(int(c) << j for j, c in enumerate(seq))


def positions(mask):
    out = []
    while mask:
        out.append((mask & -mask).bit_length() - 1)
        mask &= mask - 1
    return out


def neighbor_counts(flag):
    cnt = [0] * 64
    for b in range(6):
        step = 1 << b
        for j in range(64):
            cnt[j] += (flag >> (j ^ step)) & 1
    return cnt


def build_cases():
    bank = json.load(open(os.path.join(HERE, 'bank.json')))
    fam = json.load(open(os.path.join(HERE, 'familiar.json')))
    train_bases = set(d['base'] for d in bank['6'][1])
    cases = []
    for d in bank['13'][1]:
        p = bits_of(d['p'])
        w = bits_of(d['w'])
        v = bits_of(fam[d['base']])
        paid = 0
        for j, _ in d['observed']:
            paid |= 1 << j
        anc = 1 << d['h']
        elig = ALL ^ paid
        y = (p ^ w) & elig  # positions where checking exposes a contradiction
        raw = [p, v, paid, anc]
        atoms = list(raw)
        for f in raw:
            cnt = neighbor_counts(f)
            for k in range(1, 7):
                m = 0
                for j in range(64):
                    if cnt[j] >= k:
                        m |= 1 << j
                atoms.append(m)
        # geometry baselines, all built only from the familiar base program
        ones = bin(v & elig).count('1')
        zeros = bin(elig).count('1') - ones
        if ones < zeros:
            minor = v
        elif zeros < ones:
            minor = ALL ^ v
        else:
            minor = 0
        nbc = neighbor_counts(v)
        dbn = [nbc[j] if not (v >> j) & 1 else 6 - nbc[j] for j in range(64)]
        top = max(dbn[j] for j in range(64) if (elig >> j) & 1)
        dbn_mask = 0
        for j in range(64):
            if (elig >> j) & 1 and dbn[j] == top:
                dbn_mask |= 1 << j
        base_geo = {
            'minority(base)': (minor & elig, False),
            'max diff-base neighbors': (dbn_mask, False),
            'base == 1': (v & elig, False),
        }
        cases.append(dict(elig=elig, y=y, atoms=atoms, geo=base_geo,
                          unseen=d['base'] not in train_bases))
    return cases, len(train_bases)


TERMS = NAMES + ['neighbors(%s)>=%d' % (a, k) for a in NAMES for k in range(1, 7)]


def expr_mask(e, atoms):
    def atom(t):
        return atoms[TERMS.index(t.strip())]
    for op in (' AND NOT ', ' AND ', ' XOR '):
        if op in e:
            a, b = e.split(op)
            A, B = atom(a), atom(b)
            if op == ' AND NOT ':
                return A & ~B & ALL
            if op == ' AND ':
                return A & B
            return A ^ B
    return atom(e)


def pick(mask, ties):
    best = -1
    bj = -1
    while mask:
        j = (mask & -mask).bit_length() - 1
        t = ties[j]
        if t > best:
            best = t
            bj = j
        mask &= mask - 1
    return bj


CASES = None
RULES = None


def init_worker():
    global CASES, RULES
    CASES, _ = build_cases()
    RULES = json.load(open(os.path.join(HERE, 'rules.json')))


def run_seeds(seeds):
    out = []
    rule_masks = {}
    for r in RULES:
        s, label, stage, j, k, g, e = r
        if stage == 'search':
            rule_masks[(s, label)] = (e, (g > 0) - (g < 0))
    for s in seeds:
        st, inc = pcg_init(s * 1000 + 13)
        res = {}
        parsed = {}
        for label in SEARCH:
            e, sign = rule_masks[(s, label)]
            parsed[label] = (e, sign)
        for ci, c in enumerate(CASES):
            ties = [0] * 64
            for jj in range(64):
                st = (st * PCG_MUL + inc) & M128
                x = ((st >> 64) ^ st) & M64
                rot = st >> 122
                ties[jj] = ((x >> rot) | (x << ((-rot) & 63))) & M64
            elig = c['elig']
            y = c['y']
            neutral = pick(elig, ties)
            row = {'neutral': (y >> neutral) & 1}
            for label, (e, sign) in parsed.items():
                if sign == 0:
                    q = neutral
                else:
                    m = expr_mask(e, c['atoms'])
                    side = (m if sign > 0 else (ALL ^ m)) & elig
                    q = pick(side, ties) if side else neutral
                row[SEARCH[label]] = (y >> q) & 1
            for name, (m, _) in c['geo'].items():
                q = pick(m, ties) if m else neutral
                row[name] = (y >> q) & 1
            row['unseen'] = c['unseen']
            out.append((s, row))
    return out


def main():
    print('Control trap and zero-outcome baselines: verification')
    print()
    for name, want in SHA256.items():
        got = hashlib.sha256(open(os.path.join(HERE, name), 'rb').read()).hexdigest()
        print('%-14s sha256 %s' % (name, got))
        check(got == want, name + ' SHA-256 differs from the recorded archive file')
    print()

    cases, n_train_bases = build_cases()
    check(len(cases) == N_CASES, 'test panel does not have 4,241 cases')
    unseen_n = sum(c['unseen'] for c in cases)
    seen_n = N_CASES - unseen_n

    scores = json.load(open(os.path.join(HERE, 'scores.json')))
    audit = json.load(open(os.path.join(HERE, 'audit.json')))
    rec = {}
    for r in scores:
        rec[(r[0], r[1])] = r[2]

    workers = min(8, os.cpu_count() or 1)
    chunks = [list(range(k, N_SEEDS, workers)) for k in range(workers)]
    if workers > 1:
        with Pool(workers, initializer=init_worker) as pool:
            parts = pool.map(run_seeds, chunks)
    else:
        init_worker()
        parts = [run_seeds(chunks[0])]
    rows = [x for part in parts for x in part]
    check(len(rows) == N_SEEDS * N_CASES, 'wrong number of scored choices')

    methods = ['neutral', 'withheldsearch', 'shuffledsearch', 'realsearch',
               'base == 1', 'minority(base)', 'max diff-base neighbors']
    per_seed = {m: [0] * N_SEEDS for m in methods}
    unseen_hits = {m: 0 for m in methods}
    mism = 0
    for s, row in rows:
        for m in methods:
            per_seed[m][s] += row[m]
            if row['unseen']:
                unseen_hits[m] += row[m]
        if row['neutral'] != row['withheldsearch']:
            mism += 1
    check(mism == 0, 'the no-outcome search did not reproduce the neutral choice')

    # every recomputed per-schedule score must equal the recorded score
    recorded_name = {'neutral': 'parent'}
    bad = 0
    for m in methods:
        rn = recorded_name.get(m, m)
        if rn in ('base == 1', 'minority(base)', 'max diff-base neighbors'):
            continue
        for s in range(N_SEEDS):
            if per_seed[m][s] != rec[(s, rn)]:
                bad += 1
    check(bad == 0, '%d per-schedule scores differ from scores.json' % bad)

    mean = {m: sum(per_seed[m]) / N_SEEDS for m in methods}
    for key, m in [('parent', 'neutral'), ('shuffledsearch', 'shuffledsearch'), ('realsearch', 'realsearch')]:
        check(abs(audit[key][0] - mean[m]) < 1e-9, 'audit.json mean differs for ' + key)

    def wins(a, b):
        w = sum(1 for s in range(N_SEEDS) if per_seed[a][s] > per_seed[b][s])
        l = sum(1 for s in range(N_SEEDS) if per_seed[a][s] < per_seed[b][s])
        return w, N_SEEDS - w - l, l

    label = {
        'neutral': 'Neutral choice',
        'withheldsearch': 'Search, outcomes withheld',
        'shuffledsearch': 'Search, outcomes shuffled',
        'realsearch': 'Search, real outcomes',
        'base == 1': 'Zero-outcome rule: base == 1',
        'minority(base)': 'Zero-outcome rule: minority(base)',
        'max diff-base neighbors': 'Zero-outcome rule: max diff-base neighbors',
    }
    print('Mean first-check hits over 64 schedules, out of %d cases' % N_CASES)
    print('%-44s %10s %8s  %s' % ('Method', 'Mean hits', 'Share', 'Beats neutral (W/T/L)'))
    for m in methods:
        w, t, l = wins(m, 'neutral')
        print('%-44s %10.5f %7.2f%%  %d/%d/%d' % (label[m], mean[m], 100 * mean[m] / N_CASES, w, t, l))
    print()
    w, t, l = wins('realsearch', 'shuffledsearch')
    print('Real-outcome search vs shuffled-outcome search: %d wins, %d ties, %d losses' % (w, t, l))
    print('Real-outcome search vs neutral: gain %.5f hits (%.2f%% relative)' % (
        mean['realsearch'] - mean['neutral'], 100 * (mean['realsearch'] / mean['neutral'] - 1)))
    print()
    print('Cases whose familiar base program was not among the %d base programs in training: %d (seen: %d)' % (n_train_bases, unseen_n, seen_n))
    for m in ['neutral', 'shuffledsearch', 'realsearch']:
        print('  %-28s hit rate on unseen-base cases: %.4f%%' % (label[m], 100 * unseen_hits[m] / (N_SEEDS * unseen_n)))
    print()

    # headline checks
    exp = {
        'neutral': 1259.84375,
        'shuffledsearch': 1315.265625,
        'realsearch': 1495.84375,
        'base == 1': 1726.828125,
        'minority(base)': 2061.546875,
        'max diff-base neighbors': 2119.796875,
    }
    for m, v in exp.items():
        check(abs(mean[m] - v) < 1e-9, 'mean for %s is %r, expected %r' % (m, mean[m], v))
    check(wins('realsearch', 'neutral') == (63, 0, 1), 'real vs neutral schedule record changed')
    check(wins('realsearch', 'shuffledsearch') == (51, 0, 13), 'real vs shuffled schedule record changed')
    for m in ['base == 1', 'minority(base)', 'max diff-base neighbors']:
        want = (60, 0, 4) if m == 'base == 1' else (64, 0, 0)
        check(wins(m, 'realsearch') == want, m + ' vs real-outcome search schedule record changed')
    ur = 100 * unseen_hits['realsearch'] / (N_SEEDS * unseen_n)
    un = 100 * unseen_hits['neutral'] / (N_SEEDS * unseen_n)
    check(round(ur, 2) == 35.76 and round(un, 2) == 31.56, 'unseen-base hit rates changed')

    print('Zero-outcome rules vs real-outcome search, by schedule:')
    for m in ['base == 1', 'minority(base)', 'max diff-base neighbors']:
        w, t, l = wins(m, 'realsearch')
        print('  %-44s %d wins, %d ties, %d losses' % (label[m], w, t, l))
    print()
    print('Elapsed: %.2f s' % (time.time() - T0))
    if failures:
        print('FAILED:')
        for f in failures:
            print('  - ' + f)
        sys.exit(1)
    print('All checks passed.')


if __name__ == '__main__':
    main()
