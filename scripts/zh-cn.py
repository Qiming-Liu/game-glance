"""Adds Chinese to the built bundle: each English string in src/locales/zh-CN*.json shows in Chinese when Steam's
language is Chinese, else as it is. zh-CN.json holds quoted strings, zh-CN.sentences.json whole template strings
({} for each value; {1} puts the second one there, {0:n} only its number) and zh-CN.templates.json the text between two
values, for templates no sentence covers. Usage: python3 scripts/zh-cn.py dist/index.js [out.js] [--plain]
(--plain writes Chinese only, as the old zh build did; used to check the rewrite)."""
import json, os, re, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import jstok

LOCALES = os.path.join(HERE, '..', 'src', 'locales')
FLAG = '__GG_ZH'
# Steam's language as the plugin loads: LocalizationManager's locale, else the browser's (Steam starts CEF with -lang).
PRELUDE = ("const " + FLAG + " = (() => { try { const l = globalThis.LocalizationManager?.m_rgLocalesToUse?.[0] ?? navigator.language;"
           " return /^zh/i.test(String(l)); } catch { return false; } })();\n")

LOGCTX = re.compile(r'(console\.\w+\(|\brun\(|libraryTab\(|Error\(|super\(|focusElement\([^()]*,\s*|querySelector(All)?\(|getElementById\(|cls\([^()]*,\s*|className:\s*|data-gg-focus":\s*|\bid:\s*|key:\s*|rule\$?\d?\(\[?)$')
# The lines that look for Steam's own function names (isBluetoothService).
NAMES = re.compile(r"\.every\(\w+ => typeof \w+\[\w+\] === 'function'\)")
CMP = re.compile(r'(===|!==|==|!=|\bcase|\.includes\(|\.has\(|indexOf\(|\.startsWith\(|\.endsWith\()\s*$')


# English words with a second meaning: what comes before them, and the Chinese there.
MEANS = {'Open': (re.compile(r'bits === 0\)\s*return$'), '开放')}


# Where the interface keeps its texts, and what an English one looks like.
SHOWN = re.compile(r'\b(children|label|title|description|subtitle|hint|placeholder|text|name|body|message)\s*:\s*(\[\s*)?$|\btoast\(\s*$')
ENGLISH = re.compile(r'(?=.*[a-z]{2})[A-Z][\w’\',.!?&:()/+ -]*$')
NAMES_KEPT = {'Game Glance', 'Mbps', 'Metacritic', 'ProtonDB', 'Steam'}


def sentences(s, S, plain, used):
    """The code with each template string that S has in full translated."""
    whole = {}
    for t in jstok.scan(s):
        if t[0] == 'tpl': whole.setdefault(t[3], []).append((t[1], t[2]))
    out = []; p = 0
    for start, chunks in sorted(whole.items()):
        key = '{}'.join(s[a:b] for a, b in chunks)
        new = S.get(key)
        # A number formatted for a small label keeps its "h".
        if new is None or start < p or LOGCTX.search(s[max(0, start - 60):start].rstrip()) or '`${formatNumber(' == s[start:start + 16]: continue
        used[key] += 1
        values = [s[a[1] + 2:b[0] - 1] for a, b in zip(chunks, chunks[1:])]
        def fill(m):
            v = values[int(m[1])]
            return '${parseInt(%s, 10)}' % v if m[2] else '${%s}' % v
        zh = '`%s`' % re.sub(r'\{(\d)(:n)?\}', fill, new)
        end = chunks[-1][1] + 1
        out.append(s[p:start]); out.append(sentences(zh if plain else '(%s ? %s : %s)' % (FLAG, zh, s[start:end]), {k: v for k, v in S.items() if v != new}, plain, used)); p = end
    return ''.join(out) + s[p:]


def edits_for(s, D, T):
    edits = []
    for t in jstok.scan(s):
        k, a, b = t[0], t[1], t[2]
        body = s[a:b]
        if k == 'str':
            if body not in D: continue
            before = s[max(0, a - 80):a - 1].rstrip(); after = s[b + 1:b + 3].lstrip()
            q = s[a - 1]
            if NAMES.search(s[b:s.find('\n', b)]): continue
            if re.search(r'(section ===|r\.value ===|r\.text ===)$', before):
                pass
            elif re.search(r'o\.update_state :$', before):
                continue
            elif CMP.search(before) or LOGCTX.search(before) or (after.startswith(':') and before[-1:] in '{,') or re.search(r"\bp\(\s*'[^']*',\s*$", before):
                continue
            new = D[body]
            if body in MEANS and MEANS[body][0].search(before): new = MEANS[body][1]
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


def report(title, texts):
    """List texts in the build log, as a warning where GitHub shows one."""
    if not texts: return
    print('%s%s (%d):' % ('::warning::' if os.environ.get('GITHUB_ACTIONS') else '', title, len(texts)))
    for text in texts: print('  ' + json.dumps(text, ensure_ascii=False))


def untranslated(s, D):
    """English texts the interface seems to show that have no Chinese."""
    found = Counter()
    for t in jstok.scan(s):
        body = s[t[1]:t[2]]
        if t[0] == 'str' and body not in D and body not in NAMES_KEPT and ENGLISH.match(body) and SHOWN.search(s[max(0, t[1] - 60):t[1] - 1]): found[body] += 1
    return sorted(found)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    plain = '--plain' in sys.argv
    src = args[0]; dst = args[1] if len(args) > 1 else src
    D = json.load(open(os.path.join(LOCALES, 'zh-CN.json'), encoding='utf-8'))
    T = json.load(open(os.path.join(LOCALES, 'zh-CN.templates.json'), encoding='utf-8'))
    S = json.load(open(os.path.join(LOCALES, 'zh-CN.sentences.json'), encoding='utf-8'))
    s = open(src, encoding='utf-8').read()
    if FLAG in s: raise SystemExit(src + ' already has Chinese')
    missing = untranslated(s, D)
    used = {'str': Counter(), 'tpl': Counter(), 'sentence': Counter()}
    s = sentences(s, S, plain, used['sentence'])
    out = []; p = 0
    for kind, a, b, body, new, q in edits_for(s, D, T):
        used[kind][body] += 1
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
    # After an upstream update these say which translations its new wording left behind.
    for name, texts, kind in (('zh-CN.json', D, 'str'), ('zh-CN.sentences.json', S, 'sentence'), ('zh-CN.templates.json', T, 'tpl')):
        report('In %s but not in the plugin' % name, [text for text in texts if text not in used[kind]])
    report('English without Chinese', missing)


if __name__ == '__main__':
    main()
