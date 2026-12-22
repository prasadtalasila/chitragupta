import json,re,html,sys
from pathlib import Path
sys.path.insert(0,'/workspace/.claude/worktrees/bridge-cse_013sgX9dDXSwsKkt1o6nW3bN')
from chitragupta.core.review.passage_diff import annotate, one_line
D=Path('/workspace/content/drafts'); R=Path('/workspace/content/review'); B='books/digital-twins-for-software-engineers/'
def md(t): return re.sub(r'\*([^*]+)\*',r'<em>\1</em>',re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',html.escape(t,False)))
def lc(t,i): l=t.count('\n',0,i)+1; return l,i-(t.rfind('\n',0,i)+1)
def f(d,text,line,key,tier,also=None,**k):
    x=next(x for x in d if x['line']==line and x['citekey']==key and x['tier']==tier)
    assert text[x['char_start']:x['char_end']]==x['draft_text']
    (a,b),(c,e)=lc(text,x['char_start']),lc(text,x['char_end'])
    o={n:x[n] for n in('id','citekey','page','matched_words','line','cites_source')}
    o.update(draft_text=' '.join(x['draft_text'].split()),span=dict(from_line=a,from_col=b,to_line=c,to_col=e),also=also,
      kind={'exact':'copied','skip-gram':'near copy'}.get(tier) or ('restated, cited' if x['cites_source'] else 'restated'),**k)
    if x['source_text']:
        dr,s=annotate(one_line(x['draft_text']),one_line(x['source_text'])); o.update(draft_html=md(dr),source_html=md(s))
    return o
tt=(D/'thesis-chapter/dt-ecosystem.tex').read_text(); td=json.load(open('/tmp/wf1528/thesis.json'))['findings']
def book(n): return (D/B/(n+'.md')).read_text(), json.loads((R/B/(n+'.verbatim.json')).read_text())['findings']
mart=f(td,tt,894,'martinelli_hierarchical_2024','exact'); mich=f(td,tt,925,'michael_model-driven_nodate','embedding')
T=dict(text=tt,latex=True,draft='thesis-chapter/dt-ecosystem.tex',top=886)
dt,dd=book('05-data-for-digital-twins'); wt,wd=book('01-why-anyone-pays-for-a-digital-twin')
name=f(dd,dt,813,'jacoby_open-source_2023','exact',also='the same words are in noauthor_summary_nodate, p. 10')
false=f(wd,wt,295,'van_schalkwyk_achieving_2023','embedding')
S={
'01-edit-default':dict(T,findings=[mart,mich],w=1440,height=640,note='Edit view at the default 320 px. Line 894 copies the source without quotation marks, so its card is open. The restatement at line 925 cites its source, so it is hidden.'),
'02-cited-on-320':dict({**T,'top':913},findings=[mart,mich],filter=['open','cited'],w=1440,height=760,note='The Cited filter is on: the restatement at line 925 now has a card. Bold = only that side has the word; italic = the draft dropped it.'),
'03-cited-on-dragged-600':dict({**T,'top':913},findings=[mart,mich],filter=['open','cited'],panel=600,w=1440,height=760,note='The same cards after dragging the bar to 600 px. Both texts take fewer lines, and the paper and page fit in the title.'),
'04-filters':dict(T,findings=[mart,mich],menu=1,w=1440,height=640,note='Filters: Open is the default, Cited adds restatements that cite their source, Done shows accepted passages. The zeros of the other four types are placeholders.'),
'05-copied-name':dict(text=dt,latex=False,draft=B+'05-data-for-digital-twins.md',top=804,findings=[name],w=1440,height=600,note='A copied name that cannot be reworded: Accept. The same words matched in two papers make one card. Quote it is missing because the paragraph does not cite the paper.'),
'06-false-match':dict(text=wt,latex=False,draft=B+'01-why-anyone-pays-for-a-digital-twin.md',top=287,findings=[false],w=1440,height=600,note='A restatement whose source is not cited, here a false match: Accept.'),
'07-accepted':dict(T,findings=[dict(mart,accepted=True),mich],filter=['accepted'],toast=dict(line=894),w=1440,height=600,note='After Accept on copied prose, with the Done filter on. Undo and Unaccept bring the card back.'),
'08-narrow':dict(T,findings=[mart,mich],filter=['open','cited'],w=620,height=1000,note='Below 640 px the cards sit under the text, as today; the box is taller than today so an open card fits.'),
}
Path('/tmp/wf1528/scenes.json').write_text(json.dumps(S))
