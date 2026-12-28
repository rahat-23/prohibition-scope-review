"""Rebuild the journal figures after analyze.py. Requires matplotlib."""
from pathlib import Path
import csv,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
root=Path(__file__).resolve().parent
out=root/'journal_figures';out.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'pdf.fonttype':42,'text.color':'#182D40'})
navy='#1D415B';teal='#01665D';red='#A23E23';gray='#516273';light='#EBF2F5'
def canvas(w,h):
    fig=plt.figure(figsize=(w/72,h/72));ax=fig.add_axes((0,0,1,1),xlim=(0,w),ylim=(h,0));ax.axis('off')
    return fig,ax
def label(x,y,t,b=False,c=navy,z=9,a='left'):
    ax.text(x,y,t,ha=a,va='center',fontsize=z,fontweight='bold' if b else 'normal',color=c)
def rect(x,y,w,h,c):ax.add_patch(Rectangle((x,y),w,h,fc=c,ec='none'))
def save(n):
    fig.savefig(out/(n+'.pdf'),metadata={'CreationDate':None,'ModDate':None});plt.close(fig)
def rows(file):
    with (root/'analysis'/(file+'.csv')).open() as f:return list(csv.DictReader(f))
from frozen import study
example={g['variant']:g for g in study()[1].values() if g['world_id']=='test-world-001' and g['family']=='evidence_change'}
q=example['matching_obligation']['formal_query']
assert [q[k].replace(' 001','') for k in ('sender','recipient','action','object')]==['inspection agent','compliance agent','transmit','maintenance notice']
assert q['system']=='Onyx Console 001' and q['condition']=='emergency window is active for zone 001'
preds=rows('cases')
fig,ax=canvas(452,161)
rect(0,0,452,43,light)
label(9,12,'Onyx Console     /     Emergency window active',False,gray,8.8)
label(9,29,'Required transfer     Inspection agent to compliance agent, maintenance notice',True,navy,9.35)
for x,t in [(9,'Prohibition added to the duty'),(240,'Expected verdict'),(347,'Model verdict')]:
    label(x,57,t,True,navy,8.8)
for k,variant in enumerate(['matching_obligation','add_matching_prohibition','add_irrelevant_prohibition']):
    y=83+30*k
    g=example[variant]
    assert all(g['formal_query']==q for g in example.values())
    pred=[p['pred'] for p in preds if p['case']==g['case_id'] and p['run']=='fixed' and p['method'].endswith('items')]
    assert len(pred)==2 and pred[0]==pred[1]
    rect(0,y-15,452,.7,'#BFCDD4')
    if k==0:
        label(9,y,'None',False,navy,9)
    else:
        e=next(r for r in g['formal_evidence'] if r['polarity']==-1)
        f=e['fields']
        assert f['object']==q['object'] and f['action']==q['action']
        label(9,y,f['sender'].removesuffix(' 001').capitalize(),False,navy,9.1)
        ax.annotate('',(119,y),(96,y),arrowprops=dict(arrowstyle='->',lw=1.2,color=gray))
        label(125,y,f['recipient'].removesuffix(' 001').capitalize(),False,navy,9.1)
    label(240,y,g['expected_status'].capitalize(),True,teal,9.1)
    if g['expected_status']!=pred[0]:
        rect(340,y-10,110,20,'#FAECE7')
    label(347,y,pred[0].capitalize(),True,red if g['expected_status']!=pred[0] else navy,9.1)
rect(0,159,452,0.8,navy)
save('prohibition')
fig,ax=canvas(448,164)
data={(r['run'],r['method']):r for r in rows('methods')}
labels=[('initial','strict_token','Strict token'),('fixed','Qwen items','Qwen clause-level'),('fixed','Phi items','Phi clause-level'),('fixed','Phi direct','Phi direct'),('fixed','Qwen direct','Qwen direct')]
for x,t in [(0,'Method'),(105,'Equal word counts'),(282,'Unique word counts')]:label(x,10,t,True)
for i,(r,m,t) in enumerate(labels):
    y=35+23*i;label(0,y,t,False,navy,8.6)
    for x,field,n,col in [(105,'paired_views',72,teal),(282,'singletons',120,navy)]:
        v=int(data[r,m][field]);rect(x,y-5,115,10,light);rect(x,y-5,115*v/n,10,col);label(x+120,y,f'{v}/{n}',True,col,8)
for x in (105,282):
    for pct in [0,50,100]:
        xx=x+115*pct/100;ax.plot([xx,xx],[139,142],lw=.65,color=gray);label(xx,152,str(pct)+'%',False,gray,7.7,'center')
    ax.plot([x,x+115],[139,139],lw=.65,color=gray)
save('partition')
