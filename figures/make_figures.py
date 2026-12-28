"""Recreate all three manuscript figures from the frozen observations and the saved matcher."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from matcher import predict

INK, MUTED = "#172f40", "#415969"
BLUE, TEAL, PALE, LINE = "#275b84", "#066961", "#edf4f5", "#c5d4d9"
METHODS = {
    "Always supported": "baseline/always_supported",
    "Strict token": "baseline/strict_token",
    "Qwen direct": "Qwen/Qwen2.5-7B-Instruct/direct_status",
    "Qwen item-wise": "Qwen/Qwen2.5-7B-Instruct/itemwise",
    "Phi direct": "microsoft/Phi-3.5-mini-instruct/direct_status",
    "Phi item-wise": "microsoft/Phi-3.5-mini-instruct/itemwise",
    "Recipient check*": "recipient",
}
VARIANTS = {
    "Passive paraphrase": ("role_binding", "passive_equivalent"),
    "Sender–recipient swap": ("role_binding", "sender_recipient_swap"),
    "Swapped-role prohibition": ("scope_binding", "swapped_roles_prohibition"),
    "Different operating condition": ("scope_binding", "wrong_condition"),
    "Irrelevant prohibition added": ("evidence_change", "add_irrelevant_prohibition"),
    "Applicable prohibition added": ("evidence_change", "add_matching_prohibition"),
}
plt.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42, "text.color": INK})

def read_results():
    from frozen import study, read_rows
    public, labels = study()
    scores = defaultdict(dict)
    for row in read_rows('predictions'):
        cid = row["case_id"]
        key = scores[row["method_id"]]
        assert cid not in key
        key[cid] = row["predicted_status"] == labels[cid]["expected_status"]
    for cid, ref in labels.items():
        case = public[cid]
        scores["recipient"][cid] = predict(case["query"], case["evidence"], True) == ref["expected_status"]
    assert len(labels) == 192 and all(set(scores[k]) == set(labels) for k in METHODS.values())
    return labels, scores

def canvas(w, h):
    fig = plt.figure(figsize=(w/72, h/72))
    ax = fig.add_axes([0,0,1,1], xlim=(0,w), ylim=(h,0))
    ax.set_axis_off()
    return fig, ax

def label(ax, x, y, text, size=10, color=INK, bold=False, align="left"):
    ax.text(x, y, text, ha=align, va="center", fontsize=size, color=color,
            fontweight="bold" if bold else "normal", linespacing=1.12)

def box(ax, x, y, w, h, color):
    ax.add_patch(Rectangle((x,y), w,h,facecolor=color, edgecolor="none"))

def save(fig, name):
    fig.savefig(HERE / (name + ".pdf"), metadata={"CreationDate":None,"ModDate":None})
    plt.close(fig)

def scope(labels):
    rows = {r["variant"]: r for r in labels.values()
            if r["family"] == "role_binding" and r["world_id"] == "test-world-010"}
    q = rows["matching_obligation"]["formal_query"]
    def short(s):
        return s.removesuffix(" 010").capitalize()
    fig, ax = canvas(408.19,148)
    box(ax,0,0,408.19,52,PALE)
    label(ax,8,11,q["system"]+"   /   "+q["condition"].capitalize(),8.4,MUTED)
    label(ax,8,31,"Must the compliance agent transmit the inspection ledger",10.1,bold=True)
    label(ax,8,43,"to the records agent?",10.1,bold=True)
    for x,title in [(8,"Evidence"),(89,"Sender"),(217,"Recipient"),(324,"Verdict")]:
        label(ax,x,63,title,8.8,MUTED,bold=True)
    for y,kind,title in [(91,"matching_obligation","Matching"),(127,"sender_recipient_swap","Reversed")]:
        row = rows[kind]
        atom, = row["formal_evidence"]
        fields = atom["fields"]
        assert atom["polarity"] == 1 and all(fields[k]==q[k] for k in ("action","object","condition","system"))
        ax.plot([0,408],[y-18]*2,color=LINE,lw=.8)
        label(ax,8,y,title,9.1)
        label(ax,89,y,short(fields["sender"]),9.0,bold=True)
        ax.annotate("",(207,y),(186,y),arrowprops={"arrowstyle":"->","color":MUTED,"lw":1.2})
        label(ax,217,y,short(fields["recipient"]),9.0,bold=True)
        label(ax,324,y,row["expected_status"].capitalize(),9.1,TEAL if kind=="matching_obligation" else INK,bold=True)
    save(fig,"scope_example")

def performance(labels,scores):
    fig, ax = canvas(508.33804,223.85525)
    for x,heading,total in [(137,"(a)  Individual views",192),(339,"(b)  Complete scenarios",48)]:
        label(ax,x,12,heading,11,bold=True)
        label(ax,x,29,f"Correct out of {total}",9,MUTED)
        for tick in (0,50,100):
            xx = x + tick*1.14
            ax.plot([xx,xx],[41,191],color=LINE,lw=.6,zorder=0)
            label(ax,xx,209,f"{tick}%",8.7,MUTED,align="center")
    for idx,(name,method) in enumerate(METHODS.items()):
        y = 51+idx*22+(6 if idx==6 else 0)
        label(ax,3,y,name,10,bold=name=="Strict token")
        results=scores[method]
        groups=defaultdict(list)
        for cid,r in labels.items():
            groups[r["base_id"]].append(results[cid])
        assert len(groups)==48 and all(len(rows)==4 for rows in groups.values())
        for x,n,total,col in [(137,sum(results.values()),192,BLUE),(339,sum(all(rows) for rows in groups.values()),48,TEAL)]:
            ax.plot([x,x+114],[y,y],color="#e6ecee",lw=3.5,solid_capstyle="butt")
            end=x+114*n/total
            ax.plot([x,end],[y,y],color=col,lw=3.5,solid_capstyle="butt")
            ax.scatter([end],[y],s=22,facecolor=col if n else "white",edgecolor=col,lw=1,zorder=3)
            label(ax,x+157,y,f"{n}",10.7,bold=True,align="right")
    ax.plot([2,504],[173,173],ls=(0,(3,3)),color=MUTED,lw=.8)
    save(fig,"view_and_scenario")

def transformations(labels,scores):
    fig,ax=canvas(557.03064,249.753)
    xs=[174,236,298,360,422,484]
    methods=list(METHODS)[1:]
    headers=["Strict\ntoken","Qwen\ndirect","Qwen\nitem-wise","Phi\ndirect","Phi\nitem-wise","Recipient\ncheck*"]
    for x,name in zip(xs,headers):
        label(ax,x+30.5,26,name,11,bold=True,align="center")
    cmap=LinearSegmentedColormap.from_list("counts",["#f1f4f5","#adcfcd","#59968e","#105853"])
    for i,(title,key) in enumerate(VARIANTS.items()):
        ids=[cid for cid,r in labels.items() if (r["family"],r["variant"])==key]
        assert len(ids)==12
        y=48+30*i
        label(ax,2,y+14.4,title,10.8,bold=i==1)
        for x,name in zip(xs,methods):
            n=sum(scores[METHODS[name]][cid] for cid in ids)
            box(ax,x,y,61,28.6,cmap(n/12))
            label(ax,x+30.5,y+14.4,str(n),12,bold=True,color="white" if n>=9 else INK,align="center")
        if i==1:
            ax.add_patch(Rectangle((173.3,y-.65),372.5,29.9,fill=False,edgecolor=INK,lw=1.6))
    label(ax,174,240,"Correct verdicts per transformation (12 worlds)",10,MUTED)
    save(fig,"variants")

if __name__=="__main__":
    labels,scores=read_results()
    scope(labels)
    performance(labels,scores)
    transformations(labels,scores)
    # Include all 16 transformations so readers can inspect the selection in Figure 3.
    with (HERE/"all_transformations.csv").open("w",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow(["family","variant","views",*METHODS])
        for key in sorted({(r["family"],r["variant"]) for r in labels.values()}):
            ids=[cid for cid,r in labels.items() if (r["family"],r["variant"])==key]
            writer.writerow([*key,len(ids),*(sum(scores[m][cid] for cid in ids) for m in METHODS.values())])
