import os
from designs import CSS, TOP, con

HERE = os.path.dirname(os.path.abspath(__file__))
EXTRA = '''<style>
.f2{position:relative;overflow:hidden;border:1px solid #ccc;background:#fff}
.colhead{position:sticky;top:0;background:#fafafa;padding-bottom:5px;border-bottom:1px solid #e3e3e3;margin-bottom:6px}
.lbl{position:absolute;top:8px;right:12px;font-size:11px;color:#b00;font-weight:600}
.rep{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:5px 0;border-top:1px solid #eee}
.rep:first-of-type{border-top:0}
</style>'''
LINES = ['# Digital Twins in Operation: a Short', 'Survey of the Sample Corpus', '', '## 1. Introduction', '',
         'The phrase *digital twin* is applied to', 'systems with very different levels of', 'ambition, and the corpus surveyed here',
         'begins by fixing that vocabulary.', '', '<span class="uh">This survey groups the sample corpus</span>',
         '<span class="uh">into three themes -- keeping the twin</span>', '<span class="uh">true to its asset, using its state…</span>',
         '', '## 2. Keeping the twin true', '', '<span class="uh">A twin is only as trustworthy as its</span>',
         '<span class="uh">last synchronisation.</span> Comparing', 'periodic pull, threshold push and…']
CHIPS = '<span class="c k">Sources 20</span><span class="c k">Style 1</span><span class="c k">Coverage 0</span><span class="c k">Uncited 1</span>'
DOTS = '<div style="font-size:11px;color:#666;margin-top:4px"><span class="dot" style="background:#2a8"></span>Support · <span class="dot" style="background:#d90"></span>Coverage out of date · <span class="dot" style="background:#d90"></span>Uncited re-checking…</div>'
CARDS = ('<div class="card"><span class="tag tv">COVERAGE</span>✓ Whole draft · nothing to judge</div>'
         '<div class="card"><span class="tag ts">STYLE</span><b>Very</b> · line 6</div>'
         '<div class="card"><span class="tag tu">UNCITED</span><b>This survey groups…</b> <span class="c" style="font-size:10.5px">bare</span></div>')
REPORTS = ('<div class="pop" style="right:{r}px;top:{t}px;width:{w}px"><b>Reports</b>'
           '<div class="rep" style="margin-top:4px"><span><span class="dot" style="background:#2a8"></span>Support: 0 min old, 0 sentences changed since</span><span class="mini">Run support…</span></div>'
           '<div class="rep"><span><span class="dot" style="background:#d90"></span>Coverage: out of date</span><span class="mini">Run coverage…</span></div>'
           '<div class="rep"><span><span class="dot" style="background:#d90"></span>Uncited: older than the draft · re-checking…</span><span style="color:#888;font-size:11px">runs after each save</span></div>'
           '<div style="color:#777;margin-top:6px;font-size:11.5px">Each line is a card type that is on. Esc or a click outside closes it.</div></div>')


def code(n=19):
    return ''.join(f'<div><span class="ln">{i+1}</span>{l}</div>' for i, l in enumerate(LINES[:n]))


def head(width_col, types_menu=False, extra=''):
    chips = '<span class="mini">Types ▾ (4 on)</span>' if types_menu else CHIPS
    return (f'<div class="colhead"><div style="display:flex;justify-content:space-between;font-size:12px"><b>Cards · 22</b><span class="mini">Hide ▸</span></div>'
            f'<div class="row" style="padding:4px 0 0">{chips}</div>'
            f'<div class="row" style="padding:4px 0 0"><span class="mini">Filters ▾ (4 on)</span><span class="mini" {extra}>Reports ▾</span></div>{DOTS}</div>')


def wide(fid, w, h, col, anno, label, pop='', types_menu=False, reports_on=False):
    extra = 'style="background:#111;color:#fff;border-color:#111"' if reports_on else ''
    body = (TOP + f'<div class="ed" style="top:122px;height:{h-122-130}px"><div class="code">{code()}</div>'
            f'<div class="cards" style="width:{col}px;flex:none">{head(col, types_menu, extra)}{CARDS}</div></div>')
    return (f'<div class="f2" id="{fid}" style="width:{w}px;height:{h}px">{body}{pop}<div class="lbl">{label}</div>{con()}'
            f'<div class="anno" style="bottom:128px">{anno}</div></div>')


def narrow(fid, w, h, anno, label, open_reports=False):
    bar = ('<div style="border-top:2px solid #bbb;background:#fafafa;padding:6px 8px;position:absolute;left:12px;right:12px;top:{t}px;bottom:130px">'
           '<div style="display:flex;justify-content:space-between;align-items:center;font-size:12px"><b>Cards · 22</b><span class="mini">▾ Close</span></div>'
           '<div class="row" style="padding:4px 0 0"><span class="mini">Types ▾ (4 on)</span><span class="mini">Filters ▾ (4 on)</span>'
           f'<span class="mini" {"style=\"background:#111;color:#fff;border-color:#111\"" if open_reports else ""}>Reports ▾</span></div>'
           f'{DOTS}<div style="margin-top:6px">{CARDS}</div></div>')
    top_bar = ('<div class="t" style="font-size:13px">Digital Twins in Operation…</div>'
               '<div class="bar" style="flex-wrap:wrap;color:#888;font-size:12px;align-items:center"><span class="b">Read</span><span class="b k">Edit</span><span class="b">Gate ○</span><span>(the rest of the toolbar as today)</span></div>'
               '<div class="save"><span class="b k" style="font-size:13px">Save</span>Saved on disk</div>')
    ed = f'<div class="ed" style="top:122px;height:200px"><div class="code">{code(10)}</div></div>'
    pop = REPORTS.format(r=14, t=392, w=w - 40) if open_reports else ''
    return (f'<div class="f2" id="{fid}" style="width:{w}px;height:{h}px">{top_bar}{ed}{bar.format(t=330)}{pop}<div class="lbl">{label}</div>{con()}'
            f'<div class="anno" style="bottom:128px">{anno}</div></div>')


F = [
    wide('C1-1440', 780, 720, 320, 'C at a 1440 px window: the draft pane is about 780 px, the card column 320 px. The header sits at the top of the card column and stays while the cards scroll; the editor starts right under Save.', 'window 1440 · pane 780'),
    wide('C2-reports-open', 780, 720, 320, 'Reports ▾ open: one line per card type that is on, each with its state dot, its full status and its Run button. It opens leftwards over the editor so the lines are not cut. Coverage and Support are run by hand; Uncited re-checks itself after each save, so it has no button.', 'Reports ▾ open',
         pop=REPORTS.format(r=24, t=208, w=470), reports_on=True),
    wide('C3-1024', 660, 720, 320, 'C at a 1024 px window (steps open, agent folded): the pane is about 660 px, still wide enough for the 320 px column, which leaves the editor about 340 px. The four type chips wrap to two lines.', 'window 1024 · pane 660'),
    wide('C4-pane-680-agent-open', 680, 720, 320, 'A pane of 640-700 px (e.g. 1280 px with the agent open). Same as C3. The column never gets narrower than 320 px; below a 640 px pane the cards move under the text (C5).', 'pane 680'),
    narrow('C5-600', 600, 720, 'Under 640 px the cards sit in a drawer under the text, as today. The header is the drawer\'s top: the type chips fold into "Types ▾" so it stays one row, then the status dots. ▾ Close folds the drawer to that one row.', 'window 600 · drawer'),
    narrow('C6-600-reports-open', 600, 720, 'The drawer with Reports ▾ open: the same menu, full drawer width, over the cards.', 'window 600 · Reports ▾ open', open_reports=True),
]
open(os.path.join(HERE, 'c_widths.html'), 'w').write(CSS.replace('</style>', '</style>' + EXTRA, 1) + '\n'.join(F) + '</body></html>')
print(' '.join(f.split('id="')[1].split('"')[0] + ':' + f.split('width:')[1].split('px')[0] for f in F))
