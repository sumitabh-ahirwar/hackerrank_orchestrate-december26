"""Offline semantic checks for worked plans. All model execution precedes this module."""
import json,re,sys
from pathlib import Path
from collections import Counter,defaultdict
from audit import Audit,DATA,WORK,parse,read,key,cash,digest,dump
from evidence import atomic

def unpack(row):
    return {k:json.loads(v) if k.endswith("_json") else v for k,v in row.items()}

def metric_close(a,b,guard=False):
    fields=["name","unit","status"]+ (["operator","limit","meets_limit"] if guard else [])
    if any(a.get(k)!=b.get(k) for k in fields):return False
    if None in (a["value"],b["value"]):return a["value"] is b["value"]
    return abs(cash(a["value"])-cash(b["value"]))<=cash(".005")

def normalized(text):
    return " ".join(re.findall(r"[^\W_]+",text.casefold()))

def compare(audit,r,p,t,w):
    issues=defaultdict(list)
    alternatives=[]
    def check(section,ok,message):
        if not ok:issues[section].append(message)
    def amounts(o):return {key(x):cash(x["allocation_usd"]) for x in o["allocations_json"]}
    booked,target=amounts(p),amounts(w)
    for index,name in enumerate(("Ad","Scope")):
        check(name,{k[index] for k in booked}=={k[index] for k in target},"selection")
    check("Spend",booked==target,"ad and scope amounts")
    check("Balance",cash(p["unallocated_budget_usd"])==cash(w["unallocated_budget_usd"]),"remaining budget")
    metrics={key(x):x for x in p["decision_metrics_json"]}
    for expected in w["decision_metrics_json"]:
        k=key(expected)
        actual=metrics.get(k,{})
        for kind in ("primary","secondary"):
            check(kind.title(),kind in actual and metric_close(actual[kind],expected[kind],kind=="secondary"),str(k))
        for field in ("qualifying_outcomes","spend_usd"):
            if field in expected:check("Primary",expected[field]==actual.get(field),field+" "+str(k))
    errors,_=audit.inspect(r,p,t)
    for e in errors:
        check("Sources",False,e)
    refs={z["source_id"]:z["detail"] for z in p["evidence_refs_json"]}
    cut=r["as_of"]
    for table,group in audit.by_delivery.items():
        for did in (z for z in refs if z in group):
            for rec in group[did]:
                ident=rec.get("report_id") or rec.get("segment_report_id") or rec.get("comparison_id")
                if ident in refs and rec["reported_on"]>cut:
                    check("Cutoff",False,ident)
                if ident not in refs:continue
                detail=refs[ident]
                if "report_id" in rec:
                    pending=(rec.get("settles_on") or "")>cut
                    field="count" if "event" in rec else "numerator"
                    val="pending" if pending or rec[field] is None else str(rec[field])
                    label=rec["event"] if "event" in rec else rec["metric"]
                    if "denominator" in rec:val+="/"+str(rec["denominator"])
                    check("Sources",did in detail and rec["reported_on"] in detail and (label+" "+val) in detail,ident)
                if "segment_report_id" in rec:
                    check("Sources",did in detail and f"{rec['cta_clicks']} CTA clicks per {rec['playbacks_at_start']}" in detail,ident)
    for sid in set(refs)&set(audit.scope):
        scope=audit.scope[sid]
        check("Sources",scope["region"] in refs[sid] and scope["channel"] in refs[sid] and
              ("Approved" if scope["eligible"] else "Outside buy") in refs[sid],sid)
    for k in booked:
        m=metrics.get(k,{})
        check("Cutoff",all(m.get(metric,{}).get("status")!="pending" for metric in ("primary","secondary")),"pending spend")
    q=r["question"].lower()
    reason=p["rationale"]
    lower=reason.lower()
    ads=audit.catalog
    raw=p["creative_recommendations_json"]
    expected_art=w["creative_recommendations_json"]
    if expected_art:check("Creative",bool(raw),"missing recommendation")
    for z in raw:
        source=z.get("source_id")
        check("Creative",bool(z["reference"]) and source in refs and z["reference"].startswith(refs[source]),"unlinked creative")
        if source in ads and ads[source]["ad_copy"]:
            copy=ads[source]["ad_copy"].splitlines()[0][:180]
            check("Creative",normalized(copy) in normalized(z["reference"]),"catalog copy "+source)
    if expected_art and raw and {x["ad_variant_id"] for x in raw}!={x["ad_variant_id"] for x in expected_art}:
        if all(any(k[0]==x["ad_variant_id"] for k in booked) for x in raw):
            alternatives.append("Different funded test base")
        else:check("Creative",False,"unsupported test base")
    def tests(o,status):return [z for z in o["comparisons_json"] if z["status"]==status]
    completed=tests(p,"analyzed")
    check("Trial",{x["comparison_id"]:set(x["arms"]) for x in completed}=={x["comparison_id"]:set(x["arms"]) for x in tests(w,"analyzed")},"arm identities")
    for rec in completed:
        observed=" ".join(rec["varied"]+[rec["finding"]]).lower()
        design=[x for x in audit.db["ab_tests"] if x["comparison_id"]==rec["comparison_id"] and x["reported_on"]<=cut]
        if any("cup composition" in x["changed_element"] for x in design):
            check("Trial","flavor" in observed and "cup" in observed and "isolated contrast" not in observed,"confounded product and composition")
        if "video" in q and "text" in q:
            check("Trial",bool(re.search("video|media attached",observed)) and bool(re.search("text|copy only",observed)),"modality change")
    proposed=tests(p,"proposed")
    check("Experiment",len(proposed)==len(tests(w,"proposed")),"proposal count")
    for z,other in zip(proposed,tests(w,"proposed")):
        for field in ("estimated_cost_usd","available_for_test_usd","fits_budget","fits_deadline"):
            check("Experiment",z.get(field)==other.get(field),field)
        rule=z["decision_rule"]
        check("Experiment","random" in rule.lower() and "settle" in rule and r["secondary_metric"] in rule and
              r["success_event"].replace("_"," ") in rule and len(z["varied"])==1,"switch rule")
        if r["objective"]=="cost_per_outcome":check("Experiment","lower cost" in rule.lower(),"objective direction")
        fixed=" ".join(z["held_fixed"]).lower()
        change=" ".join(z["varied"]+z["arms"]).lower()
        if "cup" in q and "framing" in q:
            check("Experiment","cup" in change and "flavor" in fixed and re.search(r"two cups|one cup|cup count",change),"isolate cup count")
        if "starter tests" in q:check("Experiment","starter tests" in change and "before" in change,"instruction order")
        if "verification" in q and "sentence" in change:
            check("Creative",any("verification" in x["element"] or "sentence" in x["element"] for x in raw),"edit field disagrees with instruction")
        if "bundled" in q:
            check("Experiment","price" in fixed and "delivery" in change,"hold price")
        if ("opening" in q and "shot" in change) or "selector" in q:
            calls=[c for c in t["tools"] if c[0]=="segment OCR"]
            ok=False
            for _,did,ident,ms,words in calls:
                segments=audit.by_delivery["video_segment_metrics"][did]
                for seg in segments:
                    if ident!=seg["segment_report_id"] or ident not in refs:continue
                    if "selector" in q and not re.search("pick.?up time|pick the time|select.*time",words,re.I):continue
                    if seg["playbacks_at_start"]<=0:continue
                    per100=100*seg["cta_clicks"]/seg["playbacks_at_start"]
                    ok|=seg["segment_start_ms"]<=ms<seg["segment_end_ms"] and bool(words) and any(
                        ident in x["reference"] and f"{per100:.2f}" in x["reference"] and
                        f"{ms/1000:.3f}s" in x["reference"] and words[:160] in x["reference"] for x in raw)
            check("Creative",ok,"specific shot tied to frame and engagement")
    if "bundled" in q:
        check("Creative",re.search("discount|% off",lower) and re.search("separate|different|confound",lower),"why peer cannot benchmark")
    if "actual copy" in q or "wording on" in q:
        for ad,sid in booked:
            check("Creative",normalized(ads[ad]["ad_copy"]) in normalized(reason+" "+" ".join(z["reference"] for z in raw)),"missing local copy "+ad)
            if "hard stop" in q:
                for k,limits in audit.limits.items():
                    if k[0]==ad and audit.scope[k[1]]["case_id"]==r["case_id"] and any(z["max_spend_usd"]==0 and max(z["effective_on"],z["reported_on"])<=cut for z in limits):
                        check("Scope",ad in reason and ("no transfer" in lower or "zero cap" in lower),"local approval exclusion")
    if re.search("city name|historic .*audience|overseas",q):
        excluded=[(k,v) for k,v in metrics.items() if not audit.scope[k[1]]["eligible"] and v["qualifying_outcomes"] is not None]
        selected=[(k,v) for k,v in excluded if audit.scope[k[1]]["region"].lower() in q and any(s[1] in audit.scope and audit.scope[s[1]]["region"]==audit.scope[k[1]]["region"] for s in booked)]
        if selected or excluded:
            k,v=max(selected or excluded,key=lambda a:a[1]["qualifying_outcomes"])
            check("Scope",k[1] in reason and str(v["qualifying_outcomes"]) in reason and "ineligible" in lower,"identify rejected audience")
            for _,sid in booked:
                a,b=audit.scope[k[1]],audit.scope[sid]
                if a["region"]==b["region"] and a["audience"]==b["audience"]:
                    for field in ("age_band","language","os","channel"):
                        if a[field] and b[field] and a[field]!=b[field]:
                            check("Scope",a[field] in reason and b[field] in reason,"disambiguate "+field)
    if re.search("pending|unfinished",q) and re.search("would|revisit|beat",q):
        for k,m in metrics.items():
            if m["secondary"]["status"]=="pending" and any(s[1]==k[1] for s in booked) and m["primary"]["value"] is not None:
                winner=next(other for other in booked if other[1]==k[1])
                cheaper=m["primary"]["value"]<metrics[winner]["primary"]["value"]
                direction=bool(re.search("no cheaper|higher cost|more expensive",lower)) if not cheaper else bool(re.search("(?<!no )cheaper|lower cost",lower))
                check("Scenario",k[0] in reason and f"{m['primary']['value']:.2f}" in reason and direction,"compare conditional efficiency")
    if "pending" in q and "before the deadline" in q:
        check("Scenario","revisit" in lower and "too late" in lower,"deadline-specific reconsideration")
    if "blank" in q:check("Scenario","0/" in reason and re.search("unverified|no verified|unknown",lower),"measured zero versus missing")
    if "reversed" in q:
        unit=cash(r["outcome_value_usd"])-cash(r["incentive_cost_usd"] or 0)
        for k in booked:
            stressed=cash(metrics[k]["primary"]["value"])-unit
            check("Scenario",f"{stressed:.2f}" in reason,"reversal at fixed spend "+k[0])
    if "reopen" in q:check("Scenario","reopen" in lower and str(int(cash(p["unallocated_budget_usd"]))) in reason,"conditional route")
    if re.search("most confirmed|winner on fulfilled volume",q):
        for k in booked:
            relevant=[x for a,x in metrics.items() if a[1]==k[1] and x["qualifying_outcomes"] is not None]
            leader=max(relevant,key=lambda m:m["qualifying_outcomes"])
            if key(leader)==k:continue
            g=leader["secondary"]
            check("Primary",leader["ad_variant_id"] in reason and str(leader["qualifying_outcomes"]) in reason and f"{g['numerator']}/{g['denominator']}" in reason,"volume leader and guard")
    if "most installs" in q:check("Primary",not re.search(r"clearance (?:None|True|False)",reason) and "qualifying" in lower,"install leaders and outcome yield")
    for k in booked:
        m=metrics[k]
        g=m["secondary"]
        if not g["denominator"] or g["numerator"] is None:continue
        u,d=g["numerator"],g["denominator"]
        if re.search("additional return|failed review|second substitution",q):
            stress=100*(u+(1 if g["operator"]=="<=" else -1))/d
            passed=stress<=g["limit"] if g["operator"]=="<=" else stress>=g["limit"]
            check("Scenario",f"{stress:.2f}%" in reason and ("pass" if passed else "fail") in lower,"stressed guard "+k[0])
        if "cushion" in q:check("Scenario",f"{abs(g['limit']-u*100/d):.2f} pp" in lower,"headroom")
        if "attendance rates" in q:check("Secondary",f"{100*(d-u)/d:.2f}%" in reason,"attendance")
        if "per $100" in q:
            check("Primary",f"{m['qualifying_outcomes']*100/m['spend_usd']:.2f}" in reason,"yield per hundred")
        if "net contribution per dollar" in q:
            check("Primary",f"{m['primary']['value']/m['spend_usd']:.2f}" in reason,"contribution yield")
        if "another dollar" in q or "could still expand" in q:
            remaining=cash(audit.scope[k[1]]["max_spend_usd"])-sum(v for other,v in booked.items() if other[1]==k[1])
            check("Scenario",f"${remaining:g} room" in reason or f"${remaining.normalize():f} room" in reason,"market capacity")
    if "combined historical" in q or "one cost-per" in q:
        total=sum(metrics[k]["qualifying_outcomes"] for k in booked)
        spend=sum(metrics[k]["spend_usd"] for k in booked)
        den=sum(metrics[k]["secondary"]["denominator"] for k in booked)
        bad=sum(metrics[k]["secondary"]["numerator"] for k in booked)
        check("Primary",str(total) in reason and f"{spend/total:.2f}" in reason,"weighted cost")
        check("Secondary",f"{100*bad/den:.2f}%" in reason,"pooled rate")
    return dict(issues=dict(issues),alternatives=alternatives)

def run(folder=None):
    location=Path(folder) if folder else WORK
    trace_dir=location if folder else WORK/"sample"
    prefix="fresh-" if folder else ""
    meta=json.loads((trace_dir/(prefix+"run.json")).read_text(encoding="utf8"))
    records=read(location/"sample.csv")
    if digest((location/"sample.csv").read_bytes())!=meta["output_sha256"]:raise ValueError("sample hash")
    ts=[json.loads(l) for l in (trace_dir/(prefix+"cases.jsonl")).read_text(encoding="utf8").splitlines()]
    examples={r["case_id"]:unpack(r) for r in read(DATA/"sample_output.csv")}
    data={}
    audit=Audit()
    for r,row,t in zip(read(DATA/"sample_marketing_requests.csv"),records,ts,strict=True):
        cid=r["case_id"]
        if cid!=t["case_id"] or cid!=row["case_id"] or digest(dump(row).encode())!=t["row_sha256"] or t["run_id"]!=meta["run_id"]:raise ValueError("sample linkage")
        data[cid]=compare(audit,r,parse(row),t,examples[cid])
    if set(examples)!=set(data):raise ValueError("worked coverage")
    counts=Counter(k for d in data.values() for k in d["issues"])
    print(meta["run_id"],len(data),"with issues",sum(bool(d["issues"]) for d in data.values()),counts)
    for cid,rec in data.items():
        if rec["issues"] or rec["alternatives"]:print(cid,rec)
    atomic(WORK/("semantic-baseline.json" if folder else "semantic-current.json"),dump(data)+"\n")
    return data
if __name__=="__main__":run(*sys.argv[1:])
