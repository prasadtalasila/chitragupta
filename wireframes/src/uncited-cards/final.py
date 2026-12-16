import os, re
HERE = os.path.dirname(os.path.abspath(__file__))
css = open(os.path.join(HERE, 'base.html')).read().split('<body>')[0]
css += '''<style>
.tu{background:#e3f3ef;color:#13654f}.tc{background:#e8eefc;color:#2546a8}
.uh{background:#e3f3ef;outline:1px dashed #3a9a7e}
.ub{background:#d3ece5;color:#13654f}.ui{background:#eef6f3;color:#3d6e60}
.opu{background:#f2faf7;border-color:#c4e3d9}
.note3{font-size:11.5px;color:#444;background:#eef2fb;border-radius:4px;padding:3px 6px;margin:4px 0}
.status{font-size:11px;color:#555;margin:-2px 0 8px}
.hit{border-top:1px solid #e3e3e3;padding:5px 0}
.hit .t{font:600 11.5px system-ui}.hit .q{font:italic 12px/1.4 Georgia,serif;color:#333;margin:2px 0}
.dashed{border:1px dashed #888;border-radius:6px;padding:0 4px}
</style>'''
U = lambda c: f'<span class="uh">{c}</span>'
C = lambda c: f'<span class="cite">{c}</span>'
def L(n, body, dot=None):
    d = f'<span class="dot" style="background:{dot};margin-right:4px"></span>' if dot else ''
    return f'<div><span class="ln"{" style=width:44px" if dot else ""}>{d}{n}</span>{body}</div>'
def text(edited=False):
    l16 = 'This survey groups the sample corpus into four themes -- keeping the' if edited else 'This survey groups the sample corpus into three themes -- keeping the'
    return ''.join([
        L(14, f'this definition, shadows {C("[@sample_dt_overview_2024]")}.'),
        L(15, ''),
        L(16, U(l16)),
        L(17, U('twin true to its asset, using its state stream, and integrating it with')),
        L(18, U('everything else -- and closes with the gaps the corpus leaves open.')),
        L(19, ''),
        L(20, '## 2. Keeping the twin true'),
        L(21, ''),
        L(22, f'{U("A twin is only as trustworthy as its last synchronisation.")} Comparing'),
        L(23, 'periodic pull, threshold push and event-driven flows across nine'),
        L(24, 'simulated production cells, event-driven synchronisation reduced'),
        L(25, 'transmitted volume by 71 percent against one-second polling while'),
        L(26, f'holding worst-case staleness under two seconds {C("[@sample_dt_sync_2023]")}.'),
    ])
row = lambda tag, cls, label, lv, lvc, act, bold=False: f'<div class="row"><span class="tag {cls}">{tag}</span><span class="grow">{"<b>" if bold else ""}{label}{"</b>" if bold else ""}</span><span class="lv {lvc}">{lv}</span>{act}</div>'
mini = lambda t: f'<span class="mini">{t}</span>'
arrow = '<span style="color:#777">▾</span>'
B = lambda t, p=False: f'<span class="btn{" p" if p else ""}">{t}</span>'
bare_open = ('<div class="open opu"><div style="font:italic 12px/1.4 Georgia,serif">“This survey groups the sample corpus into three themes -- keeping the twin true to its asset, using its state stream, and integrating it with everything else -- and closes with the gaps the corpus leaves open.”</div>'
  '<div style="font-size:11px;color:#666;margin-top:3px">§ 1. Introduction · no citation in this paragraph</div>'
  + B('Find a source', True) + B('Accept') + B('Edit here') + '</div>')
def g16(opened=True, edited=False):
    if edited:
        return ('<div class="card" style="padding:8px 10px"><h4><span>Lines 16–18 · 1</span></h4>'
          + '<div class="dashed">' + row('UNCITED', 'tu', 'This survey groups the sample corpus into…', 'bare', 'ub', '') + '<div style="font-size:11px;color:#666;padding:0 0 4px">edited, re-checks after save · Find a source and Accept wait until then</div></div>'
          + B('Edit here') + '</div>')
    return ('<div class="card" style="padding:8px 10px"><h4><span>Lines 16–18 · 1</span><span style="font-weight:400;color:#777">fold ▴</span></h4>'
      + row('UNCITED', 'tu', 'This survey groups the sample corpus into…', 'bare', 'ub', arrow if opened else mini('Find a source'), opened)
      + (bare_open if opened else '') + '</div>')
def g22(inblock=False):
    rows = ''
    if inblock:
        rows += row('UNCITED', 'tu', 'A twin is only as trustworthy as its last…', 'in a citing block', 'ui', mini('Find a source'))
    rows += row('SOURCE', 'tc', 'sample_dt_sync_2023 · p. 1', 'supported', 's', mini('See source'))
    n = 2 if inblock else 1
    return f'<div class="card" style="padding:8px 10px"><h4><span>Lines 22–26 · {n}</span><span style="font-weight:400;color:#777">fold ▴</span></h4>{rows}</div>'
def status(t='Uncited: checked at the last save, 2 min ago'):
    return f'<div class="status">{t}</div>'
def head(compact, view='edit', u='Uncited 1', filt=('Bare',), extra=''):
    h = '<div class="ph"><span>Cards</span><span class="mini">Hide ▸</span></div>'
    style = '<span class="chip on">Style 0</span>' if view == 'edit' else '<span class="chip off">Style · Edit view only</span>'
    h += f'<div class="sel" style="margin-bottom:6px"><span class="chip on">Sources 1</span>{style}<span class="chip on">{u}</span>' + ('<span class="mini">Filters ▾' + extra + '</span>' if compact else '') + '</div>'
    if not compact:
        chips = ''.join(f'<span class="chip{" on" if k in filt else ""}">{k}</span>' for k in ('Bare', 'In a citing block', 'Accepted'))
        h += f'<div class="filt"><span style="color:#777;width:52px">Uncited</span>{chips}</div>'
        h += '<div class="filt"><span style="color:#777;width:52px">Sources</span><span class="chip on">All</span><span class="chip">Weak</span><span class="chip">No support</span><span class="chip">Check</span><span class="chip">Edited</span><span class="chip">Accepted</span></div>'
    return h
def page(id, w, h, body, anno, view='Edit', extra='', name='dt-overview/survey.md'):
    tabs = '<span class="tab">Read</span><span class="tab on">Edit</span>' if view == 'Edit' else '<span class="tab on">Read</span><span class="tab">Edit</span>'
    return f'<div class="frame" id="{id}" style="width:{w}px;height:{h}px;margin:0"><div class="bar"><b>{name}</b>{tabs}<span>Render</span><span style="margin-left:auto">{w} px wide</span></div>{body}{extra}<div class="anno">{anno}</div></div>'
F = []
F.append(page('01-edit-1440', 1440, 640,
  f'<div class="cols"><div class="text" style="height:600px">{text()}</div><div class="margin" style="width:440px">{head(False)}{status()}{g16()}{g22()}</div></div>',
  'Edit view, 1440 px. A third chip, Uncited, beside Sources and Style. Uncited sentences are tinted green in the text. Default filter: Bare, so only the sentence at line 16 (its paragraph cites nothing) shows. Its row opens to Find a source · Accept · Edit here.'))
hits = ''.join(
  f'<div class="hit"><div class="t">{i}. {t}</div><div style="font-size:11px;color:#666">{k} · p. {p}</div><div class="q">“{q}”</div>{B("Copy citation")}</div>'
  for i, (k, t, p, q) in enumerate([
    ('sample_std_interop_2021', 'Interoperability Standards for Industrial Asset Models: a Field Guide', 1, 'Digital-twin pilots rarely die of modelling problems; they die of integration. Every asset on a real site speaks the protocol its vendor shipped a decade ago…'),
    ('sample_dt_factory_2022', 'A Digital Twin on the Factory Floor: an Eighteen-Month Case Study', 1, 'The twin began as a monitoring dashboard and ended as the plant’s scheduling authority…'),
  ], 1))
find = ('<div class="card" style="padding:8px 10px"><h4><span>Line 58 · 1</span><span style="font-weight:400;color:#777">fold ▴</span></h4>'
  + row('UNCITED', 'tu', 'Twin pilots rarely die of modelling problems…', 'in a citing block', 'ui', arrow, True)
  + '<div class="open opu"><div style="font:italic 12px/1.4 Georgia,serif">“Twin pilots rarely die of modelling problems; they die of integration.”</div>'
  + '<div style="font-size:11px;color:#666;margin:3px 0 4px">§ 4. Integrating with everything else · the paragraph cites sample_std_interop_2021 elsewhere</div>'
  + '<div style="font:600 11.5px system-ui;margin-top:4px">Corpus passages for this sentence</div>' + hits
  + '<div class="note3">Nothing is inserted. Copy citation copies <code>[@sample_std_interop_2021]</code>; paste it where you want it. CLI: <code>draft retrieve search "Twin pilots rarely…"</code></div>'
  + B('Accept') + B('Edit here') + '</div></div>')
t58 = ''.join([L(56, '## 4. Integrating with everything else'), L(57, ''), L(58, U('Twin pilots rarely die of modelling problems; they die of integration.')),
  L(59, 'Interoperability requires agreement at three layers -- transport,'), L(60, 'syntax and semantics -- and only the first two can be bought as mature'),
  L(61, f'standards {C("[@sample_std_interop_2021]")}. The practical instrument for the')])
F.append(page('02-find-a-source', 1440, 760,
  f'<div class="cols"><div class="text" style="height:720px">{t58}</div><div class="margin" style="width:440px">{head(False, filt=("Bare", "In a citing block"), u="Uncited 8")}{find}</div></div>',
  'Find a source on an in-block sentence (both Bare and In a citing block are on). It runs the read-only draft retrieve search on the sentence alone and lists the passages it returns, all from the ledger. Nothing is logged in retrieval.md and nothing is written to the draft.'))
pop = '''<div class="pop" style="right:20px;top:110px;width:330px;left:auto"><div style="font:600 12px system-ui;margin-bottom:6px">Filters</div>
<div class="filt"><span style="color:#777;width:52px">Uncited</span><span class="chip on">Bare</span><span class="chip on">In a citing block</span><span class="chip">Accepted</span></div>
<div class="filt"><span style="color:#777;width:52px">Sources</span><span class="chip on">All</span><span class="chip">Weak</span><span class="chip">No support</span><span class="chip">Check</span><span class="chip">Edited</span><span class="chip">Accepted</span></div>
<div class="filt"><span style="color:#777;width:52px">Style</span><span class="chip on">All</span><span class="chip">Errors</span><span class="chip">Warnings</span><span class="chip">Suggestions</span><span class="chip">Dismissed</span></div>
<div style="font-size:11px;color:#666">Uncited: Bare is the default. Several can be on at once. Bare rows sort above in-block rows.</div></div>'''
F.append(page('03-filters-1024', 1024, 560,
  f'<div class="cols"><div class="text" style="height:520px">{text()}</div><div class="margin" style="width:340px">{head(True, u="Uncited 8")}<div style="opacity:.3">{g16(False)}{g22(True)}</div></div></div>',
  'At 1024 px the filters fold into Filters ▾. Turning on "In a citing block" adds line 22, which shares its paragraph with a citation.', extra=pop))
toast = '<div style="position:absolute;right:24px;bottom:70px;background:#222;color:#fff;border-radius:6px;padding:8px 12px;font:13px system-ui">Accepted the uncited sentence at line 16 &nbsp;<u style="color:#9cf">Undo</u></div>'
F.append(page('04-accepted-undo', 1024, 520,
  f'<div class="cols"><div class="text" style="height:480px">{text()}</div><div class="margin" style="width:340px">{head(True, u="Uncited 0")}{status()}{g22()}</div></div>',
  'After Accept: review agenda --accept with the card’s id, which is now the agenda’s own id (section heading + sentence). The row leaves for the Accepted filter; "Undo" shows for a few seconds. The draft is not changed. Renaming the section brings the sentence back.', extra=toast))
acc = ('<div class="card" style="padding:8px 10px"><h4><span>Accepted · 1</span></h4>'
  + row('UNCITED', 'tu', 'This survey groups the sample corpus… · line 16', 'accepted', 'grey', mini('Unaccept'))
  + '<div style="font-size:11px;color:#666;margin:-2px 0 4px 66px">§ 1. Introduction · CLI: review agenda &lt;draft&gt; --unaccept 3f9c2a71b0de</div></div>')
F.append(page('05-accepted-filter', 1024, 420,
  f'<div class="cols"><div class="text" style="height:380px">{text()}</div><div class="margin" style="width:340px">{head(True, u="Uncited 0", extra=" (Accepted)")}{acc}</div></div>',
  'The Accepted filter lists accepted sentences, each with Unaccept (policy row 123, human only). The id shown is illustrative.'))
F.append(page('06-edited-unsaved', 1024, 460,
  f'<div class="cols"><div class="text" style="height:420px">{text(edited=True)}</div><div class="margin" style="width:340px">{head(True)}{status("Unsaved changes · Uncited re-checks after save")}{g16(edited=True)}{g22()}</div></div>',
  'The author changed "three" to "four" and has not saved. The card is dashed and never shown as current: Find a source and Accept wait for the save. After the save the cards are current at once; only Accept waits a moment for the report to be re-filed.'))
prose = ('<div class="prose" style="border-right:1px solid #ddd">The phrase <i>digital twin</i> is applied to systems with very different levels of ambition… data flowing automatically both ways ' + C('sample_dt_overview_2024') + '.'
  + '<p>' + U('This survey groups the sample corpus into three themes — keeping the twin true to its asset, using its state stream, and integrating it with everything else — and closes with the gaps the corpus leaves open.') + '</p>'
  + '<h3 style="font-family:system-ui">2. Keeping the twin true</h3>' + U('A twin is only as trustworthy as its last synchronisation.') + ' Comparing periodic pull, threshold push and event-driven flows across nine simulated production cells… ' + C('sample_dt_sync_2023') + '.</div>')
F.append(page('07-read-1440', 1440, 640,
  f'<div class="cols">{prose}<div class="margin" style="width:440px">{head(False, "read")}{status()}<div style="height:70px"></div>{g16()}</div></div>',
  'Read view, 1440 px. The same cards beside the rendered paragraph; hidden by default in Read view, as Sources are. Edit here switches to Edit view with the sentence selected.', view='Read'))
tut = ('<div class="ph"><span>Cards</span><span class="mini">Hide ▸</span></div><div class="sel"><span class="chip on">Sources 0</span><span class="chip on">Style 3</span><span class="chip off">Uncited · none</span></div>'
  '<div class="note3">Uncited prose is ordinary in a tutorial, so this draft gets no Uncited cards. (Genre from scope.md.) To check it anyway: <code>review uncited &lt;draft&gt; --genre survey</code>.</div>')
F.append(page('08-ordinary-genre', 1024, 360,
  f'<div class="cols"><div class="text" style="height:320px">{L(1, "# Detect a Stale Digital Twin in Twenty Minutes")}{L(2, "")}{L(3, "You will build a staleness monitor for a simulated digital twin: a")}{L(4, "script that watches a twin's state file and says, on every read,")}{L(5, "whether the value can be trusted. By the end you will see the monitor")}</div><div class="margin" style="width:340px">{tut}</div></div>',
  'A tutorial: the panel says why there are no Uncited cards instead of showing an empty list that reads as "checked and clean".', name='dt-overview/staleness-tutorial.md'))
out = os.path.join(HERE, 'final.html')
open(out, 'w').write(css + '<body>' + '\n'.join(F) + '</body></html>')
print(' '.join(re.findall(r'class="frame" id="([^"]+)"', open(out).read())))
