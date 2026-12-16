import os
HERE = os.path.dirname(os.path.abspath(__file__))
css = '<!doctype html><html><head><meta charset="utf-8"><style>' + open(os.path.join(HERE, 'base.css')).read() + '''
.tv{background:#e6f4ef;color:#1d6b4f}
.hd2{color:#1d3f8f;font-weight:700}
.shade{position:absolute;inset:34px 0 0 0;background:rgba(0,0,0,.35)}
.dlg{position:absolute;left:50%;top:120px;transform:translateX(-50%);width:480px;background:#fff;border-radius:8px;box-shadow:0 10px 30px rgba(0,0,0,.3);padding:16px 18px;font-size:13px}
.ta{border:1px solid #999;border-radius:5px;height:54px;padding:6px 8px;color:#999;font-size:12.5px;margin:6px 0}
.code{font:11.5px/1.5 ui-monospace,monospace;background:#f4f4f4;border:1px solid #ddd;border-radius:5px;padding:6px 8px;white-space:pre-wrap;color:#333}
.term{background:#1e1e1e;color:#ddd;font:12.5px/1.55 ui-monospace,monospace;padding:14px 18px;white-space:pre;height:100%}
.term .p{color:#8fd18f}.term .d{color:#999}.term .y{color:#e6c07b}
.toast{position:absolute;right:24px;bottom:70px;background:#222;color:#fff;border-radius:6px;padding:8px 12px;font:13px system-ui}
.done{color:#1d6b33}
.sub2{font-size:11px;color:#666;margin:-2px 0 4px 60px}
.status{font-size:11px;color:#555;margin:-2px 0 8px}
</style></head><body>'''

C = lambda c: f'<span class="cite">[@{c}]</span>'
H = lambda t: f'<span class="hd2">{t}</span>'
def L(n, body, hl=False, dot=None):
    d = f'<span class="dot" style="background:{dot};margin-right:4px"></span>' if dot else ''
    w = ' style="width:44px"' if dot else ''
    b = f'<span class="hl">{body}</span>' if hl else body
    return f'<div><span class="ln"{w}>{d}{n}</span>{b}</div>'

def text(hl=False, dots=False, title=False):
    g = '#1d6b4f' if dots else None
    rows = []
    if title:
        rows += [L(1, H('# Digital Twin Platforms -- Deep Research Report'), dot=g), L(2, '')]
    rows += [
        L(250, H('## Building on a Platform in Practice'), hl, dot=g),
        L(251, ''),
        L(252, H('### What a platform ships versus what a builder must add')),
        L(253, ''),
        L(254, 'OpenTwins illustrates the gap between a platform\'s stated core'),
        L('', 'and the infrastructure required to run it. Its architecture names'),
        L('', 'Eclipse Ditto as its "central piece," but Ditto itself does not'),
        L('', 'ship storage for its own state, historical data retention, or'),
        L('', f'simulation support {C("infante_distributed_2025")}. Builders …'),
        L(255, ''),
        L(256, H('### Documentation maturity as a selection filter')),
        L(257, ''),
        L(258, 'Before any platform\'s technical merits are weighed, its'),
        L('', 'documentation must clear a bar. …'),
    ]
    return ''.join(rows)

row = lambda tag, label, lv, cls, act, bold=False: f'<div class="row"><span class="tag {dict(STYLE="ts",SOURCE="tc",COVERAGE="tv")[tag]}">{tag}</span><span class="grow">{"<b>" if bold else ""}{label}{"</b>" if bold else ""}</span>{f"<span class=\"lv {cls}\">{lv}</span>" if lv else ""}{act}</div>'
mini = lambda t: f'<span class="mini">{t}</span>'
ACT = '<span class="mini">See source</span><span class="mini">Reject</span>'
arrow = '<span style="color:#777">▾</span>'
SEC = '§ Building on a Platform in Practice'
QA = 'Eclipse Ditto Kafka InfluxDB integration digital twin'
QB = 'Kafka bridge Ditto InfluxDB missing component gluing'
SNIP = '"…an architecture based on open-source microservices, built on an event-driven system and based on the actor pattern, is presented. A. Limitations of the Current Architecture: Currently, the architecture of the OpenTwins platform is based on the open-source Eclipse Ditto…"'
CANDS = [
    ('noauthor_modelbased_nodate', 2), ('bellavista_enta_2024', 2), ('kochhar_leading_2023', 2),
    ('robles_composit_2026', 3), ('mulpuru_role_2025', 3), ('lv_digital_2022', 3),
    ('kulkarni_digita_2025', 4), ('toth_human-centric_2023', 4), ('talasila_compos_2025', 5),
    ('muller_reconfiguration_2023', 5)]

rob_open = f"""<div class="open opens"><div style="font-weight:600">Composite Digital Twins: From Formalization to a Scalable, Semantic Graph…</div>
<div class="quote" style="margin:4px 0;font-size:11.5px">{SNIP}</div>
<div style="font-size:11.5px;color:#555">Found by 2 queries, each rank 3:<br>· "{QA}"<br>· "{QB}"<br><span style="color:#777">Both placed here by matching the query to this section's text.</span></div>
<div><span class="btn p">See source</span><span class="btn">Reject</span></div></div>"""

def cov(opened=False, after=False, n=None, show=None):
    if after:
        return f'<div class="card" style="padding:8px 10px"><h4><span>{SEC} · 9 to judge</span><span style="font-weight:400;color:#777">fold ▴</span></h4>' + ''.join(
            row('COVERAGE', f'{k} · rank {r}', '', '', ACT) for k, r in CANDS if k != 'robles_composit_2026')[:99999] + '<div style="font-size:11.5px;color:#777;margin-top:6px">10 already rejected ▸</div></div>'
    rows = CANDS if show is None else CANDS[:show]
    h = f'<div class="card" style="padding:8px 10px"><h4><span>{SEC} · 10 to judge</span><span style="font-weight:400;color:#777">fold ▴</span></h4>'
    for k, r in rows:
        if k == 'robles_composit_2026' and opened:
            h += row('COVERAGE', f'{k} · rank {r} · 2 queries', '', '', arrow, True) + rob_open
        else:
            h += row('COVERAGE', f'{k} · rank {r}' + (' · 2 queries' if k in ('bellavista_enta_2024', 'robles_composit_2026') else ''), '', '', ACT)
    if show is not None and show < len(CANDS):
        h += f'<div style="font-size:11.5px;color:#777;margin-top:4px">… {len(CANDS)-show} more below</div>'
    return h + '<div style="font-size:11.5px;color:#777;margin-top:6px">9 already rejected ▸</div></div>'

src = ('<div class="card" style="padding:8px 10px"><h4><span>Line 254 · 1</span><span style="font-weight:400;color:#777">fold ▴</span></h4>'
       + row('SOURCE', 'infante_distributed_2025 · p. 3', 'weak', 'w', mini('See source')) + '</div>')

def head(compact, view='edit', cov='101', src_n='…', note=True):
    h = '<div class="ph"><span>Cards</span><span class="mini">Hide ▸</span></div>'
    style = '<span class="chip on">Style</span>' if view == 'edit' else '<span class="chip off">Style · Edit view only</span>'
    h += f'<div class="sel" style="margin-bottom:6px"><span class="chip on">Sources</span>{style}<span class="chip on">Coverage {cov}</span>' + ('<span class="mini">Filters ▾</span>' if compact else '') + '</div>'
    if not compact:
        h += '<div class="filt"><span style="color:#777;width:60px">Coverage</span><span class="chip on">To judge</span><span class="chip">Rejected</span></div>'
    if note:
        h += '<div class="status">Coverage: 96 recorded queries · 68 placed at a section, 28 at Whole draft · re-checked on save</div>'
    return h

def page(id, w, h, body, anno, view='Edit', extra='', name='deep-research/digital-twin-platforms.md'):
    tabs = '<span class="tab">Read</span><span class="tab on">Edit</span>' if view == 'Edit' else '<span class="tab on">Read</span><span class="tab">Edit</span>'
    return f'<div class="frame" id="{id}" style="width:{w}px;height:{h}px;margin:0"><div class="bar"><b>{name}</b>{tabs}<span>Render</span><span style="margin-left:auto">{w} px wide</span></div>{body}{extra}<div class="anno">{anno}</div></div>'

F = []
cov_whole_line = '<div class="card" style="padding:8px 10px"><h4><span>§ Lifecycle: DevOps, Evolution, and Operations · 25 to judge</span><span style="font-weight:400;color:#777">at line 275 ▾</span></h4></div>'
F.append(page('c01-edit-1440', 1440, 700,
  f'<div class="cols"><div class="text" style="height:660px">{text(hl=True)}</div><div class="margin" style="width:470px">{head(False)}{cov()}{src}{cov_whole_line}</div></div>',
  'Edit view, 1440 px, on the real dt-platforms draft. A new card type, Coverage, sits beside each ## heading. It lists the papers that the section\'s queries found and the draft cites nowhere, best rank first, with no cap: here 10, plus 9 already in rejected.md (hidden and counted). Every row has See source and Reject side by side. Reject on a row is one click: it writes the fixed reason and shows Undo. Clicking the row itself opens its details.'))
F.append(page('c02-row-open', 1024, 640,
  f'<div class="cols"><div class="text" style="height:600px">{text(hl=True)}</div><div class="margin" style="width:420px">{head(True, note=False)}{cov(opened=True, show=5)}</div></div>',
  'A row opened: the title, the passage the search matched, and every query that found the paper with its rank, plus how each query was placed at this section. Buttons: See source and Reject…. Nothing inserts a citation.'))
dlg = f"""<div class="shade"></div><div class="dlg"><div style="font:600 15px system-ui;margin-bottom:6px">Reject robles_composit_2026 for this draft?</div>
<div style="font-size:12.5px;color:#444">It stays out of the draft and is hidden from every Coverage card. The next revision reads it from rejected.md.</div>
<div style="font:600 12px system-ui;margin-top:10px">Reason <span style="font-weight:400;color:#777">(optional)</span></div>
<div class="ta">e.g. OpenTwins architecture already covered by infante_distributed_2025</div>
<div style="font-size:11.5px;color:#555;margin:6px 0 3px">This row is added to rejected.md:</div>
<div class="code">| robles_composit_2026 | {QA} | rejected from coverage card, no reason given |</div>
<div style="font-size:11px;color:#777;margin-top:4px">A typed reason replaces the last cell. The query is the one that ranked the paper best.</div>
<div style="text-align:right;margin-top:8px"><span class="btn">Cancel</span><span class="btn p">Reject</span></div></div>"""
F.append(page('c04-after-reject', 1024, 560,
  f'<div class="cols"><div class="text" style="height:520px">{text()}</div><div class="margin" style="width:420px">{head(True, cov="100", note=False)}{cov(after=True)}</div></div>',
  'One-click Reject on a row: no box. rejected.md gets the row with "rejected from coverage card, no reason given"; the row leaves the card (10 → 9 to judge) and a toast offers Undo and Add reason for a few seconds.',
  extra='<div class="toast">Rejected robles_composit_2026 · written to rejected.md &nbsp;<u style="color:#9cf">Undo</u> &nbsp;<u style="color:#9cf">Add reason</u></div>'))
R = [
  ('robles_composit_2026', 3, 'rejected from coverage card, no reason given', 'from this card, 2026-12-16', True),
  ('bellavista_exploiting_2024', 1, 'overlapping claim content with kept bellavista_entanglement-aware_2024; not double-counted', 'written while drafting', False),
  ('ullah_micado-edge_2021', 2, 'general edge/cloud continuum, not DT-platform-specific enough', 'written while drafting', False),
  ('noauthor_survey_nodate', 3, 'duplicate record of gil_survey_2024', 'written while drafting', False),
]
rej = f'<div class="card" style="padding:8px 10px"><h4><span>{SEC} · rejected · 10</span><span style="font-weight:400;color:#777">fold ▴</span></h4>'
for k, r, why, src_, mine in R:
    rej += row('COVERAGE', f'{k} · rank {r}', 'rejected', 'grey', mini('Unreject') if mine else '')
    rej += f'<div class="sub2">"{why}" · {src_}</div>'
rej += '<div style="font-size:11.5px;color:#777;margin-top:4px">… 6 more</div></div>'
F.append(page('c05-rejected-filter', 1024, 560,
  f'<div class="cols"><div class="text" style="height:520px">{text()}</div><div class="margin" style="width:420px">{head(True, cov="100", note=False).replace("Filters ▾", "Filters ▾ (Rejected)")}{rej}</div></div>',
  'The Rejected filter shows each rejected paper with its reason from rejected.md. Unreject appears only on rows a card wrote. The hand-written rows stay, so the card never deletes your own reasoning. CLI: review coverage &lt;draft&gt; --unreject &lt;citekey&gt;.'))
W = [('noauthor_impa_nodate', 1, 'open source digital twin platform documentation gaps developer experience'),
     ('song_digital_2023', 1, 'ISO 23247 reference architecture digital twin manufacturing'),
     ('zech_digital_2024', 1, 'vendor lock-in Azure IoT Functions battery of services additional costs'),
     ('xiang_when_2026', 1, 'lack of reproducibility digital twin research benchmarks'),
     ('lu_framework_2024', 1, 'digital twin case studies subjective evaluation no quantitative benchmark')]
whole = '<div class="card" style="padding:8px 10px"><h4><span>Whole draft · 39 to judge</span><span style="font-weight:400;color:#777">fold ▴</span></h4><div style="font-size:11px;color:#666;margin-bottom:4px">28 queries that fit no single section, e.g. "digital twin platform architecture"</div>'
for k, r, q in W:
    whole += row('COVERAGE', f'{k} · rank {r}', '', '', ACT) + f'<div class="sub2" style="margin-top:-4px">"{q}"</div>'
whole += '<div style="font-size:11.5px;color:#777;margin-top:4px">… 34 more · 23 already rejected ▸</div></div>'
F.append(page('c06-whole-draft-group', 1024, 640,
  f'<div class="cols"><div class="text" style="height:600px">{text(title=True)}</div><div class="margin" style="width:420px">{head(True, note=False)}{whole}</div></div>',
  'Queries that fit no single section go to a "Whole draft" card at the title line. If queries placed at different sections find the same paper, it shows under each; rejecting it once hides it everywhere.'))
pop = """<div class="pop" style="right:20px;top:110px;width:340px;left:auto"><div style="font:600 12px system-ui;margin-bottom:6px">Filters</div>
<div class="filt"><span style="color:#777;width:60px">Sources</span><span class="chip on">All</span><span class="chip">Weak</span><span class="chip">No support</span><span class="chip">Check</span><span class="chip">Edited</span><span class="chip">Accepted</span></div>
<div class="filt"><span style="color:#777;width:60px">Style</span><span class="chip on">All</span><span class="chip">Errors</span><span class="chip">Warnings</span><span class="chip">Suggestions</span><span class="chip">Dismissed</span></div>
<div class="filt"><span style="color:#777;width:60px">Coverage</span><span class="chip on">To judge</span><span class="chip">Rejected</span></div>
<div style="font-size:11px;color:#777">Coverage adds its own row, as each card type does.</div></div>"""
F.append(page('c07-filters', 1024, 500,
  f'<div class="cols"><div class="text" style="height:460px">{text()}</div><div class="margin" style="width:420px">{head(True, note=False)}<div style="opacity:.3">{cov(show=4)}</div></div></div>',
  'Filters ▾ gains a Coverage row: To judge (default) or Rejected.', extra=pop))
P304 = 'V. A SCALABLE ARCHITECTURE FOR CDTS'
P305 = 'This section describes the proposed architecture based on the OpenTwins platform to allows the creation and execution of DTs, either atomic or composite, according to the previously defined modeling approach. To do so, we first analyze the limitations of the current OpenTwins platform in relation to these requirements. Subsequently, a scalable architecture based on open-source microservices, built on an event-driven system and based on the actor pattern, is presented.'
P306 = 'A. Limitations of the Current Architecture'
P307 = 'Currently, the architecture of the OpenTwins platform is based on the open-source Eclipse Ditto [66] framework, which provides DT management. The Apache Kafka [67] messaging broker is also used to transmit events generated by the DTs, whose information is stored in an InfluxDB [68] time series database via the Telegraf [69] collector. …'
def ov(inner, foot=''):
    return f"""<div class="overlay"><div class="sheet" style="width:820px;height:540px"><div class="hd" style="align-items:flex-start"><div><div style="font:600 15px system-ui">robles_composit_2026 · Composite Digital Twins: From Formalization to a Scalable, Semantic Graph… · p. 13</div>
<div style="font-size:12.5px;color:#666;margin-top:3px">Found for {SEC} by “{QA}”, rank 3 · not cited in this draft</div></div><span class="btn p" style="margin:0">✕</span></div>
<div style="flex:1;overflow:hidden;padding:12px 18px;background:#fafafa;font:14px/1.6 Georgia,serif">{inner}
<div style="margin-top:10px;font:12px system-ui"><span class="btn">Open whole paper</span>{foot}</div></div></div></div>"""
match = f'<div class="card" style="outline:2px solid #e3c25a;background:#fff8dc"><div style="font:600 11px system-ui;color:#7a5200;margin-bottom:4px">p. 13 · matched passage</div>{P305}</div>'
ctx = lambda t: f'<div class="ctx">{t}</div>'
REJ = '<span class="btn" style="float:right">Reject…</span>'
F.append(page('c08-see-source', 1024, 640, '<div class="cols" style="filter:blur(1px)"><div class="text" style="height:600px"></div></div>' + ov('<span class="more">▲ Show the passage before</span>' + match + '<span class="more">▼ Show the passage after</span>', REJ),
  'See source: the Source cards overlay (SourceOverlay), same conventions. It opens on the passage the coverage search retrieved, found by digest. The line under the title says which query found it, instead of "Cited at line …". ✕ or Esc closes it. Proposed: Reject… in the footer (the Source overlay has no actions).'))
F.append(page('c08b-see-source-context', 1024, 640, '<div class="cols" style="filter:blur(1px)"><div class="text" style="height:600px"></div></div>' + ov('<span class="more">▲ Show the passage before</span>' + ctx('p. 13 · ' + P304) + match + ctx('p. 13 · ' + P306) + ctx('p. 13 · ' + P307) + '<span class="more">▼ Show the passage after</span>', REJ),
  'After one "before" and two "after" clicks. The search snippet ran across three passages (this one, the heading and the next paragraph). The overlay marks the one holding most of it, and the rest are a click away.'))
inline = f"""<div style="clear:both;margin-top:10px;border:1px solid #bbb;border-radius:8px;background:#fff;padding:10px 12px;font:12.5px system-ui">
<div style="font-weight:600;margin-bottom:4px">Reject robles_composit_2026 for this draft · reason <span style="font-weight:400;color:#777">(optional)</span></div>
<div class="ta" style="height:40px">e.g. OpenTwins architecture already covered by infante_distributed_2025</div>
<div style="font-size:11px;color:#666">Writes to rejected.md: <code>| robles_composit_2026 | {QA} | &lt;reason, or "rejected from coverage card, no reason given"&gt; |</code></div>
<div style="text-align:right"><span class="btn">Cancel</span><span class="btn p">Reject</span></div></div>"""
F.append(page('c03-reject-in-overlay', 1024, 680, '<div class="cols" style="filter:blur(1px)"><div class="text" style="height:640px"></div></div>' + ov('<span class="more">▲ Show the passage before</span>' + match + '<span class="more">▼ Show the passage after</span>', inline).replace('<div class="sheet" style="width:820px;height:540px">','<div class="sheet" style="width:820px;height:580px">'),
  'Reject… in the overlay footer opens the reason box inside the overlay, below the passage, with no second dialog. The reason is optional. On Reject the overlay closes and the row leaves the card; Cancel folds the box away.'))
S139 = 'Eclipse Ditto: It acts as a central piece that shapes the DT schematic, establishes the connection of data received, etc.'
S141 = 'MongoDB: Auxiliary DB used to store data relative to Eclipse Ditto components.'
sov = f"""<div class="overlay"><div class="sheet" style="width:820px;height:540px"><div class="hd" style="align-items:flex-start"><div><div style="font:600 15px system-ui">infante_distributed_2025 · p. 3</div>
<div style="font-size:12.5px;color:#666;margin-top:3px">Cited at line 254: “Its architecture names Eclipse Ditto as its "central piece," but Ditto itself does not ship storage for its own state, historical data retention, or simulation support.”</div></div><span class="btn p" style="margin:0">✕</span></div>
<div style="flex:1;overflow:hidden;padding:12px 18px;background:#fafafa;font:14px/1.6 Georgia,serif"><span class="more">▲ Show the passage before</span>
<div class="card" style="outline:2px solid #e3c25a;background:#fff8dc"><div style="font:600 11px system-ui;color:#7a5200;margin-bottom:4px">p. 3 · matched passage · wording: weak</div>{S139}</div>
<div class="ctx">p. 3 · {S141}</div>
<span class="more">▼ Show the passage after</span>
<div style="margin-top:10px;font:12px system-ui"><span class="btn">Open whole paper</span><span style="float:right"><span class="btn">Accept</span><span class="btn">Rephrase</span></span></div></div></div></div>"""
F.append(page('c13-sources-overlay-actions', 1024, 600, '<div class="cols" style="filter:blur(1px)"><div class="text" style="height:560px"></div></div>' + sov,
  'Change to the shipped Sources overlay (#1486): a flagged citation (weak, no support, check) now shows its card’s actions, Accept and Rephrase, in the same footer. Accept closes the overlay with the usual Undo toast; Rephrase closes it and selects the sentence in Edit view. A supported citation has an empty footer. Real finding: line 254, wording weak.'))
prose = ('<div class="prose" style="border-right:1px solid #ddd"><div style="font:700 21px Georgia,serif;margin-bottom:10px" class="hl">Building on a Platform in Practice</div>'
  '<div style="font:700 16px Georgia,serif;margin:6px 0">What a platform ships versus what a builder must add</div>OpenTwins illustrates the gap between a platform\'s stated core and the infrastructure required to run it. Its architecture names Eclipse Ditto as its "central piece," but Ditto itself does not ship storage for its own state, historical data retention, or simulation support (Infante et al., 2025). Builders adopting OpenTwins must supply MongoDB …'
  '<div style="font:700 16px Georgia,serif;margin:14px 0 6px">Documentation maturity as a selection filter</div>Before any platform\'s technical merits are weighed, its documentation must clear a bar. …</div>')
F.append(page('c09-read-1440', 1440, 640,
  f'<div class="cols">{prose}<div class="margin" style="width:470px">{head(False, "read", note=False)}{cov(show=6)}</div></div>',
  'Read view, 1440 px: Coverage cards line up with the rendered ## headings. Hidden by default in Read view, as Sources are.', view='Read'))
F.append(page('c10-drawer-600', 600, 900,
  f'<div class="text" style="height:300px;border-right:0;font-size:12px">{text(hl=True)}</div><div class="drawer"><div class="ph"><span>Cards <span style="font-weight:400;color:#777">for lines on screen</span></span><span class="mini">▾ Close</span></div><div class="sel" style="margin-bottom:6px"><span class="chip on">Sources</span><span class="chip on">Style</span><span class="chip on">Coverage 101</span><span class="mini">Filters ▾</span></div>{cov(opened=True, show=5)}</div>',
  'Under 640 px: cards in the drawer below the text, as for the other card types.'))
DR = 'content/drafts/deep-research/digital-twin-platforms.md'
term = f"""<span class="p">$</span> python -m chitragupta.review coverage {DR} --section "Building on a Platform in Practice"
<span class="d">Building on a Platform in Practice · 10 to judge · 9 already rejected · 9 queries placed here</span>

  rank  citekey                        query
  2     noauthor_modelbased_nodate     effort reduction system setup evolving metamodel AML4DT
  2     bellavista_enta_2024           cloud to edge continuum digital twin microservices serverless…
  2     kochhar_leading_2023           tipping point participation supply demand platform
  3     robles_composit_2026           Eclipse Ditto Kafka InfluxDB integration digital twin
  …     6 more

<span class="p">$</span> python -m chitragupta.review coverage {DR} \\
      --reject robles_composit_2026 --reason "OpenTwins architecture already covered by infante_distributed_2025"
<span class="y">rejected.md</span>: added robles_composit_2026 ({QA})

<span class="p">$</span> python -m chitragupta.review coverage {DR} --unreject robles_composit_2026
<span class="y">rejected.md</span>: removed robles_composit_2026 (a row this command wrote)"""
F.append(f'<div class="frame" id="c11-cli" style="width:1100px;height:520px;margin:0"><div class="term">{term}</div><div class="anno">CLI parity: --section prints the rows the card shows, plus --reject (with an optional --reason) and --unreject. Without --query, the queries come from retrieval.md, as review agenda already does. Rejecting and unrejecting are human-only policy rows, so an agent cannot reject a paper for you.</div></div>')
empty = '<div class="card stale" style="padding:8px 10px;font-size:12px">Coverage needs the queries this draft was retrieved with, and its dossier has no retrieval.md rows. No queries are made up to fill the gap.</div>'
F.append(page('c12-no-queries', 1024, 400,
  f'<div class="cols"><div class="text" style="height:360px">{text()}</div><div class="margin" style="width:400px"><div class="ph"><span>Cards</span><span class="mini">Hide ▸</span></div><div class="sel"><span class="chip on">Sources</span><span class="chip on">Style</span><span class="chip off">Coverage · no recorded queries</span></div>{empty}</div></div>',
  'A draft with no recorded queries (illustrated on the same text): the Coverage chip is disabled and says why.'))
open(os.path.join(HERE, 'coverage.html'), 'w').write(css + '\n'.join(F) + '</body></html>')
