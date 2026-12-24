#!/usr/bin/env python3
import hashlib, json, os, sys
from fractions import Fraction
HERE = os.path.dirname(os.path.abspath(__file__))
EXPECTED_SHA256 = '1c5cfc06ea22d23aae0bce2c894c4a25b435e2328ea57638daf0fadb19348b80'
# headline arm counts: distinct, total_nonconst, high+total, body steps, steps used
HEADLINE = {
    '0':  (746, 199, 305, 0, 5102164),
    '1':  (1886, 372, 678, 3001026, 8000001),
    '1m': (2128, 398, 743, 63, 7658143),
}
BUCKETS = ['all_undef', 'const_on_def', 'low_nonconst', 'high_nonconst', 'total_nonconst']
GRID = [Fraction(i) for i in range(9)]
failures = []
def check(ok, label):
    if not ok: failures.append(label)
    return ok
def ev_grid(a, n):
    # integer semantics: division defined only for integer quotients; A(x)=x*(x+1)/2 only for integers 0..8
    h = a[0]
    if h == 'c': return Fraction(a[1])
    if h == 'v': return n
    if h == 'call':
        x = ev_grid(a[1], n)
        if x is None or x.denominator != 1 or not (0 <= x <= 8): return None
        return x * (x + 1) / 2
    x = ev_grid(a[1], n); y = ev_grid(a[2], n)
    if x is None or y is None: return None
    if h == 'add': return x + y
    if h == 'sub': return x - y
    if h == 'mul': return x * y
    if h == 'div':
        if y == 0: return None
        q = x / y
        return q if q.denominator == 1 else None
    raise ValueError(h)
def ev_probe(a, n):
    # rational semantics for outside probes: ordinary division; A(x)=x*(x+1)/2 for any rational
    h = a[0]
    if h == 'c': return Fraction(a[1])
    if h == 'v': return n
    if h == 'call':
        x = ev_probe(a[1], n)
        return None if x is None else x * (x + 1) / 2
    x = ev_probe(a[1], n); y = ev_probe(a[2], n)
    if x is None or y is None: return None
    if h == 'add': return x + y
    if h == 'sub': return x - y
    if h == 'mul': return x * y
    if h == 'div': return None if y == 0 else x / y
    raise ValueError(h)
def norm(v):
    if v is None: return None
    return int(v) if v.denominator == 1 else str(v)
def signature(a): return [norm(ev_grid(a, n)) for n in GRID]
def bucket_of(sig):
    dfn = [x for x in sig if x is not None]
    if not dfn: return 'all_undef'
    if len(set(dfn)) == 1: return 'const_on_def'
    if len(dfn) == 9: return 'total_nonconst'
    if len(dfn) >= 5: return 'high_nonconst'
    return 'low_nonconst'
def undef_mask(sig): return sum(1 << i for i, x in enumerate(sig) if x is None)
def subtrees(a):
    if isinstance(a, list):
        yield a
        for x in a[1:]:
            if isinstance(x, list): yield from subtrees(x)
def calls(a): return [t[1] for t in subtrees(a) if t[0] == 'call']
def has_var(a): return any(t[0] == 'v' for t in subtrees(a))
def alias_kind(a):
    cs = calls(a)
    if not cs: return 'no A'
    if all(not has_var(c) for c in cs): return 'A(const)'
    if all(has_var(c) for c in cs): return 'A(expr(n))'
    return 'mixed'
def pretty(a):
    h = a[0]
    if h == 'c': return str(a[1])
    if h == 'v': return 'n'
    if h == 'call': return 'A(' + pretty(a[1]) + ')'
    op = {'add': '+', 'sub': '-', 'mul': '*', 'div': '/'}[h]
    return '(' + pretty(a[1]) + op + pretty(a[2]) + ')'
def grid_str(sig): return '[' + ', '.join('_' if x is None else str(x) for x in sig) + ']'
def table(headers, rows):
    w = [len(h) for h in headers]
    for r in rows:
        for i, c in enumerate(r): w[i] = max(w[i], len(str(c)))
    def fmt_row(r): return '  '.join(str(c).ljust(w[i]) if i == 0 else str(c).rjust(w[i]) for i, c in enumerate(r))
    print(fmt_row(headers)); print('-' * len(fmt_row(headers)))
    for r in rows: print(fmt_row(r))
def f(v): return '{:,}'.format(v)

def main():
    with open(os.path.join(HERE, 'data.json'), 'rb') as fh: raw = fh.read()
    sha = hashlib.sha256(raw).hexdigest()
    d = json.loads(raw)
    probes = [Fraction(p) for p in d['probe_points']]
    print('Caching a shortcut, and filtering out fake matches - verification of data.json')
    print('data.json sha256: %s' % sha)
    check(sha == EXPECTED_SHA256, 'data.json sha256 differs from the recorded original')
    print('Grid: n = 0..8 (9 points). Outside probe points recorded in the file: %d  [%s]' % (len(probes), ', '.join(d['probe_points'])))
    print()
    # 1. arms
    rows = []
    for key, name in [('0', 'baseline (no shortcut)'), ('1', 'shortcut, uncached'), ('1m', 'shortcut, cached')]:
        arm = d['arms'][key]; b = arm['buckets']; run = arm['run']
        check(sum(b[k] for k in BUCKETS) == run['distinct'], 'arm %s: bucket sum != distinct' % key)
        got = (run['distinct'], b['total_nonconst'], b['high_nonconst'] + b['total_nonconst'], run['body'], run['attempted_visits'])
        check(got == HEADLINE[key], 'arm %s: headline counts %s differ from expected %s' % (key, got, HEADLINE[key]))
        for k in BUCKETS:
            check(arm['absent_from_raw'][k] <= b[k], 'arm %s: new-vs-baseline > bucket %s' % (key, k))
        rows.append([name, f(b['total_nonconst']), f(b['high_nonconst']), f(b['low_nonconst']), f(b['const_on_def']),
                     f(b['all_undef']), f(run['distinct']), f(run['attempted_visits']), f(run['body']), run['status']])
    print('ARMS (bucket counts as stored; each row checked: buckets sum to distinct, headline counts match)')
    table(['arm', 'total', 'high', 'low', 'const', 'all-undef', 'distinct', 'visits', 'body steps', 'status'], rows)
    print('total = non-constant, defined on all 9 grid points | high = non-constant, defined on 5-8')
    print('low = non-constant, defined on 1-4 | const = constant wherever defined')
    for key, name in [('1', 'shortcut, uncached'), ('1m', 'shortcut, cached')]:
        a = d['arms'][key]['absent_from_raw']
        print('%-20s fully supported (total) patterns not in baseline: %d' % (name, a['total_nonconst']))
    print()
    # 2-4. shorter realizations
    recs = d['shorter']['records']
    grid_ok = label_ok = shorter_ok = 0
    counts = dict((b, 0) for b in BUCKETS); real = dict((b, 0) for b in BUCKETS); fake = dict((b, 0) for b in BUCKETS)
    split = {}
    for r in recs:
        if signature(r['raw_ast']) == r['signature'] and signature(r['active_ast']) == r['signature']: grid_ok += 1
        if bucket_of(r['signature']) == r['bucket']: label_ok += 1
        if r['nodes'][1] < r['nodes'][0]: shorter_ok += 1
        counts[r['bucket']] += 1
        k = (r['bucket'], alias_kind(r['active_ast'])); split[k] = split.get(k, 0) + 1
        if all(ev_probe(r['raw_ast'], p) == ev_probe(r['active_ast'], p) for p in probes): real[r['bucket']] += 1
        else: fake[r['bucket']] += 1
    check(grid_ok == len(recs), 'shorter: grid re-evaluation mismatch')
    check(label_ok == len(recs), 'shorter: bucket label mismatch')
    check(shorter_ok == len(recs), 'shorter: shortcut form not shorter')
    for b in BUCKETS: check(counts[b] == d['shorter']['buckets'][b], 'shorter: bucket count mismatch ' + b)
    check(not any(k[1] in ('mixed', 'no A') for k in split), 'shorter: unexpected alias kind')
    print('SHORTER REALIZATIONS USING THE SHORTCUT: %d records' % len(recs))
    print('grid re-evaluated from expressions: %d/%d | bucket labels recomputed: %d/%d | shortcut form shorter: %d/%d'
          % (grid_ok, len(recs), label_ok, len(recs), shorter_ok, len(recs)))
    rows = []
    order = ['total_nonconst', 'high_nonconst', 'low_nonconst', 'const_on_def']
    for b in order:
        rows.append([b, counts[b], real[b], fake[b], split.get((b, 'A(const)'), 0), split.get((b, 'A(expr(n))'), 0)])
    rows.append(['all', len(recs), sum(real.values()), sum(fake.values()),
                 sum(v for (b, k), v in split.items() if k == 'A(const)'), sum(v for (b, k), v in split.items() if k == 'A(expr(n))')])
    table(['bucket', 'records', 'real', 'fake', 'A(const)', 'A(expr(n))'], rows)
    supported = counts['total_nonconst'] + counts['high_nonconst']
    supported_real = real['total_nonconst'] + real['high_nonconst']
    fake_low = fake['low_nonconst'] + fake['const_on_def']
    print('support filter keeps total + high: %d shorter realizations, real on all probes %d/%d' % (supported, supported_real, supported))
    print('fake matches, all in low/const buckets: %d (low %d, const %d)' % (fake_low, fake['low_nonconst'], fake['const_on_def']))
    check(fake['total_nonconst'] + fake['high_nonconst'] == 0, 'fake match inside supported buckets')
    tc = split.get(('total_nonconst', 'A(const)'), 0); te = split.get(('total_nonconst', 'A(expr(n))'), 0)
    print('split of the %d fully supported (total) shorter realizations: %d A(const) alias wins, %d genuine A(expr(n)) wins'
          % (counts['total_nonconst'], tc, te))
    nc = [r for r in recs if r['bucket'] != 'const_on_def']
    print('for reference, all %d non-constant shorter realizations: %d A(const), %d A(expr(n))' % (len(nc),
          sum(1 for r in nc if alias_kind(r['active_ast']) == 'A(const)'),
          sum(1 for r in nc if alias_kind(r['active_ast']) == 'A(expr(n))')))
    print()
    # 5. shared-domain pairs
    print('FILTERED SHARED-DOMAIN PAIRS (two expressions that agree wherever both are defined, but are undefined in different places)')
    rows = []; pair_total = 0; pair_real = 0; cached_pairs = cached_pairs_real = 0
    for key, name in [('0', 'baseline'), ('1m', 'shortcut, cached')]:
        s = d['shared'][key]; ps = s['pairs']
        g_ok = m_ok = p_ok = sup_ok = 0
        for p in ps:
            L = signature(p['left_ast']); R = signature(p['right_ast'])
            if L == p['left_signature'] and R == p['right_signature']: g_ok += 1
            shared = sum(1 for a, b in zip(L, R) if a is not None and b is not None and a == b)
            agree = all(a == b for a, b in zip(L, R) if a is not None and b is not None)
            if shared == p['shared'] and sorted([undef_mask(L), undef_mask(R)]) == sorted(p['undef_masks']) and agree and undef_mask(L) != undef_mask(R): m_ok += 1
            if bucket_of(L) in ('high_nonconst', 'total_nonconst') and bucket_of(R) in ('high_nonconst', 'total_nonconst'): sup_ok += 1
            if all(ev_probe(p['left_ast'], q) == ev_probe(p['right_ast'], q) for q in probes) and not p['probe_mismatches']: p_ok += 1
        check(len(ps) == s['filtered'], 'shared %s: pair list length != filtered' % key)
        check(g_ok == len(ps), 'shared %s: grid re-evaluation mismatch' % key)
        check(m_ok == len(ps), 'shared %s: shared count / undefined masks mismatch' % key)
        check(sup_ok == len(ps), 'shared %s: pair outside supported buckets' % key)
        check(p_ok == len(ps) == s['probe_agree'] and s['probe_disagree'] == 0, 'shared %s: probe disagreement' % key)
        pair_total += len(ps); pair_real += p_ok
        if key == '1m': cached_pairs = len(ps); cached_pairs_real = p_ok
        rows.append([name, f(s['unfiltered']), len(ps), '%d/%d' % (g_ok, len(ps)), '%d/%d' % (m_ok, len(ps)), '%d/%d' % (p_ok, len(ps))])
    table(['arm', 'unfiltered', 'after filter', 'grid re-eval', 'shared/masks ok', 'probes agree'], rows)
    checked = supported + pair_total; checked_real = supported_real + pair_real
    base_pairs = pair_total - cached_pairs; base_pairs_real = pair_real - cached_pairs_real
    print('support-filtered pairs checked on the probes: %d baseline + %d cached = %d; real %d; fake %d'
          % (base_pairs, cached_pairs, pair_total, pair_real, pair_total - pair_real))
    print('support-filtered shorter forms checked on the probes: %d; real %d; fake %d' % (supported, supported_real, supported - supported_real))
    check((base_pairs, cached_pairs, pair_total, pair_real) == (59, 133, 192, 192), 'filtered pair breakdown is not 59 baseline + 133 cached = 192 real')
    check((supported, supported_real) == (59, 59), 'filtered shorter forms are not 59/59 real')
    print()
    # killer counterexamples
    print('ACCIDENTAL MATCHES: same values on the 9-point grid, different functions off it')
    for w in ['A((2/n))', 'A((1-n))', 'A(A(A(A(n))))']:
        hits = [r for r in recs if pretty(r['active_ast']) == w]
        check(len(hits) >= 1, 'counterexample %s not found' % w)
        for r in hits:
            diffs = [p for p in probes if ev_probe(r['raw_ast'], p) != ev_probe(r['active_ast'], p)]
            print('  %-22s vs %-14s bucket %-13s grid %s  differs on %d/%d probes'
                  % (pretty(r['raw_ast']), w, r['bucket'], grid_str(r['signature']), len(diffs), len(probes)))
            check(len(diffs) == len(probes), 'counterexample %s did not differ on every probe' % w)
    print()
    if failures:
        print('FAILED (%d):' % len(failures))
        for x in failures: print('  - ' + x)
        return 1
    print('All checks passed.')
    return 0

if __name__ == '__main__':
    sys.exit(main())
