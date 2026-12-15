css = open('/tmp/wf/wf4.html').read().split('<body>')[0]
css += '''<style>
.note2{font-size:11.5px;color:#7a5200;background:#fff6e0;border-radius:4px;padding:3px 6px;margin:4px 0}
.note3{font-size:11.5px;color:#444;background:#eef2fb;border-radius:4px;padding:3px 6px;margin:4px 0}
.status{font-size:11px;color:#555;margin:-2px 0 8px;display:flex;gap:6px;align-items:center}
.dlg{position:absolute;left:50%;top:150px;transform:translateX(-50%);width:440px;background:#fff;border-radius:8px;box-shadow:0 10px 30px rgba(0,0,0,.3);padding:16px 18px;font-size:13px}
.shade{position:absolute;inset:34px 0 0 0;background:rgba(0,0,0,.35)}
</style>'''
W = lambda c: f'<u style="text-decoration:wavy underline #c08400">{c}</u>'
C = lambda c: f'<span class="cite">{c}</span>'
def L(n, body, hl=False, dot=None):
    d = f'<span class="dot" style="background:{dot};margin-right:4px"></span>' if dot else ''
    w = ' style="width:44px"' if dot else ''
    b = f'<span class="hl">{body}</span>' if hl else body
    return f'<div><span class="ln"{w}>{d}{n}</span>{b}</div>'
def text(dots=False):
    o, b = ('#c08400', '#2546a8') if dots else (None, None)
    return ''.join([
        L(12, 'Industrial adoption lags the rhetoric.'),
        L(13, f'Most surveyed systems {W("were described")} as twins but', dot=o),
        L(14, f'{W("are very often")} {W("considered")} shadows {C("[@sample_dt_factory_2022;")}', True, dot=b),
        L(15, f'{C("@sample_dt_sync_2023; @sample_dt_overview_2024]")}.', True),
        L(16, f'The gap is {W("very")} important for control, and most', dot=o),
        L(17, f'deployments closed the loop {C("[@sample_dt_factory_2022]")}.', dot=b)])
row = lambda tag, label, lv, cls, act, bold=False: f'<div class="row"><span class="tag {"ts" if tag=="STYLE" else "tc"}">{tag}</span><span class="grow">{"<b>" if bold else ""}{label}{"</b>" if bold else ""}</span><span class="lv {cls}">{lv}</span>{act}</div>'
mini = lambda t: f'<span class="mini">{t}</span>'
arrow = '<span style="color:#777">▾</span>'
vale_open = '<div class="open">"very often": cut "very", or say how often.<div><span class="btn">Fix: "often"</span><span class="btn">Fix: "frequently"</span><span class="btn">Dismiss</span><span class="btn">Edit here</span></div></div>'
sync_open = '''<div class="open opens"><div class="quote" style="margin:0 0 4px">p. 2 · "…the virtual entity can only observe the physical entity…"</div><span class="pill weak">wording: weak</span><span class="pill grey">entailment 0.88 · p. 6</span>
<div class="note3">The 0.88 is for a different passage, on p. 6, which the entailment model chose. <u>Open p. 6</u></div><div><span class="btn p">See source</span><span class="btn">Accept</span><span class="btn">Rephrase</span></div></div>'''
fac_open = '''<div class="open opens"><div class="quote" style="margin:0 0 4px">p. 4 · "Of the 43 deployments reviewed, 28 met only the criteria of a digital shadow…"</div><span class="pill ok">wording: supported</span><span class="pill grey">entailment 0.08</span>
<div class="note2">Same words, different claim: read the passage before trusting this citation.</div><div><span class="btn p">See source</span><span class="btn">Accept</span><span class="btn">Rephrase</span></div></div>'''
def g1(opened=True):
    return ('<div class="card" style="padding:8px 10px"><h4><span>Lines 13–15 · 7</span><span style="font-weight:400;color:#777">fold ▴</span></h4>'
      + row('SOURCE', 'sample_dt_overview_2024', 'no support', 'e', mini('See source'))
      + row('SOURCE', 'sample_dt_sync_2023 · p. 2', 'weak', 'w', arrow if opened else mini('See source'), opened) + (sync_open if opened else '')
      + row('STYLE', 'Passive voice "were described"', 'warning', 'w', mini('Dismiss'))
      + row('STYLE', 'Vale.Very "very often"', 'warning', 'w', arrow if opened else mini('Dismiss'), opened) + (vale_open if opened else '')
      + row('STYLE', 'Passive voice "considered"', 'warning', 'w', mini('Dismiss'))
      + row('STYLE', 'Weasel "often"', 'suggestion', 's', mini('Dismiss'))
      + row('SOURCE', 'sample_dt_factory_2022 · p. 4', 'supported', 's', mini('See source')) + '</div>')
def g2(opened=True):
    return ('<div class="card" style="padding:8px 10px"><h4><span>Lines 16–17 · 2</span><span style="font-weight:400;color:#777">fold ▴</span></h4>'
      + row('SOURCE', 'sample_dt_factory_2022 · p. 4', 'check', 'w', arrow if opened else mini('See source'), opened) + (fac_open if opened else '')
      + row('STYLE', 'Vale.Very "very"', 'warning', 'w', mini('Fix: "important"')) + '</div>')
status = '<div class="status">Support report: 2 days old, 3 sentences changed since <span class="mini">Run support…</span></div>'
def head(compact, view='edit'):
    h = '<div class="ph"><span>Cards · 9</span><span class="mini">Hide ▸</span></div>'
    if view == 'edit':
        h += '<div class="sel" style="margin-bottom:6px"><span class="chip on">Sources 4</span><span class="chip on">Style 5</span>' + ('<span class="mini">Filters ▾</span>' if compact else '') + '</div>'
    else:
        h += '<div class="sel" style="margin-bottom:6px"><span class="chip on">Sources 4</span><span class="chip off">Style · Edit view only</span>' + ('<span class="mini">Filters ▾</span>' if compact else '') + '</div>'
    if not compact:
        h += '<div class="filt"><span style="color:#777;width:52px">Sources</span><span class="chip on">All</span><span class="chip">Weak</span><span class="chip">No support</span><span class="chip">Check</span><span class="chip">Edited</span><span class="chip">Accepted</span></div>'
        if view == 'edit':
            h += '<div class="filt"><span style="color:#777;width:52px">Style</span><span class="chip on">All</span><span class="chip">Errors</span><span class="chip">Warnings</span><span class="chip">Suggestions</span><span class="chip">Dismissed</span></div>'
    return h + status
def page(id, w, h, body, anno, view='Edit', extra=''):
    tabs = '<span class="tab">Read</span><span class="tab on">Edit</span>' if view == 'Edit' else '<span class="tab on">Read</span><span class="tab">Edit</span>'
    return f'<div class="frame" id="{id}" style="width:{w}px;height:{h}px;margin:0"><div class="bar"><b>dt-survey.md</b>{tabs}<span>Render</span><span style="margin-left:auto">{w} px wide</span></div>{body}{extra}<div class="anno">{anno}</div></div>'
F = []
F.append(page('f01', 1440, 1180, f'<div class="cols"><div class="text" style="height:1140px">{text()}</div><div class="margin" style="width:420px">{head(False)}{g1()}{g2()}</div></div>',
  'Edit view, 1440 px. Group cards per line range, worst rows first. Each row has one quick action; clicking a row opens its full detail. Flagged source rows (weak, no support, check) open to See source · Accept · Rephrase; supported rows offer See source only. "check" = among the 5 lowest entailment scores whose wording reads supported.'))
F.append(page('f02', 1024, 820, f'<div class="cols"><div class="text" style="height:780px">{text()}</div><div class="margin" style="width:340px">{head(True)}{g1(False)}{g2(False)}</div></div>',
  'Edit view, 1024 px. The sub-filters fold into Filters ▾. Every row is closed here.'))
pop = '''<div class="pop" style="right:20px;top:150px;width:320px;left:auto"><div style="font:600 12px system-ui;margin-bottom:6px">Filters</div>
<div class="filt"><span style="color:#777;width:52px">Sources</span><span class="chip">All</span><span class="chip on">Weak</span><span class="chip on">No support</span><span class="chip">Check</span><span class="chip">Edited</span><span class="chip">Accepted</span></div>
<div class="filt"><span style="color:#777;width:52px">Style</span><span class="chip on">All</span><span class="chip">Errors</span><span class="chip">Warnings</span><span class="chip">Suggestions</span><span class="chip">Dismissed</span></div>
<div style="font-size:11px;color:#777">Each card type adds its own row. Remembered per view.</div></div>'''
F.append(page('f03', 1024, 520, f'<div class="cols"><div class="text" style="height:480px">{text()}</div><div class="margin" style="width:340px">{head(True)}<div style="opacity:.3">{g1(False)}</div></div></div>',
  'Filters ▾ open. "Check" = wording and entailment disagree. "Accepted" lists sources accepted in the review agenda; "Dismissed" lists style findings.', extra=pop))
rail = '<div class="rail"><span>◂</span><span style="writing-mode:vertical-rl">Cards · 9</span><span class="dot" style="background:#2546a8;margin:0"></span><span style="font-size:10px">4</span><span class="dot" style="background:#c08400;margin:0"></span><span style="font-size:10px">5</span></div>'
F.append(page('f04', 1024, 420, f'<div class="cols"><div class="text" style="height:380px">{text(True)}</div>{rail}</div>',
  'Hidden: Hide ▸ or Alt+C folds the panel into a strip showing the counts. Dots beside line numbers mark lines with cards. Click the strip or a dot to reopen.'))
F.append(page('f05', 600, 1120, f'<div class="text" style="height:280px;border-right:0">{text()}</div><div class="drawer"><div class="ph"><span>Cards · 9 <span style="font-weight:400;color:#777">for lines on screen</span></span><span class="mini">▾ Close</span></div><div class="sel" style="margin-bottom:6px"><span class="chip on">Sources 4</span><span class="chip on">Style 5</span><span class="mini">Filters ▾</span></div>{status}{g1()}</div>',
  'Under 640 px: the cards sit in a drawer below the text, as Style cards do today.'))
F.append(page('f06', 600, 480, f'<div class="text" style="height:300px;border-right:0">{text(True)}</div><div class="drawer" style="padding:6px 10px"><div class="ph" style="margin:0"><span>Cards · 9 <span class="tag tc" style="margin-left:6px">4</span><span class="tag ts">5</span></span><span class="mini">▴ Open</span></div></div>',
  'Under 640 px, hidden: one bar with the counts. The dots beside line numbers stay.'))
prose = ('<div class="prose" style="border-right:1px solid #ddd">Industrial adoption lags the rhetoric. <span class="hl">Most surveyed systems were described as twins but are very often considered shadows '
  + C('sample_dt_factory_2022') + ' ' + C('sample_dt_sync_2023') + ' ' + C('sample_dt_overview_2024') + '.</span> The gap is very important for control, and most deployments closed the loop ' + C('sample_dt_factory_2022') + '.</div>')
rg1 = ('<div class="card" style="padding:8px 10px"><h4><span>¶ 1 · 3 sources</span><span style="font-weight:400;color:#777">fold ▴</span></h4>'
  + row('SOURCE', 'sample_dt_overview_2024', 'no support', 'e', mini('See source'))
  + row('SOURCE', 'sample_dt_sync_2023 · p. 2', 'weak', 'w', arrow, True) + sync_open
  + row('SOURCE', 'sample_dt_factory_2022 · p. 4', 'supported', 's', mini('See source')) + '</div>')
F.append(page('f07', 1440, 700, f'<div class="cols">{prose}<div class="margin" style="width:420px">{head(False, "read")}{rg1}</div></div>',
  'Read view, 1440 px: the same panel showing Sources only (Style is Edit-only for now). The cards line up with the rendered paragraph. Rephrase switches to Edit view with the sentence selected. Hidden by default in Read view.', view='Read'))
ov_head = '<div class="hd"><span><b>sample_dt_factory_2022</b> · A Digital Twin on the Factory Floor · p. 4</span><span><span class="btn">Open whole paper</span><span class="btn p">✕ Close (Esc)</span></span></div>'
match = '<div class="card" style="outline:2px solid #e3c25a;background:#fff8dc"><div style="font:600 11px system-ui;color:#7a5200;margin-bottom:4px">p. 4 · matched passage · wording: supported · entailment 0.97</div>Of the 43 deployments reviewed, 28 met only the criteria of a digital shadow: data flowed from the physical object to the model, never back.</div>'
cited = '<div style="font:12px system-ui;color:#666;margin-bottom:6px">Cited at line 14: “…were described as twins but are very often considered shadows”</div>'
ctx = lambda t: f'<div class="ctx">{t}</div>'
def ov(inner): return f'<div class="overlay"><div class="sheet">{ov_head}<div style="flex:1;overflow:hidden;padding:14px 18px;background:#fafafa;font:14px/1.6 Georgia,serif">{cited}{inner}</div></div></div>'
F.append(page('f08', 1024, 600, '<div class="cols" style="filter:blur(1px)"><div class="text" style="height:560px"></div></div>' + ov('<span class="more">▲ Show the passage before</span>' + match + '<span class="more">▼ Show the passage after</span>'),
  'See source: the Corpus page reader in an overlay, opened on the matched passage, which it finds by text digest. ✕ or Esc closes it.'))
F.append(page('f09', 1024, 600, '<div class="cols" style="filter:blur(1px)"><div class="text" style="height:560px"></div></div>' + ov('<span class="more">▲ Show the passage before</span>' + ctx('p. 4 · Results. A deployment counted as a twin only when data flowed in both directions without manual transfer.') + match + ctx('p. 4 · The remaining 15 closed the loop through operator approval of each command.') + '<span class="more">▼ Show the passage after</span>'),
  'After one click on "before" and one on "after". If a re-sync re-parsed the paper and the passage is gone, the overlay says so instead of guessing.'))
three = '<div><span class="btn p">See source</span><span class="btn">Accept</span><span class="btn">Rephrase</span></div>'
accA = '<div class="card" style="padding:8px 10px"><h4><span>Lines 13–15 · 7</span><span style="font-weight:400;color:#777">fold ▴</span></h4>' + row('SOURCE', 'sample_dt_overview_2024', 'no support', 'e', arrow, True) + '<div class="open opens"><div style="font-size:11.5px;color:#555">No passage in this paper shares the sentence\'s key words, so See source opens the paper at its start.</div><span class="pill none">wording: no support found</span><span class="pill grey">entailment 0.12</span>' + three + '</div>' + row('SOURCE', 'sample_dt_sync_2023 · p. 2', 'weak', 'w', mini('See source')) + row('STYLE', 'Passive voice "were described"', 'warning', 'w', mini('Dismiss')) + '</div>'
F.append(page('f10', 1024, 560, f'<div class="cols"><div class="text" style="height:520px">{text()}</div><div class="margin" style="width:360px">{head(True)}{accA}</div></div>',
  'A "no support" row opened: the same three buttons as "weak". Accept runs review agenda --accept for this sentence and citation, with no reason. The draft is not changed. Only a person can do it (policy row 83, tier 4).'))
accB = '<div class="card" style="padding:8px 10px"><h4><span>Lines 13–15 · 6</span><span style="font-weight:400;color:#777">fold ▴</span></h4>' + row('SOURCE', 'sample_dt_sync_2023 · p. 2', 'weak', 'w', mini('See source')) + row('STYLE', 'Passive voice "were described"', 'warning', 'w', mini('Dismiss')) + '</div>'
toast = '<div style="position:absolute;right:24px;bottom:70px;background:#222;color:#fff;border-radius:6px;padding:8px 12px;font:13px system-ui">Accepted sample_dt_overview_2024 · line 15 &nbsp;<u style="color:#9cf">Undo</u></div>'
F.append(page('f10b', 1024, 560, f'<div class="cols"><div class="text" style="height:520px">{text()}</div><div class="margin" style="width:360px">{head(True).replace("Sources 4","Sources 3")}{accB}</div></div>',
  'After Accept: the row leaves the group (it is listed under the Accepted filter), and "Accepted · Undo" shows for a few seconds.', extra=toast))
done = '''<div class="card" style="padding:8px 10px"><h4><span>Accepted and dismissed · 2</span></h4>
''' + row('SOURCE', 'sample_dt_overview_2024 · line 15', 'accepted', 'grey', mini('Un-accept')) + '''<div style="font-size:11px;color:#666;margin:-2px 0 4px 60px">no passage shares the sentence's key words</div>
''' + row('STYLE', 'Passive voice "were described" · line 13', 'dismissed', 'grey', mini('Restore')) + '<div style="font-size:11px;color:#666;margin:-2px 0 4px 60px">2026-12-14 · no reason</div></div>'
F.append(page('f11', 1024, 440, f'<div class="cols"><div class="text" style="height:400px">{text()}</div><div class="margin" style="width:360px">{head(True).replace("Filters ▾", "Filters ▾ (Accepted, Dismissed)")}{done}</div></div>',
  'Accepted sources and dismissed style findings, each with a way to undo it. CLI: review agenda &lt;draft&gt; --unaccept &lt;id&gt;.'))
dlg = '''<div class="shade"></div><div class="dlg"><div style="font:600 15px system-ui;margin-bottom:8px">Run the support check?</div>
It scores all <b>23 citations</b> in this draft with an entailment model.<ul style="margin:8px 0;padding-left:18px;font-size:12.5px">
<li>The last run on this draft took <b>7 min 40 s</b>; expect about the same.</li><li>It runs in the background. You can keep editing; cards update when it finishes.</li><li>It needs the <code>enrich</code> extra (installed).</li></ul>
<div style="text-align:right"><span class="btn">Cancel</span><span class="btn p">Run support</span></div></div>'''
F.append(page('f12', 1024, 520, f'<div class="cols"><div class="text" style="height:480px">{text()}</div><div class="margin" style="width:340px">{head(True)}{g1(False)}</div></div>',
  'Run support… asks first: how many citations, how long the last run took (or "can take several minutes" with no earlier run), and that it runs in the background.', extra=dlg))
open('/tmp/wf/final2.html', 'w').write(css + '<body>' + '\n'.join(F) + '</body></html>')
import re
print(' '.join(f"{m.group(1)}:{m.group(2)}x{m.group(3)}" for m in re.finditer(r'id="(f\d+)" style="width:(\d+)px;height:(\d+)px', open('/tmp/wf/final2.html').read())))
