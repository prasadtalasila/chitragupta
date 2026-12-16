import os
HERE = os.path.dirname(os.path.abspath(__file__))
CSS = '''<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;background:#fff;font:13px/1.4 system-ui,sans-serif;color:#222}
.f{width:780px;height:720px;position:relative;overflow:hidden;border:1px solid #ccc;background:#fff}
.t{font:600 14px system-ui;padding:10px 12px;border-bottom:1px solid #e3e3e3}
.bar{display:flex;gap:6px;padding:10px 12px 0}
.b{border:1px solid #ccc;border-radius:6px;padding:5px 11px;font-size:13.5px;background:#fff}
.b.k{background:#111;color:#fff;border-color:#111}
.save{display:flex;gap:10px;align-items:center;padding:8px 12px 0;font-size:12px;color:#777}
.row{display:flex;gap:5px;align-items:center;padding:4px 12px 0;font-size:12px;flex-wrap:wrap}
.lab{width:62px;color:#666}
.c{border:1px solid #ccc;border-radius:12px;padding:1px 9px;font-size:12px;background:#fff;white-space:nowrap}
.c.on{background:#ececec;font-weight:600}
.c.k{background:#111;color:#fff;border-color:#111;font-weight:600}
.c.ghost{color:#888;border-style:dashed}
.st{display:flex;justify-content:space-between;align-items:center;padding:5px 12px 0;font-size:12px}
.mini{border:1px solid #ccc;border-radius:5px;padding:2px 8px;font-size:12px;background:#fff}
.ed{position:absolute;left:12px;right:12px;border:1px solid #ddd;display:flex;background:#fff}
.code{flex:1;font:13px/1.55 ui-monospace,monospace;padding:6px 8px;border-right:1px solid #eee}
.ln{color:#999;display:inline-block;width:22px;text-align:right;margin-right:12px}
.uh{background:#e3f3ef;outline:1px dashed #3a9a7e}
.cards{width:300px;background:#fafafa;padding:6px}
.card{border:1px solid #d5d5d5;border-radius:8px;background:#fff;padding:7px 9px;margin-bottom:8px;font-size:12px}
.tag{font:700 9.5px system-ui;padding:1px 5px;border-radius:3px;margin-right:5px}
.tu{background:#e3f3ef;color:#13654f}.ts{background:#efe6ff;color:#5b2ea6}.tc{background:#e8eefc;color:#2546a8}.tv{background:#fff1dc;color:#8a5200}
.con{position:absolute;left:0;right:0;bottom:0;height:120px;border-top:1px solid #ccc;background:#fff;font-size:12px;padding:6px 12px;color:#555}
.anno{position:absolute;left:10px;right:10px;bottom:128px;background:#fffbe8;border:1px solid #e3c25a;border-radius:6px;padding:6px 9px;font-size:12px;color:#444}
.pop{position:absolute;background:#fff;border:1px solid #aaa;border-radius:8px;box-shadow:0 6px 18px rgba(0,0,0,.18);padding:8px 10px;font-size:12px;z-index:3}
.h{position:absolute;right:12px;font-size:11px;color:#b00;font-weight:600}
.dot{display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:4px;vertical-align:middle}
</style></head><body>'''
TOP = ('<div class="t">Digital Twins in Operation: a Short Survey of the Sample Corpus</div>'
       '<div class="bar"><span class="b">||| Side by side</span><span class="b">Read</span><span class="b k">Edit</span><span class="b">Gate ○</span><span class="b">Stamp ✓</span><span class="b">Hand to agent</span><span class="b">Carry…</span></div>'
       '<div class="save"><span class="b k" style="font-size:13px">Save</span>Saved on disk</div>')
def editor(top, cards_html=None):
    lines = ['# Digital Twins in Operation: a Short', 'Survey of the Sample Corpus', '', '## 1. Introduction', '',
             'The phrase *digital twin* is applied to', 'systems with very different levels of', 'ambition, and the corpus surveyed here',
             'begins by fixing that vocabulary.', '', '<span class="uh">This survey groups the sample corpus</span>',
             '<span class="uh">into three themes -- keeping the twin</span>', '<span class="uh">true to its asset, using its state…</span>',
             '', '## 2. Keeping the twin true', '', '<span class="uh">A twin is only as trustworthy as its</span>',
             '<span class="uh">last synchronisation.</span> Comparing', 'periodic pull, threshold push and…']
    code = ''.join(f'<div><span class="ln">{i+1}</span>{l}</div>' for i, l in enumerate(lines))
    cards = cards_html if cards_html is not None else (
        '<div class="card"><span class="tag tv">COVERAGE</span>✓ Whole draft · nothing to judge</div>'
        '<div class="card"><span class="tag ts">STYLE</span><b>Very</b> · line 6 · suggestion</div>'
        '<div class="card" style="margin-top:40px"><span class="tag tu">UNCITED</span><b>This survey groups…</b> <span class="c" style="font-size:10.5px">bare</span></div>')
    h = 600 - top
    return f'<div class="ed" style="top:{top}px;height:{h}px"><div class="code">{code}</div><div class="cards">{cards}</div></div>'
def con(): return '<div class="con">⌄ Console<br><span style="font-family:monospace">Nothing has run yet.</span></div>'
def frame(fid, body, anno, height_note):
    return f'<div class="f" id="{fid}">{body}<div class="h" style="top:8px">{height_note}</div>{con()}<div class="anno">{anno}</div></div>'

F = []
# 0. today
today = (TOP + '<div class="row"><b style="margin-right:4px">Cards · 22</b><span class="c k">Sources 20</span><span class="c k">Style 1</span><span class="c k">Coverage 0</span><span class="c k">Uncited 1</span><span style="flex:1"></span><span class="mini">Hide ▸</span></div>'
  '<div class="row"><span class="lab">Sources</span><span class="c on">All 20</span><span class="c">Weak 5</span><span class="c">No support 3</span><span class="c">Check 0</span><span class="c">Edited 0</span><span class="c">Accepted 0</span></div>'
  '<div class="row"><span class="lab">Style</span><span class="c on">All 1</span><span class="c">Errors 0</span><span class="c">Warnings 0</span><span class="c">Suggestions 1</span><span class="c">Dismissed 0</span></div>'
  '<div class="row"><span class="lab">Coverage</span><span class="c on">To judge 0</span><span class="c">Rejected 0</span></div>'
  '<div class="row"><span class="lab">Uncited</span><span class="c on">Bare 1</span><span class="c">In a citing block 7</span><span class="c">Accepted 0</span></div>'
  '<div class="st"><span>Support report: 0 min old, 0 sentences changed since</span><span class="mini">Run support…</span></div>'
  '<div class="st"><span>Coverage report: out of date</span><span class="mini">Run coverage…</span></div>'
  '<div class="st"><span>Uncited report: older than the draft</span></div>')
F.append(frame('0-today', today + editor(338), 'Today (this PR merged with #1508): four filter rows and three report lines sit above the editor. With the console open the editor gets 256 px of the 488 px pane and its last line is clipped.', 'header 220 px'))

# A. Filters menu + one status line
a = (TOP + '<div class="row"><b style="margin-right:4px">Cards · 22</b><span class="c k">Sources 20</span><span class="c k">Style 1</span><span class="c k">Coverage 0</span><span class="c k">Uncited 1</span><span class="mini">Filters ▾ (4 on)</span><span style="flex:1"></span><span class="mini">Hide ▸</span></div>'
  '<div class="st"><span><span class="dot" style="background:#2a8"></span>Support 0 min old · <span class="dot" style="background:#d90"></span>Coverage out of date · <span class="dot" style="background:#d90"></span>Uncited re-checking…</span><span class="mini">Reports ▾</span></div>')
popA = ('<div class="pop" style="left:150px;top:172px;width:600px"><b>Filters</b>'
  '<div class="row" style="padding:5px 0 0"><span class="lab">Sources</span><span class="c on">All 20</span><span class="c">Weak 5</span><span class="c">No support 3</span><span class="c">Check 0</span><span class="c">Edited 0</span><span class="c">Accepted 0</span></div>'
  '<div class="row" style="padding:4px 0 0"><span class="lab">Style</span><span class="c on">All 1</span><span class="c">Errors 0</span><span class="c">Warnings 0</span><span class="c">Suggestions 1</span><span class="c">Dismissed 0</span></div>'
  '<div class="row" style="padding:4px 0 0"><span class="lab">Coverage</span><span class="c on">To judge 0</span><span class="c">Rejected 0</span></div>'
  '<div class="row" style="padding:4px 0 0"><span class="lab">Uncited</span><span class="c on">Bare 1</span><span class="c">In a citing block 7</span><span class="c">Accepted 0</span></div>'
  '<div style="color:#777;margin-top:6px">Esc or a click outside closes it. Remembered per view.</div></div>')
popA2 = ('<div class="pop" style="right:14px;top:196px;width:300px"><b>Reports</b>'
  '<div class="st" style="padding:5px 0 0"><span>Support: 0 min old, 0 changed</span><span class="mini">Run support…</span></div>'
  '<div class="st" style="padding:4px 0 0"><span>Coverage: out of date</span><span class="mini">Run coverage…</span></div>'
  '<div class="st" style="padding:4px 0 0"><span>Uncited: re-checking…</span></div></div>')
F.append(frame('A-filters-menu', a + editor(182), 'A · Fold everything into two menus. The type chips stay; every sub-filter row moves into "Filters ▾ (4 on)" (the menu narrow widths already use). The three report lines become one line of coloured dots; "Reports ▾" holds the full lines and their Run buttons. Header: two rows, whatever the number of types.', 'header 58 px'))
F.append(frame('A2-filters-open', a + editor(182), 'A, with Filters ▾ open: every type\'s filter row, as today, in a menu over the cards. Esc or a click outside closes it. Reports ▾ opens the same way with the three report lines and their Run buttons.', 'header 58 px').replace('</div><div class="h"', popA + '</div><div class="h"', 1))

# B. One type at a time
b = (TOP + '<div class="row"><b style="margin-right:4px">Cards · 22</b><span class="c k">Sources 20</span><span class="c k">Style 1</span><span class="c k">Coverage 0</span><span class="c k" style="outline:2px solid #3a9a7e;outline-offset:1px">Uncited 1 ▾</span><span style="flex:1"></span><span class="mini">Hide ▸</span></div>'
  '<div class="row"><span class="lab" style="color:#13654f">Uncited</span><span class="c on">Bare 1</span><span class="c">In a citing block 7</span><span class="c">Accepted 0</span><span style="flex:1"></span><span style="color:#666">older than the draft · re-checking…</span></div>')
F.append(frame('B-one-type-open', b + editor(184), 'B · One type\'s filters at a time. Clicking a chip\'s ▾ opens that type\'s own row underneath: its filters on the left, its report status and Run button on the right. Clicking the chip itself still turns the type on or off. Header: two rows, whatever the number of types. Other types\' filters keep their last setting while closed.', 'header 58 px'))

# C. Header in the card column
cardsC = ('<div style="position:sticky;top:0;background:#fafafa;padding-bottom:4px;border-bottom:1px solid #e3e3e3;margin-bottom:6px">'
  '<div style="display:flex;justify-content:space-between;font-size:12px"><b>Cards · 22</b><span class="mini">Hide ▸</span></div>'
  '<div class="row" style="padding:4px 0 0"><span class="c k">Sources 20</span><span class="c k">Style 1</span><span class="c k">Coverage 0</span><span class="c k">Uncited 1</span></div>'
  '<div class="row" style="padding:4px 0 0"><span class="mini">Filters ▾ (4 on)</span><span class="mini">Reports ▾</span></div>'
  '<div style="font-size:11px;color:#666;margin-top:3px"><span class="dot" style="background:#d90"></span>Coverage out of date · <span class="dot" style="background:#d90"></span>Uncited re-checking…</div></div>'
  '<div class="card"><span class="tag tv">COVERAGE</span>✓ Whole draft · nothing to judge</div>'
  '<div class="card"><span class="tag ts">STYLE</span><b>Very</b> · line 6</div>'
  '<div class="card"><span class="tag tu">UNCITED</span><b>This survey groups…</b> <span class="c" style="font-size:10.5px">bare</span></div>')
F.append(frame('C-header-in-card-column', TOP + editor(122, cardsC), 'C · Move the panel\'s header into the card column, above the cards, and keep it there while the cards scroll. The editor starts right under Save and gets the full pane height. Filters and reports are menus, as in A, because the column is only 300 px wide. Hide ▸ folds header and cards together into the strip.', 'header 0 px over the editor'))

open(os.path.join(HERE, 'designs.html'), 'w').write(CSS + '\n'.join(F) + '</body></html>')
print(' '.join(f.split('id="')[1].split('"')[0] for f in F))
