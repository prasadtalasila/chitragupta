import os
from designs import CSS, TOP, con
from c_widths import EXTRA, LINES, CARDS as ALL_CARDS
CARDS = ALL_CARDS.split('</div>',1)[1]

HERE = os.path.dirname(os.path.abspath(__file__))
MORE = '''<style>
.cap{display:inline-block;border:1.5px solid #222;border-radius:14px;padding:1px 10px;font:600 12px system-ui;white-space:nowrap}
.cap.on{background:#222;color:#fff}
.cap.off{background:#fff;color:#999;border-color:#bbb;text-decoration:line-through}
.fc{display:inline-block;border:1px solid #bbb;border-radius:12px;padding:0 8px;font-size:11.5px;white-space:nowrap;background:#fff}
.fc.on{background:#e6e6e6;font-weight:600;border-color:#999}
.grey .fc,.grey .rl,.grey .mini{color:#bbb;border-color:#ddd;background:#f6f6f6;font-weight:400}
.sec{padding:6px 0;border-top:1px solid #eee}
.sec:first-of-type{border-top:0}
.rl{font-size:11px;color:#555;display:flex;justify-content:space-between;align-items:center;margin-top:3px;gap:6px}
.sw{display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:4px}
.legend{font-size:11px;color:#777}
</style>'''
TONE = {'Sources': '#2546a8', 'Style': '#5b2ea6', 'Coverage': '#8a5200', 'Uncited': '#13654f'}
TYPES = [
    ('Sources', True, [('All 20', 1), ('Weak 5', 0), ('Absent 3', 0), ('Check 0', 0), ('Edited 0', 0), ('Done 0', 0)],
     ('Support: 2 days old, 3 changed', 'Run…')),
    ('Style', True, [('All 1', 1), ('Errors 0', 0), ('Warns 0', 0), ('Hints 1', 0), ('Done 0', 0)], ('Edit view only', None)),
    ('Coverage', False, [('Open 0', 1), ('Done 0', 0)], ('Coverage: out of date', 'Run…')),
    ('Uncited', True, [('Bare 1', 1), ('Nearby 7', 1), ('Done 0', 0)], ('Re-checks after each save', None)),
]
DOTS = ('<div style="font-size:11px;color:#666;margin-top:5px"><span class="dot" style="background:#2a8"></span>Support 2 d · '
        '<span class="dot" style="background:#d90"></span>Coverage stale · <span class="dot" style="background:#d90"></span>Uncited checking…</div>')
UNDO = '<div style="font-size:11px;margin-top:3px;background:#eef6ff;border-radius:4px;padding:2px 6px">Accepted "This survey groups…" · <u>Undo</u></div>'


def caps(names_only=True):
    return ''.join(f'<span class="cap {"on" if on else "off"}" style="{"border-color:" + TONE[n] + ";background:" + TONE[n] if on else ""}">{n}</span>'
                   for n, on, _, _ in TYPES)


def section(t, run_inline=True):
    n, on, fs, (rep, run) = t
    chips = ''.join(f'<span class="fc {"on" if o else ""}">{f}</span>' for f, o in fs)
    btn = f'<span class="mini">{run}</span>' if run else ''
    return (f'<div class="sec {"" if on else "grey"}"><div class="row" style="padding:0;gap:4px">'
            f'<span class="cap {"on" if on else "off"}" style="{"border-color:" + TONE[n] + ";background:" + TONE[n] if on else ""}">{n}</span>{chips}</div>'
            f'<div class="rl"><span>{rep}</span>{btn}</div></div>')


def code(n=19):
    return ''.join(f'<div><span class="ln">{i+1}</span>{l}</div>' for i, l in enumerate(LINES[:n]))


def frame(fid, w, body, anno, label, h=720):
    return (f'<div class="f2" id="{fid}" style="width:{w}px;height:{h}px">{body}<div class="lbl">{label}</div>{con()}'
            f'<div class="anno" style="bottom:128px">{anno}</div></div>')


def wide(col_head, w=780, pop='', cards=CARDS):
    return (TOP + f'<div class="ed" style="top:122px;height:{720-122-130}px"><div class="code">{code()}</div>'
            f'<div class="cards" style="width:320px;flex:none"><div class="colhead">{col_head}</div>{cards}</div></div>{pop}')


NTOP = ('<div class="t" style="font-size:13px">Digital Twins in Operation…</div>'
        '<div class="bar" style="flex-wrap:wrap;color:#888;font-size:12px;align-items:center"><span class="b">Read</span><span class="b k">Edit</span><span class="b">Gate ○</span><span>(rest of the toolbar as today)</span></div>'
        '<div class="save"><span class="b k" style="font-size:13px">Save</span>Saved on disk</div>')


def narrow(drawer_head, pop='', drawer_cards=CARDS):
    return (NTOP + f'<div class="ed" style="top:122px;height:190px"><div class="code">{code(9)}</div></div>'
            f'<div style="border-top:2px solid #bbb;background:#fafafa;padding:6px 8px;position:absolute;left:12px;right:12px;top:322px;bottom:130px;overflow:hidden">'
            f'{drawer_head}<div style="margin-top:6px">{drawer_cards}</div></div>{pop}')


def top(hide='Hide ▸', extra=''):
    return f'<div style="display:flex;justify-content:space-between;align-items:center;font-size:12px"><b>Cards · 22</b>{extra}<span class="mini">{hide}</span></div>'


# ---------- V1: one menu ----------
v1_head = top(extra='<span class="mini" style="margin-left:auto;margin-right:6px">Filters ▾ (4 on)</span>') + f'<div class="row" style="padding:5px 0 0;gap:4px">{caps()}</div>' + DOTS + UNDO
v1_menu = '<div class="pop" style="right:{r}px;top:{t}px;width:{w}px"><b>Filters and reports</b>' + ''.join(section(t) for t in TYPES) + \
    '<div class="legend" style="margin-top:4px">A type\'s capsule turns it on or off, here or in the header. Off greys its filters and report.</div></div>'
# ---------- V2: everything in the column ----------
v2_head = top(hide='Hide ▸') + ''.join(section(t) for t in TYPES) + UNDO
# ---------- V3: shared state filters ----------
v3_state = ('<div class="row" style="padding:5px 0 0;gap:4px"><span class="legend" style="width:34px">Show</span>'
            '<span class="fc on">Open 22</span><span class="fc">Done 0</span><span class="fc">All 22</span><span class="mini" style="margin-left:auto">More ▾</span></div>')
v3_head = top() + f'<div class="row" style="padding:5px 0 0;gap:4px">{caps()}</div>' + v3_state + DOTS + UNDO
v3_more = ('<div class="pop" style="right:{r}px;top:{t}px;width:{w}px"><b>Narrow "Open" further</b>'
           + ''.join(section((n, on, [f for f in fs if not f[0].startswith(("All", "Done", "Open"))] or [('(nothing finer)', 0)], r))
                     for n, on, fs, r in TYPES)
           + '<div class="legend" style="margin-top:4px">Untouched, every open card of an on type shows.</div></div>')
REPORT_POP = ('<div class="pop" style="right:{r}px;top:{t}px;width:{w}px"><b>Coverage report</b>'
              '<div class="rl" style="font-size:12px;margin-top:4px"><span>Out of date: the draft changed after the last run (2 days ago).</span><span class="mini">Run coverage…</span></div>'
              '<div class="legend" style="margin-top:4px">Opened by clicking its dot. Each dot opens its own type\'s report.</div></div>')

nar_v1 = top(hide='▾ Close', extra='<span class="mini" style="margin-left:auto;margin-right:6px">Filters ▾ (4 on)</span>') + f'<div class="row" style="padding:5px 0 0;gap:4px">{caps()}</div>' + DOTS

F = [
    frame('V1-1440', 780, wide(v1_head), 'V1 · One menu (my suggestion, redrawn). Header in the card column: the four type capsules toggle a type on and off (Coverage is off here: outlined, struck through, its cards hidden). Filters ▾ holds every type\'s filters and its report line with Run. The status dots and a live Undo line stay outside.', 'V1 · 1440 · pane 780'),
    frame('V1-1440-menu', 780, wide(v1_head, pop=v1_menu.format(r=24, t=190, w=520)), 'V1 with Filters ▾ open. Each section: the type\'s capsule (same toggle as the header), its filters, its report and Run. Coverage is off, so its filters and report are greyed and cannot be clicked until it is turned on.', 'V1 · menu open'),
    frame('V1-1024', 660, wide(v1_head, w=660), 'V1 at a 1024 px window (pane about 660 px). The column stays 320 px; the four capsules fit on one row because type names carry no counts (counts are on the filter capsules).', 'V1 · 1024 · pane 660', ),
    frame('V1-600', 600, narrow(nar_v1), 'V1 under 640 px: the same header heads the drawer under the text. Filters ▾ opens the same menu at drawer width. ▾ Close folds the drawer to its first two rows.', 'V1 · 600 · drawer'),
    frame('V2-1440', 780, wide(v2_head, cards=CARDS), 'V2 · Everything visible, no menus. One block per type in the column: capsule, its filters, its report line with Run. Off types are greyed in place. The column header is tall (about 230 px) but it sits above the cards, not the editor; the cards scroll beneath it.', 'V2 · 1440'),
    frame('V2-600', 600, narrow(top(hide='▾ Close') + ''.join(section(t) for t in TYPES)), 'V2 under 640 px: the blocks fill the drawer\'s top, so few cards show before scrolling. This is V2\'s weak point.', 'V2 · 600 · drawer'),
    frame('V3-1440', 780, wide(v3_head), 'V3 · One shared filter row. "Done" means the same for every type (accepted, dismissed or rejected), so Open / Done / All works across all of them. The type capsules choose which types count. Finer per-type filters (Weak, Errors, Bare…) sit under More ▾. Reports live behind their dots.', 'V3 · 1440'),
    frame('V3-1440-more', 780, wide(v3_head, pop=v3_more.format(r=24, t=210, w=520)), 'V3 with More ▾ open: only the filters finer than Open, per type. Off types greyed.', 'V3 · More ▾ open'),
    frame('V3-1440-report', 780, wide(v3_head, pop=REPORT_POP.format(r=24, t=232, w=360)), 'V3: clicking the Coverage dot opens that report\'s line and its Run button.', 'V3 · a dot clicked'),
    frame('V3-600', 600, narrow(top(hide='▾ Close') + f'<div class="row" style="padding:5px 0 0;gap:4px">{caps()}</div>' + v3_state + DOTS), 'V3 under 640 px: three rows head the drawer, the same as at 1440.', 'V3 · 600 · drawer'),
]
open(os.path.join(HERE, 'variants.html'), 'w').write(CSS.replace('</style>', '</style>' + EXTRA + MORE, 1) + '\n'.join(F) + '</body></html>')
print(' '.join(f.split('id="')[1].split('"')[0] + ':' + f.split('width:')[1].split('px')[0] for f in F))
