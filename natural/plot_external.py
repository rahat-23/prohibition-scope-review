"""Draw the document-level comparison for the 36 paraphrased duties."""
from pathlib import Path
import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
root=Path(__file__).resolve().parent
out=root.parent/'journal_figures'
out.mkdir(exist_ok=True)
def read(n):
    with (root/n).open(encoding='utf-8') as f:
        return list(csv.DictReader(f))
anchors=read('anchors.csv')
order=[a['key'] for a in anchors]
assert len(order)==len(set(order))==36
docs=list(dict.fromkeys(a['rfc'] for a in anchors))
assert len(docs)==8
ranks=read('results/ranking_check.csv')
decs=read('results/decisions.csv')
def rank(key,field):
    lookup={r['anchor']:int(r[field]) for r in ranks if r['metric'].startswith(key)}
    return [lookup[i] for i in order]
def both(name):
    lookup={r['anchor']:int(r['both']) for r in decs if r['wording']=='paraphrase' and r['method']==name}
    return [lookup[i] for i in order]
data=[rank(k,t) for t in ['rank','both'] for k in ['Jaccard','NLI']]+[both('nli'),both('qwen')]
assert [sum(z) for z in data[:5]]==[36,35,23,20,16]
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8.3,'pdf.fonttype':42})
navy='#1D415B';teal='#01665D';gray='#4B6174';light='#E4EBEF'
w,h=474,135
fig=plt.figure(figsize=(w/72,h/72))
ax=fig.add_axes((0,0,1,1),xlim=(0,w),ylim=(h,0))
ax.axis('off')
def text(x,y,txt,b=False,c=navy,z=8.4,a='left'):
    ax.text(x,y,txt,ha=a,va='center',fontsize=z,fontweight='bold' if b else 'normal',color=c)
def rect(x,y,w,h,c):ax.add_patch(Rectangle((x,y),w,h,fc=c,ec='none'))
centers=[]
x=134
text(1,6,'Task',True);text(75,6,'Method',True,z=7.7)
text(473,6,'Pass',True,a='right')
for doc in docs:
    n=sum(a['rfc']==doc for a in anchors)
    text(x+3.9*n,6,doc,True,z=7.3,a='center')
    for _ in range(n):
        centers.append(x+3.9)
        x+=7.8
    x+=4
yrows=[24,37,58,71,92,105]
for j,name in enumerate(['Rank one','Apply cutoff','Classify each']):
    rect(0,13+j*34,w,.65,'#BDCDD5')
    text(1,yrows[2*j]+6.5,name,True,z=8.2)
for i,(name,y,vals) in enumerate(zip(['Jaccard','DeBERTa','Jaccard','DeBERTa','DeBERTa','Qwen'],yrows,data)):
    text(75,y,name,False,gray)
    for x,v in zip(centers,vals):
        rect(x-3.35,y-4.4,6.7,8.8,teal if v else light)
    text(473,y,str(sum(vals))+'/36',True,z=8.35,a='right')
rect(0,115,w,.65,'#BDCDD5')
rect(1,122,7,8,teal);text(12,126,'Pass',z=8)
rect(49,122,7,8,light);text(60,126,'Fail',z=8)
text(134,126,'One column per proposed duty, grouped by RFC number',False,gray,z=8.15)
fig.savefig(out/'external.pdf',metadata={'CreationDate':None,'ModDate':None})
plt.close(fig)
