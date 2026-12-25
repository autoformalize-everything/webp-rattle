"""Adds `total_if { ⊤ }` to every function of the given .rt files that has no totality mark.

usage: add_total_if.py FILE.rt ..    (edits in place, prints what it skipped)

It relies on rustfmt's layout: a body opens with a line that is only `{` at the indentation of `fn`,
or at the end of the signature's last line.
"""
import re
import sys

FN = re.compile(r'^(\s*)(?:pub(?:\([a-z]+\))? )?(?:const )?fn (\w+)')


def mark(path):
    lines = open(path, encoding='utf-8').read().split('\n')
    out, i, added = [], 0, 0
    while i < len(lines):
        m = FN.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        pad, name = m.groups()
        j, depth = i, 0
        while True:
            line = lines[j]
            opens = line.count('{') - line.count('}')
            if depth == 0 and (line == pad + '{' or (line.endswith(' {') and not re.search(r'(ensures|requires|_if)\b[^{]*\{$', line))):
                break
            if depth == 0 and line.endswith(';'):
                j = -1  # a declaration without a body
                break
            if line.endswith('}') and j == i:
                j = -1  # a one-line body
                break
            depth += opens
            j += 1
        if j < 0:
            print(f'{path}:{i + 1}: skipped {name}')
            out.append(lines[i])
            i += 1
            continue
        head = lines[i:j + 1]
        if any('total_if' in h for h in head):
            out += head
        else:
            clause = pad + '    total_if { ⊤ }'
            if head[-1] == pad + '{':
                out += head[:-1] + [clause, pad + '{']
            else:
                out += head[:-1] + [head[-1][:-2], clause, pad + '{']
            added += 1
        i = j + 1
    open(path, 'w', encoding='utf-8').write('\n'.join(out))
    print(f'{path}: {added} marked')


for p in sys.argv[1:]:
    mark(p)
