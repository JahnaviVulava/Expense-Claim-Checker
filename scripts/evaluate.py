"""Evaluate predictions only when explicit ground-truth labels are supplied."""
import csv, json, sys
from pathlib import Path

def main(path):
    file = Path(path)
    rows = list(csv.DictReader(file.open(encoding="utf-8", newline=""))) if file.suffix.lower()==".csv" else json.loads(file.read_text(encoding="utf-8"))
    if not rows or not {"ground_truth", "predicted"}.issubset(rows[0]):
        print("No ground-truth/predicted labels found. Metrics were not fabricated.")
        return
    truth=[r["ground_truth"] for r in rows]; pred=[r["predicted"] for r in rows]
    labels=sorted(set(truth)|set(pred))
    correct=sum(a==b for a,b in zip(truth,pred))
    print("accuracy",correct/len(rows)); print("class metrics")
    for label in labels:
        tp=sum(a==label and b==label for a,b in zip(truth,pred)); fp=sum(a!=label and b==label for a,b in zip(truth,pred)); fn=sum(a==label and b!=label for a,b in zip(truth,pred))
        precision=tp/(tp+fp) if tp+fp else 0; recall=tp/(tp+fn) if tp+fn else 0
        f1=2*precision*recall/(precision+recall) if precision+recall else 0
        print(label, {"precision":precision,"recall":recall,"f1":f1,"support":sum(x==label for x in truth)})
    matrix=[[sum(a==actual and b==predicted for a,b in zip(truth,pred)) for predicted in labels] for actual in labels]
    print("confusion matrix labels",labels); print(matrix)
    print("errors",json.dumps([r for r in rows if r["ground_truth"]!=r["predicted"]],indent=2))

if __name__ == "__main__":
    if len(sys.argv)!=2: raise SystemExit("Usage: python scripts/evaluate.py <labeled-evaluation.csv-or-json>")
    main(sys.argv[1])
