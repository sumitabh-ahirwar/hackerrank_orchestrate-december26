"""Run from the checkout. Only a complete scored run publishes output.csv."""
import argparse,csv,io,json,os,sys,time,uuid,platform
from collections import Counter
from pathlib import Path
from datetime import datetime,timezone
from evidence import DATA,ROOT,WORK,Tools,FIELDS,dump,load_requests,digest,atomic
from fetch_models import BASE,MODELS,WEIGHTS
from agent import solve
from models import Models

CODE=Path(__file__).resolve().parent
def fingerprint(sample):
    from importlib.metadata import version
    files=sorted(CODE.glob("*.py"))+sorted(DATA.glob("*.sqlite"))+sorted((DATA/"campaign_briefs").glob("*"))+sorted((DATA/"media").rglob("*"))
    files.extend([DATA/"output.csv",DATA/("sample_marketing_requests.csv" if sample else "marketing_requests.csv")])
    manifest={str(f.relative_to(ROOT).as_posix()):digest(f.read_bytes()) for f in files if f.is_file()}
    for name,(_,rev,names) in MODELS.items():
        for file in names.split():
            path=BASE/name/file
            if not path.exists():raise RuntimeError("Run python code/fetch_models.py before inference.")
            manifest[name+"/"+file]=digest(path.read_bytes())
            if name+"/"+file in WEIGHTS and manifest[name+"/"+file]!=WEIGHTS[name+"/"+file]:
                raise ValueError("Model weights differ from the pinned revision")
    runtime={k:version(k) for k in ("torch","transformers","onnxruntime","av","Pillow","numpy","rapidocr_onnxruntime","pydantic")}
    runtime.update(python=platform.python_version(),cpu=os.getenv("CAMPAIGN_CPU","auto"))
    manifest["runtime"]=runtime
    return digest(dump(manifest).encode()),manifest

def as_csv(plan):
    return {k:dump(v) if k.endswith("_json") else str(v) for k,v in plan.items()}

def run(sample=False,case=None,resume=False):
    began=time.monotonic()
    requests=load_requests(sample)
    if case:requests=[r for r in requests if r["case_id"]==case]
    if len(requests)!=(1 if case else (37 if sample else 500)) or len({r["case_id"] for r in requests})!=len(requests):
        raise ValueError("request coverage")
    kind=case or ("sample" if sample else "scored")
    fp,manifest=fingerprint(sample)
    checkpoint=WORK/kind/fp
    state=checkpoint/"progress.json"
    if resume and state.exists():
        run=json.loads(state.read_text(encoding="utf8"))
    else:
        run=dict(run_id=uuid.uuid4().hex,start=datetime.now(timezone.utc).isoformat(),elapsed=0,completed=0,
                 fingerprint=fp,inputs=manifest,models={k:list(v[:2]) for k,v in MODELS.items()},python=platform.python_version(),retries=0)
    tools=Tools()
    model=None
    output=io.StringIO(newline="")
    writer=csv.DictWriter(output,fieldnames=FIELDS,lineterminator="\n")
    writer.writeheader()
    usage=Counter()
    history=[]
    last=began
    for i,r in enumerate(requests):
        cid=r["case_id"]
        cache=checkpoint/(run["run_id"]+"-"+cid+".json")
        if resume and cache.exists():
            saved=json.loads(cache.read_text(encoding="utf8"))
            plan,trace=saved["plan"],saved["trace"]
        else:
            if model is None:
                model=Models()
                run["device"]=model.device
            before=model.usage.copy()
            if r["question"] not in getattr(model,"prepared",{}):
                model.prepare([v["question"] for v in requests[i:i+16]])
            errors=[]
            for attempt in range(2):
                try:
                    plan,trace=solve(r,tools,model,attempt)
                    break
                except (ValueError,OSError,RuntimeError) as e:
                    errors.append(type(e).__name__+" "+str(e)[:180])
                    print("recheck",cid,errors[-1],flush=True)
                    if attempt:raise
                    run["retries"]+=1
                    time.sleep(.5)
            trace.update(run_id=run["run_id"],usage=dict(model.usage-before),repairs=errors,
                         row_sha256=digest(dump(as_csv(plan)).encode()))
            atomic(cache,dump(dict(plan=plan,trace=trace)))
        if trace["run_id"]!=run["run_id"] or trace["case_id"]!=cid or trace["row_sha256"]!=digest(dump(as_csv(plan)).encode()):raise ValueError("checkpoint modified")
        usage.update(trace["usage"])
        history.append(trace)
        writer.writerow(as_csv(plan))
        now=time.monotonic()
        run.update(elapsed=run["elapsed"]+now-last,completed=i+1)
        last=now
        if i%25==0 or i==len(requests)-1:
            atomic(state,dump(run))
            print(kind,i+1,"of",len(requests),round(run["elapsed"],1),"s",dict(usage),flush=True)
    content=output.getvalue()
    parsed=list(csv.DictReader(io.StringIO(content)))
    if [r["case_id"] for r in parsed]!=[r["case_id"] for r in requests]:raise ValueError("case order")
    if not all(t["row_sha256"]==digest(dump(r).encode()) for r,t in zip(parsed,history)):raise ValueError("row digest")
    run.update(usage=dict(usage),output_sha256=digest(content.encode()),ended=datetime.now(timezone.utc).isoformat())
    out=ROOT/"output.csv" if kind=="scored" else WORK/(kind+".csv")
    folder=CODE/"traces" if kind=="scored" else WORK/kind
    atomic(folder/"cases.jsonl","".join(dump(t)+"\n" for t in history))
    atomic(out,content)
    atomic(folder/"run.json",dump(run)+"\n")
    print(out.name,run["output_sha256"],flush=True)
    return out

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--sample",action="store_true")
    ap.add_argument("--case")
    ap.add_argument("--resume",action="store_true")
    args=ap.parse_args()
    run(args.sample,args.case,args.resume)
