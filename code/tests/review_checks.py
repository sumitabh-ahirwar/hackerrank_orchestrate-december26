"""Challenge-specific fault injection. Use a preserved solution directory to compare releases."""
import copy
import json
import sys
from pathlib import Path

def probe(cases, audit):
    results={}
    def run(name, select, mutate):
        req,plan,trace,_,_=next(z for z in cases if select(*z[:3]))
        clean,_=audit.inspect(req,plan,trace)
        if clean:raise ValueError("Invalid control for "+name,clean)
        p,t=copy.deepcopy((plan,trace))
        mutate(p,t)
        failures,_=audit.inspect(req,p,t)
        results[name]={"case":req["case_id"],"caught":bool(failures),"errors":failures}
    def portfolio(r,p,t):return "combined projected" in r["question"]
    def trial(r,p,t):return any(x["status"]=="analyzed" for x in p["comparisons_json"])
    def priced(r,p,t):return any("estimated_cost_usd" in x for x in p["comparisons_json"])
    def art(r,p,t):return bool(t["approval"] and p["creative_recommendations_json"] and any(
        c[0]=="inspect" and c[2].get("time_ms") is not None for c in t["tools"]))
    def projected(p):
        a=p["allocations_json"][0]
        return next(m for m in p["decision_metrics_json"] if m["ad_variant_id"]==a["ad_variant_id"] and m["scope"]==a["scope"])
    run("projected primary",portfolio,lambda p,t:projected(p)["primary"].update(value=999))
    run("projected denominator",portfolio,lambda p,t:projected(p)["secondary"].update(denominator=99999))
    run("projected limit",portfolio,lambda p,t:projected(p)["secondary"].update(limit=99))
    run("projected spend",portfolio,lambda p,t:projected(p).update(spend_usd=12345))
    run("duplicated completed trial",trial,lambda p,t:p["comparisons_json"].append(copy.deepcopy(p["comparisons_json"][0])))
    run("invented fixed factor",trial,lambda p,t:p["comparisons_json"][0].update(held_fixed=["all outcomes"]))
    run("missing rule",priced,lambda p,t:p["comparisons_json"][-1].update(decision_rule="Always promote B."))
    run("bogus proposal identity",priced,lambda p,t:p["comparisons_json"][-1].update(comparison_id="imaginary"))
    run("fabricated timestamp",art,lambda p,t:p["creative_recommendations_json"][0].update(reference="Video frame at 99999.000s"))
    def shift_time(p,t):
        v=next(c[2] for c in t["tools"] if c[0]=="inspect" and c[2].get("time_ms") is not None)
        v["time_ms"]=99999000
    run("trace timestamp outside sample",art,shift_time)
    run("fabricated visible claim",lambda *a:True,lambda p,t:next(x for x in p["evidence_refs_json"] if x["source_id"].startswith("delivery_")).update(detail="Billed $99999999.99 for fictional delivery."))
    run("forged candidate arithmetic",lambda *a:True,lambda p,t:t["candidates"][0].update(inputs=[0,999,0,1]))
    run("missing trace approval",art,lambda p,t:t.update(approval=""))
    run("unlinked rationale",lambda *a:True,lambda p,t:p.update(rationale="Spend everything without evidence."))
    return results

if __name__=="__main__":
    target=Path(sys.argv[1] if len(sys.argv)>1 else ".").resolve()
    sys.path.insert(0,str(target/"code"/"evaluation"))
    sys.path.insert(1,str(target/"code"))
    import audit, evidence
    # The same immutable release inputs are used for both saved and current bundles.
    audit.DATA=Path(__file__).resolve().parents[2]/"dataset"
    rows=audit.read(target/"output.csv")
    requests=audit.read(audit.DATA/"marketing_requests.csv")
    ts=[json.loads(line) for line in (target/"code/traces/cases.jsonl").read_text(encoding="utf8").splitlines()]
    data=[(r,audit.parse(o),t,[],[]) for r,o,t in zip(requests,rows,ts,strict=True)]
    result=probe(data,audit.Audit())
    print(json.dumps(result,indent=1))
    print(sum(r["caught"] for r in result.values()),"of",len(result))
