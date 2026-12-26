#!/usr/bin/env python3
"""Offline verification for the six-bit companion. Run python3 -S verify.py."""
from pathlib import Path
from itertools import product
import hashlib
import json

HERE = Path(__file__).resolve().parent
DIGEST = 'b51238ef05c3e700e6cdf7781cb0229f03f09b8c9a525ed5a2eb5cf4a0aac7ad'
PAIR = ('000000', '001100')
EXPECTED = (
    '000000 000110 000000 010010 000000',
    '000000 000010 000000 000110 000000',
)
PROFILE = [12, 28, 30, 31, 31, 32]
DOMAIN = [''.join(p) for p in product('01', repeat=6)]
STARTS = [s for s in DOMAIN if s.endswith('0')]


def require(ok, what):
    if not ok:
        raise ValueError(what)


# Coordinate truth tables, independent of the page's packed integer operations.
def apply(s, letter):
    values = {'S': '0101', 'X': '0110', 'A': '0001', 'N': '1100'}
    return ''.join(values[letter][int(a+b, 2)] for a,b in zip(s, s[1:]+'0'))


def read(s):
    x = apply(s, 'X')
    a = apply(x, 'A')
    return dict(state=s, x=x, a=a, reading=apply(a, 'X'))


def trajectory(s):
    steps = [read(s)]
    for letter in 'NXXXX':
        s = apply(s, letter)
        steps.append(read(s))
    return steps


def exhaustive():
    # Enumerate the full word tree instead of refining class identifiers.
    signatures = [[] for s in STARTS]
    frontier = [STARTS]
    result = []
    for d in range(6):
        groups = {}
        for i, s in enumerate(STARTS):
            signatures[i].extend(read(states[i])['reading'] for states in frontier)
            groups.setdefault(tuple(signatures[i]), []).append(s)
        result.append(list(groups.values()))
        if d < 5:
            frontier = [[apply(s, op) for s in states]
                        for states in frontier for op in 'SXAN']
    return result


def main():
    raw = (HERE/'six-bit.json').read_bytes()
    require(hashlib.sha256(raw).hexdigest() == DIGEST, 'six-bit.json digest')
    runs = {s: trajectory(s) for s in STARTS}
    traces = {s: ' '.join(t['reading'] for t in steps[1:]) for s, steps in runs.items()}
    for s, expected in zip(PAIR, EXPECTED):
        initial = runs[s][0]['reading']
        require(initial == '000000' and traces[s] == expected, s)
        print(s, 'initial', initial, 'after NXXXX', traces[s])
    distinct = len(set(traces.values()))
    require(distinct == 32, 'collision in five-reading traces')
    groups = exhaustive()
    profile = list(map(len, groups))
    require(profile == PROFILE, 'restricted class counts')
    for d in (3,4):
        require([g for g in groups[d] if len(g)>1] == [['000000','100000']], 'last pair')
    slices = [len({read(s)['reading'] for s in DOMAIN if s.endswith(b)}) for b in '01']
    require(slices == [12,16], 'slice images')
    require(json.loads(raw) == dict(word='NXXXX', pair=list(PAIR), runs=runs,
            distinct=distinct, slices=slices, groups=groups), 'page data disagreement')
    print('Distinct five-reading traces:', distinct, 'of', len(STARTS))
    print('Classes over all words through depths 0-5:', *profile)
    print('Only pair at depths 3 and 4: 000000 / 100000')
    print('Terminal image sizes for final bit 0 and 1:', *slices)
    print('Verified 192 state/read rows and 1365 words x 32 starts.')
    print('All checks passed.')


if __name__ == '__main__':
    main()
