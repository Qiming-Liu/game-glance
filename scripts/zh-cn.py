"""Adds Chinese to the built bundle: each English string in src/locales/zh-CN*.json shows in Chinese when Steam's
language is Chinese, else as it is. Usage: python3 scripts/zh-cn.py dist/index.js [out.js] [--plain]
(--plain writes Chinese only, as the old zh build did; used to check the rewrite)."""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import jstok

LOCALES = os.path.join(HERE, '..', 'src', 'locales')
FLAG = '__GG_ZH'
# Steam's language as the plugin loads: LocalizationManager's locale, else the browser's (Steam starts CEF with -lang).
PRELUDE = ("const " + FLAG + " = (() => { try { const l = globalThis.LocalizationManager?.m_rgLocalesToUse?.[0] ?? navigator.language;"
           " return /^zh/i.test(String(l)); } catch { return false; } })();\n")

LOGCTX = re.compile(r'(console\.\w+\(|Error\(|super\(|focusElement\([^()]*,\s*|querySelector(All)?\(|getElementById\(|cls\([^()]*,\s*|className:\s*|data-gg-focus":\s*|\bid:\s*|key:\s*|rule\$?\d?\(\[?)$')
CMP = re.compile(r'(===|!==|==|!=|\bcase|\.includes\(|\.has\(|indexOf\(|\.startsWith\(|\.endsWith\()\s*$')


def edits_for(s, D, T):
    edits = []
    for t in jstok.scan(s):
        k, a, b = t[0], t[1], t[2]
        body = s[a:b]
        if k == 'str':
            if body not in D: continue
            before = s[max(0, a - 80):a - 1].rstrip(); after = s[b + 1:b + 3].lstrip()
            q = s[a - 1]
            if re.search(r'(section ===|r\.value ===|r\.text ===)$', before):
                pass
            elif re.search(r'o\.update_state :$', before):
                continue
            elif CMP.search(before) or LOGCTX.search(before) or (after.startswith(':') and before[-1:] in '{,') or re.search(r"\bp\(\s*'[^']*',\s*$", before):
                continue
            new = D[body]
            if q in new: raise SystemExit('quote in ' + new)
            edits.append(('str', a, b, body, new, q))
        else:
            if body not in T: continue
            before = s[max(0, t[3] - 60):t[3]].rstrip()
            if LOGCTX.search(before) or re.search(r'new RegExp\($', before): continue
            new = T[body]
            if '`' in new or '${' in new: raise SystemExit('bad template ' + new)
            edits.append(('tpl', a, b, body, new, '`'))
    return edits


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    plain = '--plain' in sys.argv
    src = args[0]; dst = args[1] if len(args) > 1 else src
    D = json.load(open(os.path.join(LOCALES, 'zh-CN.json'), encoding='utf-8'))
    T = json.load(open(os.path.join(LOCALES, 'zh-CN.templates.json'), encoding='utf-8'))
    s = open(src, encoding='utf-8').read()
    if FLAG in s: raise SystemExit(src + ' already has Chinese')
    out = []; p = 0
    for kind, a, b, body, new, q in edits_for(s, D, T):
        if plain:
            out.append(s[p:a]); out.append(new); p = b
        elif kind == 'str':
            out.append(s[p:a - 1]); out.append('(%s ? %s%s%s : %s%s%s)' % (FLAG, q, new, q, q, body, q)); p = b + 1
        else:
            out.append(s[p:a]); out.append('${%s ? `%s` : `%s`}' % (FLAG, new, body)); p = b
    out.append(s[p:])
    r = ''.join(out)
    if not plain: r = PRELUDE + r
    jstok.scan(r)  # still balanced
    open(dst, 'w', encoding='utf-8').write(r)
    print('Chinese: %d strings' % (len(out) // 2))


if __name__ == '__main__':
    main()
