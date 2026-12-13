"""Mutate clean plans after parsing. Do not let file hashes mask semantic gaps."""
from pathlib import Path
import copy,json,sys

def probes(audit,cases):
    result={}
    def run(name,select,mutation):
        r,p,t,*_=next(z for z in cases if select(*z[:3]))
        failures,_=audit.inspect(r,p,t)
        if failures:raise ValueError("dirty control",r["case_id"],failures)
        changed,trace=copy.deepcopy((p,t))
        mutation(changed,trace)
        if changed==p and trace==t:raise ValueError("No-op mutation",name)
        failures,_=audit.inspect(r,changed,trace)
        result[name]=(bool(failures),r["case_id"],failures)
    def funded(r,p,t):return bool(p["allocations_json"])
    def price(r,p,t):return any("estimated_cost_usd" in c for c in p["comparisons_json"])
    def timing(r,p,t):return any("fits_deadline" in c for c in p["comparisons_json"])
    def art(r,p,t):return bool(t["approval"] and any(c[0]=="inspect" and c[2].get("labels") for c in t["tools"]))
    def done(r,p,t):return any(c["status"]=="analyzed" for c in p["comparisons_json"])
    def proposal(p):return p["comparisons_json"][-1]
    def view(t):return next(c[2] for c in t["tools"] if c[0]=="inspect" and c[2].get("labels"))
    def edit_ref(prefix):
        return lambda p,t:next(x for x in p["evidence_refs_json"] if x["source_id"].startswith(prefix)).update(detail="Fictional result. 87654 verified at $0.")
    for prefix in ("outcome-report_","secondary-report_","scope_","ad-limit_","ad_","video-segment_","delivery_"):
        run("Forged "+prefix,lambda r,p,t:any(z["source_id"].startswith(prefix) for z in p["evidence_refs_json"]),edit_ref(prefix))
    run("Fake source ID",funded,lambda p,t:p["evidence_refs_json"].append(dict(source_id="invented",detail="Invented")))
    run("Forged primary name",funded,lambda p,t:p["decision_metrics_json"][0]["primary"].update(name="clicks"))
    run("Forged guard unit",funded,lambda p,t:p["decision_metrics_json"][0]["secondary"].update(unit="USD"))
    run("Removed settlement",lambda r,p,t:any(m["secondary"]["status"]=="pending" for m in p["decision_metrics_json"]),
        lambda p,t:next(m for m in p["decision_metrics_json"] if m["secondary"]["status"]=="pending")["secondary"].update(status="confirmed"))
    run("Missing retrieval",funded,lambda p,t:next(c for c in t["tools"] if c[0]=="as_of_reports")[2].clear())
    run("Phantom retrieved report",funded,lambda p,t:next(c for c in t["tools"] if c[0]=="as_of_reports")[2].append("fabricated-report"))
    run("Forged candidate cap",funded,lambda p,t:t["candidates"][0].update(cap=999999999))
    run("Trace budget mismatch",funded,lambda p,t:t["obligations"].update(budget=1))
    run("Trace objective mismatch",funded,lambda p,t:t["obligations"].update(objective="clicks"))
    run("Forged model label",art,lambda p,t:view(t).update(observed="absent object"))
    run("NaN vision score",art,lambda p,t:view(t).update(score=float("nan")))
    run("Forged model route",funded,lambda p,t:t.update(route={"skip_limits":1.0}))
    run("Invented played interval",art,lambda p,t:view(t).update(window=[-70,9999999]))
    run("Reversed test objective",price,lambda p,t:proposal(p).update(decision_rule=proposal(p)["decision_rule"].replace("lower cost","higher cost")))
    run("Missing price",price,lambda p,t:proposal(p).pop("estimated_cost_usd"))
    run("Wrong total cost",price,lambda p,t:proposal(p).update(estimated_cost_usd=proposal(p)["estimated_cost_usd"]+1))
    run("Wrong cash balance",price,lambda p,t:proposal(p).update(available_for_test_usd=0))
    run("Wrong deadline verdict",timing,lambda p,t:proposal(p).update(fits_deadline=not proposal(p)["fits_deadline"]))
    def bad_date(p,t):
        import re
        c=proposal(p)
        c["decision_rule"]=re.sub(r"from \d{4}-\d\d-\d\d","from 2099-01-01",c["decision_rule"])
    run("Wrong test start date",timing,bad_date)
    run("Invented deadline",lambda r,p,t:price(r,p,t) and not timing(r,p,t),lambda p,t:proposal(p).update(fits_deadline=True))
    run("Omitted assignment",done,lambda p,t:p["comparisons_json"].pop(0))
    run("Confounded trial called isolated",lambda r,p,t:done(r,p,t) and len(p["comparisons_json"][0]["varied"])>1,
        lambda p,t:p["comparisons_json"][0].update(finding=p["comparisons_json"][0]["finding"]+" Isolated contrast."))
    run("Unassigned arm",done,lambda p,t:p["comparisons_json"][0]["arms"].append("other"))
    run("Unsupported fixed variable",done,lambda p,t:p["comparisons_json"][0]["held_fixed"].append("all outcomes"))
    run("Unlinked creative assertion",art,lambda p,t:p["creative_recommendations_json"][0].update(reference="Invented scene"))
    run("Duplicate booking",funded,lambda p,t:p["allocations_json"].append(p["allocations_json"][0]))
    def coordinated_budget(p,t):
        import re
        t["summary"]=p["rationale"]=re.sub(r"Book \$[\d.]+ on","Book $99127 on",p["rationale"],count=1)
    run("Coordinated false booking prose",funded,coordinated_budget)
    def coordinated_objective(p,t):
        t["summary"]=p["rationale"]=p["rationale"].replace("<=","<op>").replace(">=","<=").replace("<op>",">=")
    run("Coordinated reversed guard",funded,coordinated_objective)
    def coordinated_price(p,t):
        proposal(p)["estimated_cost_usd"]+=3
        t["comparison"]=copy.deepcopy(p["comparisons_json"])
    run("Coordinated test cost",price,coordinated_price)
    def coordinated_forecast(p,t):
        m=p["decision_metrics_json"][0]
        m["qualifying_outcomes"]=9001
        t["candidates"][0]["inputs"][1]=9001
    run("Coordinated fake outcomes",funded,coordinated_forecast)
    def coordinated_visual(p,t):
        creative=p["creative_recommendations_json"][0]
        evidence=next(x for x in p["evidence_refs_json"] if x["source_id"]==creative["source_id"])
        original=evidence["detail"]
        evidence["detail"]="Unobserved frame at 88441.000s. "+original
        creative["reference"]=creative["reference"].replace(original,evidence["detail"])
    run("Coordinated invented frame in reference and ledger",art,coordinated_visual)
    def change_pricing_text(p,t):
        import re
        z=proposal(p)
        z["decision_rule"]=re.sub(r"Two arms at \$[\d.]+","Two arms at $555",z["decision_rule"])
        t["comparison"]=copy.deepcopy(p["comparisons_json"])
    run("Coordinated per-arm text",lambda r,p,t:price(r,p,t) and "Two arms at" in proposal(p)["decision_rule"],change_pricing_text)
    def false_edition(p,t):
        selected=p["allocations_json"][0]["ad_variant_id"]
        delivery=next(c["delivery"][0] for c in t["candidates"] if c["pair"][0]==selected and c["used"])
        reading=next(c[2] for c in t["tools"] if c[0]=="inspect" and c[1]==delivery)
        reading["ocr"]="Financial Services edition. Tips for a growing API footprint."
    run("OCR contradicts approved general edition",lambda r,p,t:"general engineering pdf" in t["approval"].lower() and funded(r,p,t),false_edition)
    return result

if __name__=="__main__":
    root=Path(sys.argv[1] if len(sys.argv)>1 else ".").resolve()
    sys.path[:0]=[str(root/"code/evaluation"),str(root/"code")]
    from audit import Audit,parse,read
    items=[(r,parse(p),json.loads(t)) for r,p,t in zip(read(root/"dataset/marketing_requests.csv"),read(root/"output.csv"),
        (root/"code/traces/cases.jsonl").read_text(encoding="utf8").splitlines(),strict=True)]
    hits=probes(Audit(),items)
    print("EVALUATOR",sum(ok for ok,_,_ in hits.values()),"/",len(hits))
    for key,(ok,cid,errors) in hits.items():print("HIT" if ok else "MISS",key,cid,errors)
    if not all(ok for ok,_,_ in hits.values()):raise SystemExit(1)
