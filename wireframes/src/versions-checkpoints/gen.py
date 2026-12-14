ROWS = [
  ("001","10 Dec 2026 12:38","mark-revision","“re-ground and add predict-correct figure”",False),
  ("002","10 Dec 2026 12:43","agent-run","end · draft-reviser",True),
  ("003","14 Dec 2026 09:58","webapp-bind","you handed the draft to the agent",False),
  ("004","14 Dec 2026 10:05","agent-run","end · webapp turn (Claude Code)",True),
  ("005","14 Dec 2026 10:21","webapp-edit","before your Save over the agent's text",False),
  ("006","14 Dec 2026 10:24","agent-run","start · webapp turn (edited since 005)",True),
  ("007","14 Dec 2026 10:31","agent-run","end · webapp turn (Claude Code)",True),
  ("008","14 Dec 2026 11:02","manual","“sent to supervisor”",False),
]
HEAD = open("head.html").read()
def page(show, notes):
    rows = []
    for n,w,t,a,agent in reversed(ROWS):
        if agent and not show: continue
        bg = "background:#f3f3f3;" if agent else ""
        tc = "dim" if agent else ""
        rows.append(f'<div style="display:flex;align-items:center;padding:7px 10px;border-bottom:1px solid #ccc;{bg}"><span class=mono style="width:46px">{n}</span><span style="width:150px">{w}</span><span class="{tc}" style="width:115px">{t}</span><span class="{tc}" style="width:300px">{a}</span><span class=btn style="padding:1px 9px;font-size:12px">Diff</span>&nbsp;<span class=btn style="padding:1px 9px;font-size:12px">Roll back…</span></div>')
    hidden = sum(r[4] for r in ROWS)
    box = '<span class=box>✓</span>' if show else '<span class=box></span>'
    toggle = f'<div class=row style="margin-top:10px;font-size:13px">{box}Show agent-run checkpoints <span class=chip>{hidden}</span><span style="flex:1"></span><span class=dim small>8 versions · 2.1 MB</span></div>'
    table = ('<div class=panel style="margin-top:8px;padding:0;font-size:12.5px">'
             '<div style="display:flex;padding:6px 10px;background:#eee;font-weight:bold;border-bottom:1px solid #aaa"><span style="width:46px">#</span><span style="width:150px">When</span><span style="width:115px">Taken by</span><span style="width:300px">About</span><span>Use it</span></div>'
             + "".join(rows) + '</div>')
    foot = '' if show else f'<div class="dim small" style="margin-top:8px">{hidden} agent-run checkpoints hidden. They are what <span class=mono>review retention</span> reads.</div>'
    body = f'<div class=cen><div class=b style="font-size:14px">Versions · The State Estimator</div>{toggle}{table}{foot}</div>'
    return HEAD + body + open("tail.html").read() + notes + "</body></html>"
N1 = '''<div class=ann style="left:470px;top:76px">1</div><div class=ann style="left:330px;top:114px">2</div><div class=ann style="left:882px;top:114px">3</div>
<div class=note style="left:330px;top:400px;width:600px;font-size:12px;padding:4px 8px">1 off by default; the chip counts what is hidden, so nothing is silently missing<br>2 date and time to the minute, never the folder name<br>3 the same row everywhere: this table, the Diff/Roll back pickers, and the CLI</div>'''
N2 = '''<div class=ann style="left:470px;top:76px">1</div><div class=ann style="left:790px;top:220px">2</div>
<div class=note style="left:330px;top:520px;width:600px;font-size:12px;padding:4px 8px">1 ticked: every checkpoint shows, greyed so the ones you took stand out<br>2 “start” appears only when someone edited the draft since the previous snapshot; an unchanged start is skipped</div>'''
open("1-versions-default.html","w").write(page(False,N1))
open("2-versions-all.html","w").write(page(True,N2))
