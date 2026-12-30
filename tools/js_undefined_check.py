#!/usr/bin/env python3
"""Report identifiers app.js uses that nothing in the file declares.

Not a linter and not a scope analyser. It is the one check that would have caught the
fault of 30 December in a second: the city renderer used `rail`, the file declared no
`rail` anywhere, every city page threw ReferenceError, and a build that passed and a
front page that opened said nothing about it.

So: collect every name the file declares anywhere - const, let, var, function, class,
parameters, catch bindings, destructuring - and every name it uses, then report the uses
that nothing declares and that are not browser or language globals. A name declared in
the wrong scope still passes, because that is a real scope analyser's job; a name
declared nowhere does not.

Usage: python3 tools/js_undefined_check.py [app.js]
Exit 1 when an undefined identifier is found.
"""
import re
import sys

GLOBALS = set('''window document console location history navigator localStorage sessionStorage
fetch Promise Map Set WeakMap WeakSet JSON Math Date Object Array String Number Boolean RegExp
Error TypeError RangeError Symbol BigInt Intl URL URLSearchParams FormData Blob File FileReader
Image Audio Video HTMLElement Node NodeList Element Event CustomEvent EventTarget MutationObserver
IntersectionObserver ResizeObserver requestAnimationFrame cancelAnimationFrame setTimeout
clearTimeout setInterval clearInterval queueMicrotask crypto performance structuredClone
parseInt parseFloat isNaN isFinite encodeURIComponent decodeURIComponent encodeURI decodeURI
undefined null true false this arguments typeof instanceof void delete in of new return
await async function class const let var if else for while do switch case break continue
try catch finally throw yield static get set extends super import export default from as
matchMedia getComputedStyle alert confirm prompt Notification WebSocket XMLHttpRequest
AbortController AbortSignal TextEncoder TextDecoder atob btoa scrollTo scrollBy open close
indexedDB caches serviceWorker screen devicePixelRatio innerWidth innerHeight pageYOffset
scrollY scrollX self top parent frames navigator history'''.split())

DECL = re.compile(r'\b(?:const|let|var|function|class)\s+([A-Za-z_$][\w$]*)')
DESTRUCT = re.compile(r'\b(?:const|let|var)\s*[\{\[]([^\}\]]*)[\}\]]')
PARAMS = re.compile(r'(?:function\s*[A-Za-z_$\w]*\s*|\(\s*|,\s*)([A-Za-z_$][\w$]*)\s*(?:,|\)\s*(?:=>|\{))')
CATCH = re.compile(r'catch\s*\(\s*([A-Za-z_$][\w$]*)')
ARROW = re.compile(r'([A-Za-z_$][\w$]*)\s*=>')
IDENT = re.compile(r'[A-Za-z_$][\w$]*')
PROPKEY = re.compile(r'([A-Za-z_$][\w$]*)\s*:')


def strip(code):
    out, i, n = [], 0, len(code)
    while i < n:
        c = code[i]
        if c == '/' and i + 1 < n and code[i + 1] == '/':
            j = code.find('\n', i)
            i = n if j < 0 else j
        elif c == '/' and i + 1 < n and code[i + 1] == '*':
            j = code.find('*/', i + 2)
            i = n if j < 0 else j + 2
        elif c in '\'"`':
            q = c
            i += 1
            while i < n and code[i] != q:
                if code[i] == '\\':
                    i += 1
                i += 1
            i += 1
            out.append('""')
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def main(argv):
    path = argv[1] if len(argv) > 1 else 'app.js'
    raw = open(path, encoding='utf-8').read()
    code = strip(raw)
    declared = set(GLOBALS)
    for m in DECL.finditer(code):
        declared.add(m.group(1))
    for m in DESTRUCT.finditer(code):
        for part in re.split(r',', m.group(1)):
            name = part.split(':')[-1].strip().strip('"\' ')
            if re.fullmatch(r'[A-Za-z_$][\w$]*', name or ''):
                declared.add(name)
    for m in PARAMS.finditer(code):
        declared.add(m.group(1))
    for m in CATCH.finditer(code):
        declared.add(m.group(1))
    for m in ARROW.finditer(code):
        declared.add(m.group(1))
    # A use is an identifier that is not preceded by a dot (property access) and not
    # followed by a colon (an object key or a label). That is all the tokenising this
    # check needs, and it is done by hand because a lookaround regex backtracks into
    # the middle of a word.
    used = {}
    for m in IDENT.finditer(code):
        name = m.group(0)
        if name in declared:
            continue
        j = m.start() - 1
        while j >= 0 and code[j] in ' \t\n':
            j -= 1
        if j >= 0 and code[j] == '.':
            continue
        k = m.end()
        while k < len(code) and code[k] in ' \t\n':
            k += 1
        if k < len(code) and code[k] == ':':
            continue
        used[name] = used.get(name, 0) + 1
    if used:
        print('app.js uses %d identifier(s) nothing declares:' % len(used))
        for name, n in sorted(used.items(), key=lambda kv: -kv[1])[:40]:
            print('  %-28s %d occurrence(s)' % (name, n))
        return 1
    print('app.js: every identifier it uses is declared somewhere in the file')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
