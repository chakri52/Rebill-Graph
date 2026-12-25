"""Labelled synthetic proof corpus for near duplicate grouping.

Generates known near duplicate pairs and distinct controls, profiles them, and
prints precision and recall for grouping at the default threshold. Synthetic
only. No real transcript data.
"""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from rebillgraph.core import profile_transcript

def main():
    rows=[]; positives=0
    for i in range(20):
        base=" ".join("pair%dword%d"%(i,j) for j in range(10))
        rows.append({"role":"tool","content":base})
        rows.append({"role":"tool","content":base+" lambda"})
        positives+=1
    for i in range(20):
        rows.append({"role":"tool","content":" ".join("control%dword%d"%(i,j) for j in range(10))})
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"proof.jsonl"
        path.write_text("\n".join(json.dumps(r) for r in rows)+"\n",encoding="utf-8")
        report=profile_transcript(path,{"near_limit":1000})
    groups=report["near_duplicates"]["groups"]
    grouped_members=sum(g["member_count"] for g in groups)
    # Each positive pair should form one group of two members. Extra grouped
    # members beyond two per expected pair count against precision in this
    # simple synthetic proof.
    true_positive_members=min(grouped_members,positives*2)
    precision=true_positive_members/grouped_members if grouped_members else 0
    recall=min(len(groups),positives)/positives if positives else 0
    print(json.dumps({"positive_pairs":positives,"control_segments":20,
      "groups_found":len(groups),"grouped_members":grouped_members,
      "precision_estimate":round(precision,4),"recall_estimate":round(recall,4),
      "threshold":report["near_duplicates"]["threshold"]},indent=2))
if __name__=="__main__": main()
