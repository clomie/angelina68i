"""KiCad の S 式を読み書きする。引用符の有無を保つため、引用した文字列は Q で包む。"""
import re


class Q(str):
    """引用符付きの文字列。"""


_TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)')
_ESCAPE = re.compile(r'\\(.)')


def parse(text):
    stack = [[]]
    for m in _TOKEN.finditer(text):
        if m.group(2) == '(':
            stack.append([])
        elif m.group(2) == ')':
            done = stack.pop()
            stack[-1].append(done)
        elif m.group(3) is not None:
            stack[-1].append(m.group(3))
        else:
            stack[-1].append(Q(_ESCAPE.sub(lambda e: '\n' if e.group(1) == 'n' else e.group(1), m.group(1))))
    return stack[0][0]


def dump(node, indent=0):
    if isinstance(node, Q):
        return '"' + node.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'
    if isinstance(node, bool):
        return 'yes' if node else 'no'
    if isinstance(node, float):
        return f'{node:.4f}'.rstrip('0').rstrip('.') if node else '0'
    if not isinstance(node, (list, tuple)):
        return str(node)
    pad = '\n' + '\t' * (indent + 1)
    parts = [dump(x, indent + 1) for x in node]
    if any(isinstance(x, (list, tuple)) for x in node):
        out = '(' + parts[0]
        for x, p in zip(node[1:], parts[1:]):
            out += (pad if isinstance(x, (list, tuple)) else ' ') + p
        return out + '\n' + '\t' * indent + ')'
    return '(' + ' '.join(parts) + ')'


def children(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]


def child(node, key):
    found = children(node, key)
    return found[0] if found else None
