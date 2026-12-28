#!/usr/bin/env python3
"""Build the one-page-per-bolt-size pages, /torque/<size>/, from data/bolts.json.

Each page replaces the old per-class pages (/metric/m10-8.8/, /imperial/1-2-grade-5/) and,
for metric, the coarse-vs-fine page (/thread/m10-coarse-vs-fine/). Those addresses are now
redirect stubs, which this script writes too.

The <head>, site header and footer already in /torque/<size>/index.html are kept; only the
page body between </header> and <footer> is replaced, so re-running is safe.

    python3 scripts/build_size_pages.py
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / 'data/bolts.json').read_text(encoding='utf-8'))
MODIFIED = '2026-12-28'
FINISH = [('Dry', 'K 0.20'), ('Oiled', 'K 0.15'), ('Zinc plated', 'K 0.18'),
          ('Waxed', 'K 0.10'), ('MoS₂', 'K 0.12'), ('Galvanized', 'K 0.25')]
UNITS = ['N·m', 'ft·lbs', 'in·lbs', 'kgf·cm']
NM, FT = 0, 1
ORDER = {'metric': sorted(DATA['metric'], key=lambda s: int(s[1:])),
         'imperial': ['no6', 'no8', 'no10', '1-4', '5-16', '3-8', '7-16', '1-2', '9-16', '5-8',
                      '3-4', '7-8', '1', '1-1-8', '1-1-4', '1-3-8', '1-1-2']}
BY_LABEL = {e['label']: s for k in DATA for s, e in DATA[k].items()}
# Utilities the size pages use that the compiled assets/tailwind.css lacks
CSS = ('.font-normal{font-weight:400}.pb-2{padding-bottom:.5rem}.pb-3{padding-bottom:.75rem}.pb-6{padding-bottom:1.5rem}'
       '.pt-5{padding-top:1.25rem}.py-5{padding-top:1.25rem;padding-bottom:1.25rem}.whitespace-nowrap{white-space:nowrap}'
       'tr[id],div[id]{scroll-margin-top:80px}tr:target{background:#ecfdf5}')
LINK = 'text-emerald-600 hover:text-emerald-800'
CARD = 'bg-white rounded-xl shadow-sm border border-gray-200'

esc = lambda s: html.escape(s, quote=False)
num = lambda s: float(s.replace(',', ''))


def th(cells):
    return ('<thead class="bg-emerald-600 text-white"><tr>' + ''.join(
        f'<th scope="col" class="py-2 px-3 {"text-left" if i == 0 else "text-center"}">{c}</th>'
        for i, c in enumerate(cells)) + '</tr></thead>')


def tr(cells, rid='', bold=()):
    out = f'<tr class="border-b border-gray-100"{f" id={chr(34)}{rid}{chr(34)}" if rid else ""}>'
    for i, c in enumerate(cells):
        if i == 0:
            out += f'<th scope="row" class="py-2 px-3 text-left font-medium text-gray-900 whitespace-nowrap">{c}</th>'
        else:
            out += f'<td class="py-2 px-3 text-center{" font-bold text-emerald-700" if i in bold else ""}{" whitespace-nowrap" if len(c) < 14 else ""}">{c}</td>'
    return out + '</tr>'


def table(head, rows):
    return f'<div class="overflow-x-auto"><table class="w-full text-sm">{th(head)}<tbody>{"".join(rows)}</tbody></table></div>'


def card(title, body, intro='', cid='', pad=False):
    i = f' id="{cid}"' if cid else ''
    p = f'<p class="text-sm text-gray-500 px-6 pb-4">{intro}</p>' if intro else ''
    if pad:
        body = f'<div class="px-6 pb-6">{body}</div>'
    return (f'<div class="{CARD} overflow-hidden"{i}>\n<h2 class="text-xl font-bold text-gray-900 p-6 pb-3">{title}</h2>\n'
            f'{p}{body}\n</div>')


def chart(name, unit, vals):
    """Horizontal bars, lowest torque first."""
    order = sorted(range(6), key=lambda i: num(vals[i]))
    top = num(vals[order[-1]])
    label = '; '.join(f'{FINISH[i][0]} {vals[i]} {unit}' for i in order)
    out = (f'<svg viewBox="0 0 300 202" width="100%" role="img" aria-label="{html.escape(name)} torque by surface condition: {label}" '
           'style="max-width:480px;display:block;font-family:Inter,sans-serif"><line x1="100" y1="4" x2="100" y2="200" stroke="#d1d5db"/>')
    for n, i in enumerate(order):
        y, w = 6 + 32 * n, 144 * num(vals[i]) / top
        out += (f'<text x="92" y="{y + 13}" text-anchor="end" font-size="12" fill="#111827">{FINISH[i][0]}</text>'
                f'<text x="92" y="{y + 26}" text-anchor="end" font-size="10.5" fill="#6b7280">{FINISH[i][1].replace("K ", "K = ")}</text>'
                f'<rect x="101" y="{y + 6}" width="{w:.1f}" height="14" rx="3" fill="#047857"/>'
                f'<text x="{107 + w:.1f}" y="{y + 17}" font-size="12" fill="#374151">{vals[i]}</text>')
    return out + '</svg>'


def picker(e, metric, main):
    word = 'Class' if metric else 'Grade'
    names = ('Coarse', 'Fine') if metric else ('UNC (coarse)', 'UNF (fine)')
    first = next(iter(e['classes'].values()))
    pitch = [f"{names[i]} {first[k]['pitch']} {'mm' if metric else 'TPI'}" for i, k in enumerate(('coarse', 'fine'))]
    opt = lambda items, sel: ''.join(f'<option value="{v}"{" selected" if v == sel else ""}>{t}</option>' for v, t in items)
    sel = 'class="mt-1 w-full border border-gray-300 rounded-lg px-3 py-2 bg-white text-gray-900"'
    data = json.dumps({c: [d['coarse']['t'], d['fine']['t']] for c, d in e['classes'].items()},
                      ensure_ascii=False, separators=(',', ':'))
    main_v = e['classes'][main]['coarse']['t'][0]
    out = ''.join(f'<div><div class="text-2xl font-bold text-emerald-600" data-u="{i}">{main_v[i]}</div>'
                  f'<div class="text-xs text-gray-500">{u}</div></div>' for i, u in (enumerate(UNITS) if metric else [(1, UNITS[1]), (0, UNITS[0]), (2, UNITS[2]), (3, UNITS[3])]))
    return f'''<div id="picker" class="grid md:grid-cols-3 gap-4 mb-4">
<label class="text-sm text-gray-600">{word}<select data-p="c" {sel}>{opt([(c, f"{word} {c}") for c in e["classes"]], main)}</select></label>
<label class="text-sm text-gray-600">Surface condition<select data-p="f" {sel}>{opt([(i, f"{n} ({k})") for i, (n, k) in enumerate(FINISH)], 0)}</select></label>
<label class="text-sm text-gray-600">Thread<select data-p="t" {sel}>{opt(list(enumerate(pitch)), 0)}</select></label>
</div>
<div id="pickerOut" class="grid grid-cols-2 md:grid-cols-4 gap-3 text-center bg-emerald-50 rounded-xl p-4" aria-live="polite">{out}</div>
<script>(function(){{var D={data},p=document.getElementById('picker'),o=document.getElementById('pickerOut');
function v(k){{return p.querySelector('[data-p='+k+']').value}}
function show(){{var r=D[v('c')][v('t')][v('f')];o.querySelectorAll('[data-u]').forEach(function(x){{x.textContent=r[x.dataset.u]}})}}
function fromHash(){{var m=location.hash.match(/^#(?:class|grade)-(.+)$/);if(m&&D[m[1]]){{p.querySelector('[data-p=c]').value=m[1];show()}}}}
p.addEventListener('change',show);window.addEventListener('hashchange',fromHash);show();fromHash()}})();</script>'''


def body(kind, slug, e):
    metric = kind == 'metric'
    L, cl = esc(e['label']), e['classes']
    word, main, high = ('Class', '8.8', '10.9') if metric else ('Grade', '5', '8')
    rid = lambda c: f'{word.lower()}-{c}'
    a, b = (NM, FT) if metric else (FT, NM)          # the unit people expect first
    ua, ub = UNITS[a], UNITS[b]
    m = cl[main]
    dry = m['coarse']['t'][0]
    pc, pf = m['coarse']['pitch'], m['fine']['pitch']
    coarse = f'{L}×{pc}' if metric else f'{L}-{pc} UNC'
    fine = f'{L}×{pf}' if metric else f'{L}-{pf} UNF'
    au = 'mm²' if metric else 'in²'
    fu = 'N' if metric else 'lbs'
    gain = round(100 * (num(m['fine']['area']) / num(m['coarse']['area']) - 1))
    s = []

    s.append(f'''<section class="bg-gradient-to-b from-emerald-50 to-white px-4 py-8">
  <div class="max-w-4xl mx-auto">
    <div class="text-sm text-gray-500 mb-4"><a href="/" class="hover:text-emerald-600">Home</a> &rsaquo; <a href="/{kind}/" class="hover:text-emerald-600">{kind.title()} Bolts</a> &rsaquo; <span class="text-gray-700">{L}</span></div>
    <h1 class="text-3xl md:text-4xl font-bold text-gray-900 mb-3">{L} Bolt Torque Chart</h1>
    <p class="text-gray-600">A dry {coarse} {word.lower() if metric else word} {main} bolt takes <strong>{dry[a]} {ua} ({dry[b]} {ub})</strong>, or {m["coarse"]["t"][1][a]} {ua} with oiled threads. This page has every {L} figure: {len(cl)} {"property classes" if metric else "SAE grades"}, six surface conditions, coarse and fine thread.</p>
  </div>
</section>

<section class="px-4 pb-4 mb-8">
  <div class="max-w-4xl mx-auto space-y-6">''')

    rows = [tr([f'{word} {c}', *(d['coarse']['t'][f][u] for f in (0, 1) for u in (a, b)), f"{d['coarse']['clamp']} {fu}"],
               rid(c), (1,)) for c, d in cl.items()]
    s.append(card(f'{L} torque by {word.lower()}',
                  table([word, f'Dry {ua}', f'Dry {ub}', f'Oiled {ua}', f'Oiled {ub}', 'Clamp load'], rows),
                  f'{coarse}, standard coarse thread. Clamp load is 75% of proof load, the preload each torque is sized to produce.'))
    s.append(card(f'Find your {L} torque', picker(e, metric, main), pad=True))

    p1, p2 = e['practice'][0], ' '.join(e['practice'][1:])
    p2 = (p2.replace('read the in·lbs column on the detail pages', 'use the in·lbs figure above')
          .replace('Every figure on this page is within', 'Most of these figures are within')
          .replace('Treat the values below as', 'Treat the values on this page as'))
    s.append(card(f'{L} torque in practice',
                  f'<p class="text-gray-600 mb-3">{esc(p1)}</p><p class="text-gray-600">{esc(p2)}</p>', pad=True))

    def matrix(k, u):
        return table([word] + [f'{n}<br><span class="font-normal text-xs">{kf}</span>' for n, kf in FINISH],
                     [tr([c if metric else f'Grade {c}', *(r[u] for r in d[k]['t'])], bold=(1,)) for c, d in cl.items()])
    sub = lambda t: f'<h3 class="font-bold text-gray-900 px-6 pt-5 pb-2">{t}</h3>'
    s.append(card(f'{L} torque by surface condition',
                  sub(f'{coarse}, {ua}') + matrix('coarse', a) + sub(f'{coarse}, {ub}') + matrix('coarse', b),
                  'Friction decides how much of the torque becomes clamp load, so use the column that matches the actual finish and lubrication.'))
    lo, hi = m['coarse']['t'][3][a], m['coarse']['t'][5][a]
    s.append(card(f'How much friction changes an {L} {main} bolt' if metric else f'How much friction changes a {L} Grade {main} bolt',
                  chart(f'{e["label"]} {word} {main}', ua, [r[a] for r in m['coarse']['t']]) +
                  f'<p class="text-sm text-gray-600 mt-4">The clamp load is the same in every row. Only the thread friction changes, and it moves the torque from {lo} {ua} waxed to {hi} {ua} hot-dip galvanized.</p>',
                  f'{coarse}, {ua}', pad=True))

    diff = [tr([c if metric else f'Grade {c}', d['coarse']['t'][0][a], d['fine']['t'][0][a], d['coarse']['t'][1][a], d['fine']['t'][1][a]])
            for c, d in cl.items()]
    why = (f'{fine} has a tensile stress area of {m["fine"]["area"]} {au} against {m["coarse"]["area"]} {au} for {coarse}, about {gain}% more. '
           'The bolt can carry more preload, so it takes more torque to reach the same 75% of proof load.')
    when = ('Coarse thread is the default unless a drawing or part number says otherwise. It assembles faster and tolerates minor thread damage. '
            'Fine thread gives finer adjustment and resists loosening under vibration, but it cross-threads more easily.')
    s.append(card(f'{L} coarse vs fine thread',
                  table([word, f'{coarse}<br><span class="font-normal text-xs">dry</span>', f'{fine}<br><span class="font-normal text-xs">dry</span>',
                         f'{coarse}<br><span class="font-normal text-xs">oiled</span>', f'{fine}<br><span class="font-normal text-xs">oiled</span>'], diff) +
                  sub(f'{fine} by surface condition, {ua}') + matrix('fine', a) +
                  f'<div class="px-6 py-5 text-gray-600 space-y-3"><p>{why}</p><p>{when}</p></div>',
                  f'{ua}', 'coarse-vs-fine'))

    s.append(card(f'Which {word.lower()} is your {L} bolt?',
                  table([word, 'Proof', 'Yield', 'Tensile', 'Typical use'],
                        [tr([c if metric else f'Grade {c}', d['proof'], d['yield'], d['tensile'],
                             f'<span class="block text-left text-gray-600" style="min-width:14rem">{esc(d["use"].rstrip("."))}</span>'])
                         for c, d in cl.items()]),
                  (('The class is stamped on the bolt head, for example 8.8 or 10.9.' if int(slug[1:]) >= 5 else
                    'Screws this small often carry no class marking, so check the packaging or part number.') if metric else
                   'Count the radial lines on the bolt head: none is Grade 2, three is Grade 5, six is Grade 8.') +
                  (' Strength values are for this size range.' if not metric else '')))

    s.append(card(f'How the {L} figures are calculated',
                  '<div class="font-mono text-sm space-y-2 text-emerald-900 bg-emerald-50 rounded-lg p-4">' +
                  ''.join(f'<p>{esc(x)}</p>' for x in m['steps']) + '</div>'
                  f'<p class="text-xs text-gray-500 mt-3">{esc(m["src"])} <a href="/about/" class="{LINK}">Full method and sources</a></p>',
                  f'Worked example for {word.lower()} {main}, dry, {coarse}.', pad=True))

    s.append(card(f'{L} bolt dimensions',
                  '<div class="overflow-x-auto"><table class="w-full text-sm"><tbody>' + ''.join(
                      f'<tr class="border-b border-gray-100"><th scope="row" class="py-2 px-6 text-left font-normal text-gray-500">{esc(x)}</th><td class="py-2 px-4 font-medium text-gray-900">{esc(y)}</td></tr>'
                      for x, y in e['dims']) + f'</tbody></table></div><p class="text-xs text-gray-500 px-6 py-4">{esc(e["dimsrc"])}</p>'))

    s.append(f'''<div class="bg-amber-50 border border-amber-200 rounded-xl p-6">
<h2 class="font-bold text-amber-800 mb-2">Before you use these numbers</h2>
<p class="text-sm text-amber-900">They are for standard hex bolts in steel, new and undamaged. If the vehicle or machine maker publishes a torque, use that instead. Threads in aluminium or plastic can strip before the bolt reaches these loads.</p>
</div>''')

    seq = ORDER[kind]
    i = seq.index(slug)
    near = [seq[j] for j in range(max(0, i - 3), min(len(seq), i + 4)) if j != i]
    pill = 'px-3 py-2 rounded-lg border border-gray-200 hover:border-emerald-500 text-sm'
    links = ''.join(f'<a href="/torque/{n}/" class="{pill}">{esc(DATA[kind][n]["label"])}</a>' for n in near)
    other = BY_LABEL.get(e.get('near', ''))
    more = [(f'/{kind}/', f'All {kind} sizes')]
    if other:
        more.append((f'/torque/{other}/', f'Nearest {"inch" if metric else "metric"} size: {esc(e["near"])}'))
    more += [(f'/{kind}/{rid(main) if not metric else "class-8.8"}/', f'{word} {main} in every size'), ('/calculator/', 'Torque calculator'),
             ('/compare/class-8-8-vs-10-9/', 'Class 8.8 vs 10.9') if metric else ('/compare/grade-5-vs-grade-8/', 'Grade 5 vs Grade 8')]
    links += ''.join(f'<a href="{h}" class="{pill} text-emerald-700">{t}</a>' for h, t in more)
    s.append(card('Other sizes and tools', f'<div class="flex flex-wrap gap-2">{links}</div>', pad=True))
    ext = ''.join(f'<li><a href="{h}" class="{LINK}">{esc(t[0])}</a> <span class="text-gray-500">– {esc(t[1])}</span></li>'
                  for h, t in e['links'].items())
    if ext:
        s.append(card(f'{L} thread details on threadspec.org', f'<ul class="space-y-2 text-sm">{ext}</ul>', pad=True))
    s.append('  </div>\n</section>\n')
    return '\n'.join(s)


STUB = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta http-equiv="refresh" content="0;url={to}">
<link rel="canonical" href="https://torquespec.org{path}">
<title>Moved to {label} Bolt Torque</title>
</head>
<body>
<p>This page is now part of <a href="{to}">{label} bolt torque</a>.</p>
</body>
</html>
'''


def stub(old, slug, frag, label):
    f = ROOT / old / 'index.html'
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(STUB.format(to=f'/torque/{slug}/#{frag}', path=f'/torque/{slug}/', label=esc(label)), encoding='utf-8')


def main():
    pages = stubs = 0
    for kind in DATA:
        assert sorted(ORDER[kind]) == sorted(DATA[kind])
        for slug, e in DATA[kind].items():
            f = ROOT / 'torque' / slug / 'index.html'
            s = f.read_text(encoding='utf-8')
            head, rest = s.split('</header>', 1)
            foot = rest[rest.index('<footer'):]
            head = re.sub(r'("headline": )"(?:[^"\\]|\\.)*"', lambda m: m[1] + json.dumps(f'{e["label"]} Bolt Torque Chart', ensure_ascii=False), head)
            head = re.sub(r'("dateModified": )"[^"]*"', rf'\1"{MODIFIED}"', head)
            head = re.sub(r'<style id="size-page">.*?</style>\n', '', head)
            head = head.replace('</head>', f'<style id="size-page">{CSS}</style>\n</head>', 1)
            crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://torquespec.org/"},
                {"@type": "ListItem", "position": 2, "name": f"{kind.title()} Bolts", "item": f"https://torquespec.org/{kind}/"},
                {"@type": "ListItem", "position": 3, "name": e['label'], "item": f"https://torquespec.org/torque/{slug}/"}]}
            head, n = re.subn(r'<script type="application/ld\+json">\{[^\n]*?"BreadcrumbList".*?</script>',
                              lambda _: f'<script type="application/ld+json">{json.dumps(crumbs, ensure_ascii=False)}</script>', head)
            assert n == 1, slug
            f.write_text(head + '</header>\n\n' + body(kind, slug, e) + foot, encoding='utf-8')
            pages += 1
            for c in e['classes']:
                old = f'metric/{slug}-{c}' if kind == 'metric' else f'imperial/{slug}-grade-{c}'
                stub(old, slug, f'{"class" if kind == "metric" else "grade"}-{c}', e['label'])
                stubs += 1
            if kind == 'metric':
                stub(f'thread/{slug}-coarse-vs-fine', slug, 'coarse-vs-fine', e['label'])
                stubs += 1
    print(pages, 'size pages,', stubs, 'redirects')


if __name__ == '__main__':
    main()
