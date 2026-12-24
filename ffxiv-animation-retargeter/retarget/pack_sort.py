"""Alphabetize Penumbra pack metadata before writing meta.json.

* groups within each page: by name, case-insensitive, natural number order
  (pose 2 before pose 10); Priority = rank within the page so Penumbra keeps
  the order.
* options within each group: same ordering, except the game's own / default
  option ('None', or an option whose name starts with 'None' / 'Default')
  stays first.
"""
import re
def natkey(s): return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', s.casefold())]
def _is_default(o): n = o['Name'].casefold(); return n == 'none' or n.startswith('none ') or n == 'default' or n.startswith('default ')
def sort_meta_groups(groups):
    for g in groups:
        opts = g['Options']; first = [o for o in opts if _is_default(o)]; rest = sorted([o for o in opts if not _is_default(o)], key=lambda o: natkey(o['Name']))
        g['Options'] = first + rest
    groups.sort(key=lambda g: (g['Page'], natkey(g['Name'])))
    rank = {}
    for g in groups: rank[g['Page']] = rank.get(g['Page'], 0) + 1; g['Priority'] = rank[g['Page']]
    return groups


def main(argv=None):
    import argparse
    import json
    import sys

    ap = argparse.ArgumentParser(description='Alphabetize Penumbra meta.json groups and options.')
    ap.add_argument('meta', help='Path to a Penumbra meta.json file')
    ap.add_argument('-o', '--output', default='', help='Write sorted JSON here (default: stdout)')
    ap.add_argument('--in-place', action='store_true', help='Overwrite the input meta.json')
    a = ap.parse_args(argv)
    with open(a.meta, encoding='utf-8') as fh:
        meta = json.load(fh)
    groups = meta.get('Groups')
    if not isinstance(groups, list):
        raise SystemExit('meta.json has no Groups list')
    sort_meta_groups(groups)
    text = json.dumps(meta, indent=2, ensure_ascii=False) + '\n'
    if a.in_place:
        with open(a.meta, 'w', encoding='utf-8') as fh:
            fh.write(text)
    elif a.output:
        with open(a.output, 'w', encoding='utf-8') as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


if __name__ == '__main__':
    main()
