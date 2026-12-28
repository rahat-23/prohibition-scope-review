"""Recompute co-author agreement and paraphrase sensitivity from grouped counts."""
from collections import Counter
from csv import DictReader
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REVIEW = ROOT / 'review'
LABELS = ('SUPPORTED', 'CONTRADICTED', 'CONFLICT', 'INSUFFICIENT')
RULES = ('strict', 'recipient')


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(DictReader(f))


def agreement(title, groups):
    table = Counter()
    complete = flags = pairs = 0
    for key_pair, blind_pair, contexts, count in groups:
        for cell in zip(key_pair, blind_pair):
            table[cell] += count
        pairs += count
        complete += count * (key_pair == blind_pair)
        flags += count * contexts
    n = 2 * pairs
    key = {c: sum(table[c, d] for d in LABELS) for c in LABELS}
    blind = {c: sum(table[d, c] for d in LABELS) for c in LABELS}
    exact = sum(table[c, c] for c in LABELS)
    chance = sum(key[c] * blind[c] for c in LABELS) / n**2
    kappa = (exact/n - chance) / (1 - chance)
    return [title,
            f'  Agreement {exact}/{n} ({exact/n:.1%}), expected {chance:.1%}, kappa {kappa:.3f}',
            f'  Both judgments match in {complete}/{pairs} pairs. Context flags {flags}/{n}.',
            '  ' + ''.join(f'{s:>15}' for s in ('Key / blind', *LABELS)),
            *['  ' + f'{c:>15}' + ''.join(f'{table[c,d]:15d}' for d in LABELS)
              for c in LABELS], '']


def sensitivity(groups):
    # Only two observed label patterns. Each stratum has a single common label pair.
    retained, = [g for g in groups if not g[2]]
    excluded, = [g for g in groups if g[2]]
    assert retained[0] == retained[1] == excluded[0] == ('SUPPORTED', 'INSUFFICIENT')
    assert excluded[1] == ('INSUFFICIENT', 'INSUFFICIENT')
    assert (retained[3], excluded[3], excluded[2]) == (10, 2, 2)
    rows = [r for r in read_csv(ROOT / 'analysis/rfc_pairs.csv') if r['basis'] == 'paraphrased']
    sub = read_csv(REVIEW / 'excluded_predictions.csv')
    assert {r['rule'] for r in sub} == {r['method'] for r in rows} == set(RULES)
    out = ['Paraphrase sensitivity with predictions held fixed',
           '  Exclusion removes both directions of each context-flagged pair.',
           '  ABSTAIN counts as a mismatch. Both directions must match to score a pair.',
           '  Reference        Rule         Original   Reversed   Combined   Pairs   Abstentions']
    for name in ('Archived', 'Blind', 'Exclusion'):
        for rule in RULES:
            rr = [r for r in rows if r['method'] == rule]
            full = Counter((r['original'], r['reversed']) for r in rr)
            assert len({r['pair'] for r in rr}) == len(rr) == 12
            remove = Counter()
            for r in sub:
                if r['rule'] == rule:
                    assert int(r['pairs']) > 0
                    remove[r['original'], r['reversed']] += int(r['pairs'])
            assert remove <= full and remove.total() == excluded[3]
            strata = [(full - remove, retained[0])]
            if name != 'Exclusion':
                strata.append((remove, excluded[1] if name == 'Blind' else excluded[0]))
            n = both = abstain = 0
            each = [0, 0]
            for freq, target in strata:
                for pred, count in freq.items():
                    n += count
                    both += count * (pred == target)
                    abstain += count * pred.count('ABSTAIN')
                    for i in range(2):
                        each[i] += count * (pred[i] == target[i])
            if name == 'Archived':
                assert both == sum(int(r['both']) for r in rr)
            out.append(f'  {name:<17}{rule:<13}{each[0]:2}/{n:<8}{each[1]:2}/{n:<8}'
                       f'{sum(each):2}/{2*n:<7}{both:2}/{n:<6}{abstain:2}')
    return out


def main():
    groups = {'Verbatim': [], 'Paraphrase': []}
    for r in read_csv(REVIEW / 'grouped.csv'):
        key = (r['key_original'], r['key_reversed'])
        blind = (r['blind_original'], r['blind_reversed'])
        flagged, count = int(r['context_count_per_pair']), int(r['pairs'])
        assert set(key + blind) <= set(LABELS) and count > 0 and 0 <= flagged <= 2
        groups[r['sample']].append((key, blind, flagged, count))
    assert all(sum(g[3] for g in sample) == 12 for sample in groups.values())
    assert all(k == b and not f for k, b, f, _ in groups['Verbatim'])
    out = ['Blinded review of RFC queries', '',
           'Rows use archived labels. Columns use blinded co-author judgments.',
           'Unweighted Cohen kappa uses the two observed marginal distributions.',
           'All flagged items are retained in agreement estimates.', '']
    out.extend(agreement('All queries', groups['Verbatim'] + groups['Paraphrase']))
    for sample, counts in groups.items():
        out.extend(agreement(sample, counts))
    out.extend([*sensitivity(groups['Paraphrase']), '',
                'Both flagged pairs have identical blinded verdicts in the two directions.',
                'A match on both members of either pair therefore does not show sensitivity',
                'to the direction of the duty. Only the two rules were evaluated on the paraphrases.'])
    result = '\n'.join(out) + '\n'
    (REVIEW / 'results.txt').write_text(result, encoding='utf-8')
    print(result, end='')


if __name__ == '__main__':
    main()
