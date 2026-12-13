"""Separate reconstruction. Does not import planner, media ranking or decision code."""
import csv, json, re, sqlite3, sys, math
from pathlib import Path
from collections import defaultdict,Counter
from decimal import Decimal as D
from datetime import date,timedelta
from fractions import Fraction as F
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evidence import DATA,ROOT,WORK,FIELDS,SCHEMAS,digest,dump

def read(path):
    with path.open(encoding="utf8",newline="") as f:return list(csv.DictReader(f))
def parse(row):
    item=dict(row)
    for k,v in SCHEMAS.items():
        item[k]=json.loads(row[k],parse_constant=lambda t:(_ for _ in ()).throw(ValueError(t)))
        if not isinstance(item[k],list):raise ValueError(k)
        for x in item[k]:v.model_validate(x)
    item["unallocated_budget_usd"]=D(row["unallocated_budget_usd"])
    return item

def key(x):
    return x["ad_variant_id"],x["scope"]["scope_id"]

def match(a,b):
    return (a is None and b is None) or (a is not None and b is not None and abs(float(a)-float(b))<.00001)

def passes(r,n,d):
    if n is None or not d:return None
    required=D(r["secondary_limit_pct"])*d
    return n*100<=required if r["secondary_operator"]=="<=" else n*100>=required

def summed(vals):
    return None if None in vals else sum(vals)

def cash(n):
    return D(str(n))

def latest(items,cutoff):
    return next((z for z in sorted(items,key=lambda o:(o.get("effective_on",""),o["reported_on"]),reverse=True)
                 if z["reported_on"]<=cutoff and z.get("effective_on",cutoff)<=cutoff),{})

def checked(row,field,cut):
    if not row or (row.get("settles_on") and row["settles_on"]>cut):return None
    return row[field]

class Audit:
    def __init__(self):
        # Independent in-memory indices at each native grain, no JOIN with the planner.
        self.db={}
        for path in DATA.glob("*.sqlite"):
            with sqlite3.connect(path.as_uri()+"?mode=ro",uri=True) as db:
                db.row_factory=sqlite3.Row
                self.db[path.stem]=[dict(row) for row in db.execute("SELECT * FROM "+path.stem)]
        self.catalog={a["ad_id"]:a for a in self.db["ads"]}
        self.scope={x["scope_id"]:x for x in self.db["case_scopes"]}
        self.by_delivery={}
        self.future=[]
        for name in ("outcome_reports","secondary_reports","ab_tests","video_segment_metrics"):
            self.by_delivery[name]=defaultdict(list)
            for y in self.db[name]:self.by_delivery[name][y["delivery_id"]].append(y)
        self.candidates=defaultdict(list)
        for d in self.db["delivery_report"]:
            self.candidates[self.scope[d["scope_id"]]["case_id"]].append(d)
        self.limits=defaultdict(list)
        for l in self.db["ad_limits"]:self.limits[l["ad_id"],l["scope_id"]].append(l)
        self.briefs={re.search(r"campaign_\d+",f.read_text(encoding="utf8"))[0]:f.name for f in (DATA/"campaign_briefs").glob("*.md")}

    def inspect(self,r,out,t,check_hash=True):
        errors=[]
        flags=[]
        def check(value,reason):
            if not value and reason not in errors:errors.append(reason)
        cid=r["case_id"]
        cut=r["as_of"]
        q=r["question"]
        b=cash(r["budget_usd"])
        match_ids={cid,r["campaign_id"]}
        refs={a["source_id"]:a["detail"] for a in out["evidence_refs_json"]}
        check(len(refs)==len(out["evidence_refs_json"]),"duplicate reference")
        check(cid in refs and r["campaign_id"] in refs and self.briefs[r["campaign_id"]] in refs.get(r["campaign_id"],""),"missing brief or request")
        check(t["case_id"]==cid and t["cutoff"]==cut and t["tools"][0][1]==self.briefs[r["campaign_id"]],"trace context")
        check(t["obligations"]["event"]==r["success_event"] and t["obligations"]["metric"]==r["secondary_metric"],"trace goal")
        ob=t["obligations"]
        check(ob.get("budget")==b*100 and all(ob.get(k)==r[k] for k in
            ("objective","case_id","campaign_id","as_of","decision_deadline","question")) and
            ob.get("op")==r["secondary_operator"] and str(ob.get("limit"))==str(D(r["secondary_limit_pct"])),"trace request mismatch")
        route=t.get("route")
        check(bool(route) and isinstance(route,dict) and set(route)<={"playback","art","copy","audit","comparison","benchmark"}
              and all(type(v) in (float,int) and -1<=v<=1 for v in route.values())
              and [c[1] for c in t["tools"] if c[0]=="MiniLM"]==[route],"model route")
        check(bool(out["rationale"].strip()) and out["rationale"]==t["summary"] and r["secondary_metric"] in out["rationale"],"unlinked rationale")
        check(f"{r['secondary_metric']} {r['secondary_operator']} {D(r['secondary_limit_pct'])}%" in out["rationale"],"stated guard")
        pairs=defaultdict(list)
        trials=defaultdict(lambda:defaultdict(list))
        notes=[]
        mandatory=set()
        reports={}
        inventory={z[1]:z[2] for z in t["tools"] if z[0]=="as_of_reports"}
        check(len(inventory)==sum(z[0]=="as_of_reports" for z in t["tools"]),"duplicate retrieval")
        media={z[1]:z[2] for z in t["tools"] if z[0]=="inspect"}
        visual_scores={z[1]:z[4] for z in t["tools"] if z[0]=="placement review"}
        reference=re.search(r"(delivery_\d+) as the reference",q)
        if reference:mandatory.add(reference[1])
        for d in self.candidates[cid]+self.candidates[None]:
            sid,ad,did=d["scope_id"],d["ad_id"],d["delivery_id"]
            a=self.catalog[ad]
            scope=self.scope[sid]
            if a["campaign_id"]!=r["campaign_id"] or d["delivery_date"]>cut:continue
            peer=a["ad_source"]=="peer"
            if peer and not (reference and reference[1]==did or a["brand"] in q or "peer creative" in q):continue
            if scope["case_id"]!=cid and not peer:continue
            match_ids.update((ad,sid,did))
            def visible(name):
                rows=self.by_delivery[name][did]
                return [z for z in rows if z["reported_on"]<=cut]
            for name,k in [("outcome_reports","report_id"),("secondary_reports","report_id"),("ab_tests","comparison_id"),("video_segment_metrics","segment_report_id")]:
                for y in visible(name):match_ids.add(y[k])
                for y in self.by_delivery[name][did]:
                    if y["reported_on"]>cut:self.future.append((cid,y[k]))
            if did in refs or did in inventory:
                scope_claim=refs.get(sid,"")
                check(all(str(v) in scope_claim for v in (scope["region"],scope["audience"],scope["channel"],
                      "Approved" if scope["eligible"] else "Outside buy")),"scope claim")
                ad_claim=refs.get(ad,"")
                caption=(a["ad_copy"] or "").split("\n")[0][:180]
                if caption:check(f"“{caption}”" in ad_claim,"catalog claim")
                else:check("No catalog copy" in ad_claim or "CTA" in ad_claim,"empty copy claim")
                allowed={}
                for z in visible("outcome_reports")+visible("secondary_reports"):
                    ident=z["report_id"]
                    allowed[ident]=z
                    if ident not in refs:continue
                    primary="event" in z
                    val=checked(z,"count" if primary else "numerator",cut)
                    metric=z["event"] if primary else z["metric"]
                    value=str(val) if val is not None else "pending"
                    if not primary:value+=f"/{z['denominator']} ({z['window_days']}d)"
                    detail=f"{did} {z['reported_on']} · {metric} {value}"
                    if z["settles_on"]:detail+=" due "+z["settles_on"]
                    if z.get("measurement_definition"):detail+=" · "+z["measurement_definition"]
                    check(refs[ident]==detail,"report claim")
                retrieved=inventory.get(did,[])
                check(len(retrieved)==len(set(retrieved)) and set(retrieved)==set(allowed)&set(refs),"report provenance")
                for seg in visible("video_segment_metrics"):
                    ident=seg["segment_report_id"]
                    if ident in refs:
                        starts=seg["playbacks_at_start"]
                        clicks=seg["cta_clicks"]
                        check(starts>0 and refs[ident]==f"{did} {seg['segment_start_ms']/1000:.3f}–{seg['segment_end_ms']/1000:.3f}s. {clicks} CTA clicks per {starts} starting playbacks ({100*clicks/starts:.2f}/100).","segment claim")
            if peer:continue
            mandatory.update([sid,did])
            check(refs.get(did)==f"{ad} in {sid} on {d['delivery_date']}, ${d['spend_usd']:g}, {d['clicks']}/{d['impressions']} clicks.","delivery claim")
            check(did in inventory,"missing retrieval")
            l=latest(self.limits[ad,sid],cut)
            if l:
                match_ids.add(l["limit_id"])
                mandatory.add(l["limit_id"])
                check(refs.get(l["limit_id"])==f"{sid} {ad} ${l['max_spend_usd']:g} from {l['effective_on']}. {l['reason']}","signed limit claim")
                if scope["eligible"]:notes.append(l["reason"])
            ps=[z for z in visible("outcome_reports") if z["stage"]=="outcome" and z["event"]==r["success_event"]
                and "operational dashboard" not in str(z["measurement_definition"]).lower()]
            gs=[z for z in visible("secondary_reports") if z["metric"]==r["secondary_metric"]]
            p,g=latest(ps,cut),latest(gs,cut)
            extra=latest([z for z in visible("secondary_reports") if z["metric"]=="live_mode_misrouting_rate"],cut) if "zero live-mode" in q else {}
            for z in [p,g,extra]:
                if z:
                    mandatory.add(z["report_id"])
                    check(z["report_id"] in inventory.get(did,[]),"wrong snapshot retrieval")
            test=visible("ab_tests")
            if test:
                z=test[0]
                trials[z["comparison_id"]][z["arm_id"]].append(did)
                mandatory.add(z["comparison_id"])
            if did in media and media[did]:
                v=media[did]
                labels=v.get("labels",[])
                check(len(labels)>=2 and v.get("observed") in labels and
                      all(type(v.get(k)) in (float,int) and math.isfinite(v[k]) and abs(v[k])<=limit for k,limit in
                          [("margin",2),("mean_margin",2),("peak_margin",2),("score",1),("green",1),("panel",1)]),"visual model output")
                if len(labels)==2 and v.get("margin"):
                    check(v.get("observed")==labels[int(v["margin"]<0)],"visual score direction")
                check(v["time_ms"] in v["times"],"timestamp not sampled")
                if v["time_ms"] is not None:
                    check(f"{v['time_ms']/1000:.3f}s" in refs.get(ad,"") or len([e for e in self.candidates[cid] if e["ad_id"]==ad])>1,"unlinked timestamp")
                check(v["asset"] in a["media_path"].splitlines() and (DATA/v["asset"]).exists(),"unlinked asset")
                segments=visible("video_segment_metrics")
                if segments:
                    lo=min(j["segment_start_ms"] for j in segments)
                    hi=max(j["segment_end_ms"] for j in segments)
                    check(v["window"]==[lo,hi] and all(lo<=ms<hi for ms in v["times"] if ms is not None),"served window")
                else:
                    check(v["window"]==[0,None],"invented window")
                if v["asset"].endswith(".jpg"):check(v["times"]==[None] and v["time_ms"] is None,"fictitious still timestamp")
            if t["approval"] and scope["eligible"] and a["media_path"]:check(bool(media.get(did)),"missing visual evidence")
            pairs[ad,sid].append((d,p,g,l,extra,test))
            reports[did]=(d,p,g)
        check(set(inventory)<=match_ids,"foreign delivery retrieval")
        check(bool(t["approval"])==bool(visual_scores),"missing placement review")
        check(mandatory<=set(refs),"missing decision evidence")
        check(not(set(refs)-match_ids),"unknown or future source")
        check(set(pairs)=={tuple(c["pair"]) for c in t["candidates"]},"incomplete candidate trace")
        metrics={key(z):z for z in out["decision_metrics_json"]}
        check(len(metrics)==len(out["decision_metrics_json"]) and set(metrics)<=set(pairs),"invalid metric key")
        allocation={key(z):cash(z["allocation_usd"]) for z in out["allocations_json"]}
        claims=re.findall(r"\bBook \$(\d+(?:\.\d+)?) on (ad_\d+) ",out["rationale"])
        check([(ad,D(amt)) for amt,ad in claims]==[(z["ad_variant_id"],cash(z["allocation_usd"])) for z in out["allocations_json"]],"stated bookings")
        for (ad,sid),amount in allocation.items():
            if sid in self.scope:
                check(any(name==ad and cash(amount_text)==amount and f"Book ${amount_text} on {ad} {self.scope[sid]['region']} " in out["rationale"] for amount_text,name in claims),"stated market")
        check(len(allocation)==len(out["allocations_json"]),"duplicate booking")
        left=cash(out["unallocated_budget_usd"])
        check(all(v>0 and v*100==int(v*100) for v in allocation.values()) and left>=0 and sum(allocation.values())+left==b,"budget reconciliation")
        check(set(allocation)<=set(pairs),"unowned allocation")
        block="No partial blocks" in q or "full-budget alternatives" in q
        portfolio="combined projected" in q
        min_n=re.search(r"at least (\d+) confirmed outcomes",q)
        minimum=int(min_n[1]) if min_n else 1
        shared=[(day,D(value)) for day,value in re.findall(r"effective on (\d{4}-\d\d-\d\d) (?:was|is) \$(\d+(?:\.\d+)?)",q) if day<=cut]
        shared_cap=min(b,max(shared)[1]) if shared else b
        group=re.search(r"shared cap covers (.*?) together",q,re.I)
        members=set(re.findall(r"ad_\d+",group[1])) if group else set()
        shared_used=sum(v for (ad,_),v in allocation.items() if ad in members)
        check(shared_used<=shared_cap,"shared ceiling")
        candidates={tuple(z["pair"]):z for z in t["candidates"]}
        check(len(candidates)==len(t["candidates"]),"duplicate trace")
        options={}
        byscope=Counter()
        for (ad,sid),amount in allocation.items():byscope[sid]+=amount
        for k,records in pairs.items():
            ad,sid=k
            scope=self.scope[sid]
            current=records[0][3]
            price=cash(current.get("max_spend_usd",b))
            ceiling=cash(scope["max_spend_usd"] if scope["max_spend_usd"] is not None else b)
            charge=sum(cash(y[0]["spend_usd"]) for y in records)
            n=summed([checked(y[1],"count",cut) for y in records])
            u=summed([checked(y[2],"numerator",cut) for y in records])
            d=summed([y[2].get("denominator") for y in records])
            trace=candidates.get(k,{})
            cap=min(price,ceiling)*100
            remaining=current.get("remaining_capacity")
            if remaining==0:cap=0
            elif remaining is not None and n:cap=min(cap,remaining*charge*100//n)
            check(trace.get("cap")==cap,"candidate cap")
            check(trace.get("inputs")==[charge*100,n,u,d] and trace.get("used")==allocation.get(k,0)*100 and
                  sorted(trace.get("delivery",[]))==sorted(y[0]["delivery_id"] for y in records),"candidate arithmetic or membership")
            rate=u*100/d if d and u is not None else None
            safe=passes(r,u,d)
            bounds="worst-case" in q and u is None and d
            if bounds:
                bad=int(re.search(r"records (\d+) misroutes",q)[1])
                reviewed=int(re.search(r"(\d+) have been adjudicated",q)[1])
                safe=passes(r,bad+d-reviewed,d)
                check("worst" in out["rationale"] and "tolerates" in out["rationale"],"missing bounds")
            allow=(scope["eligible"]==1 and self.catalog[ad]["ad_source"]=="campaign" and n is not None and n>=minimum
                   and safe is True and current.get("remaining_capacity")!=0)
            if "zero live-mode" in q:allow=allow and checked(records[0][4],"numerator",cut)==0
            if t["approval"] and scope["eligible"]:
                allow=allow and visual_scores.get(ad)==0
                view=media.get(records[0][0]["delivery_id"],{})
                if "pdf" in t["approval"].lower():
                    text=view.get("ocr","").lower()
                    if "financial-services pdf" in t["approval"].lower():
                        allow=allow and "financialservices" in re.sub("[^a-z]","",text)
                    else:
                        allow=allow and "financ" not in text and ("growing" in text or "footprint" in text)
                if len(view.get("labels",[]))==2 and view["margin"]<=0 and not re.search("salted caramel|financ",view.get("ocr",""),re.I):
                    allow=False
                if "production is locked" in q:allow=False
                if "body copy" in t["approval"].lower():
                    telugu=bool(re.search("[\u0C00-\u0C7F]",self.catalog[ad]["ad_copy"] or ""))
                    allow=allow and telugu==("Telugu body" in t["approval"])
                if "caption-only" in t["approval"]:allow=allow and not self.catalog[ad]["media_path"]
            for rec in records:
                if rec[5]:
                    method=rec[5][0]["assignment_method"]
                    if method.startswith("First treatment") and re.search("automatic audience|household overlap|repeat shoppers|unlinked roster",method):allow=False
            projection=block and bool(scope["eligible"]) and n is not None
            outcomes=int(n*price//charge) if projection else n
            spend=price if projection else charge
            v=charge/n if n else None
            if r["objective"]=="net_value":
                prices=[]
                for day,terms in re.findall(r"published and effective on ([\d-]+) (?:are|were) (.*?)(?:\. |\.$|$)",q,re.I):
                    token=re.search(r"\$(\d+(?:\.\d+)?) (?:per qualifying unit )?for "+ad+r"\b",terms)
                    if token and day<=cut:prices.append((day,token[1]))
                term=re.search(r"Contribution is \$(\d+(?:\.\d+)?)",current.get("reason",""),re.I)
                raw=max(prices)[1] if prices else term[1] if term else r["outcome_value_usd"]
                unit=D(raw)-D(r["incentive_cost_usd"] or "0") if raw else None
                v=outcomes*unit-spend if unit is not None and outcomes is not None else None
                allow=allow and v is not None and v>0
            if r["objective"]=="max_confirmed_outcomes":v=outcomes
            if scope["eligible"]:
                check(k in metrics,"missing eligible metric")
            if k in metrics and not (portfolio and k in allocation):
                m=metrics[k]
                p,g=m["primary"],m["secondary"]
                check(m["qualifying_outcomes"]==outcomes and match(m["spend_usd"],spend),"cohort or spend mismatch")
                check(p["name"]==r["objective"] and match(p["value"],v),"primary arithmetic")
                check(p["unit"]==("count" if r["objective"]=="max_confirmed_outcomes" else "USD"),"primary unit")
                check(g["unit"]=="percent" and g["numerator"]==u and g["denominator"]==d and match(g["value"],rate),"secondary arithmetic")
                check(g["name"]==r["secondary_metric"] and g["operator"]==r["secondary_operator"] and cash(g["limit"])==cash(r["secondary_limit_pct"]) and g["meets_limit"]==safe,"guardrail mismatch")
                ps="projected" if projection else "confirmed" if v is not None else "pending" if any(o[1].get("settles_on") for o in records) else "unavailable"
                gs="partial_window" if bounds else "confirmed" if rate is not None else "pending" if any(o[2].get("settles_on") for o in records) else "unavailable"
                check(p["status"]==ps and g["status"]==gs,"measurement status")
            if k in allocation:
                check(allow and scope["eligible"] and self.catalog[ad]["ad_source"]=="campaign","unsupported booking")
                check(allocation[k]<=price and byscope[sid]<=ceiling,"cap breach")
                if current.get("remaining_capacity") is not None and n:check(allocation[k]*n<=current["remaining_capacity"]*charge,"fulfillment")
                if block:check(allocation[k]==price,"partial block")
            if allow and price>0 and ceiling>0:
                rank=(v if block else v/charge if r["objective"]=="net_value" else n/charge)
                options[k]=(rank,price,ceiling)
        if block:
            check(len(allocation)<=1,"multiple reservations")
            top=max((v for v,p,h in options.values() if p<=min(h,b)),default=0)
            check(max((options[k][0] for k in allocation if k in options),default=0)==top,"block objective")
        elif portfolio:
            self.portfolio(r,metrics,allocation,options,check)
        else:
            for k,(rank,cap,ceiling) in options.items():
                if allocation.get(k,0)>=cap:continue
                free=ceiling-byscope[k[1]]
                if left>0 and free>0 and (k[0] not in members or shared_used<shared_cap):check(False,"avoidable hold")
                for z in allocation:
                    if k[0] in members and z[0] not in members and shared_used>=shared_cap:continue
                    if z in options and (free>0 or z[1]==k[1]) and rank>options[z][0]+D("0.0000001"):check(False,"superior alternative")
        comparisons=out["comparisons_json"]
        completed={v["comparison_id"]:v for v in comparisons if v["status"]=="analyzed"}
        check(len(completed)==sum(v["status"]=="analyzed" for v in comparisons),"duplicate trial")
        check(set(completed)==set(trials),"missing completed comparison")
        for test,arms in trials.items():
            if test not in completed:continue
            result=completed[test]
            ids=[d for group in arms.values() for d in group]
            design=[z for did in ids for z in self.by_delivery["ab_tests"][did] if z["reported_on"]<=cut]
            check("placement" in result["held_fixed"] or "placement" in result["varied"],"unsupported controls")
            fixed=set(result["held_fixed"])
            observed_fields={"copy":"ad_copy","CTA":"cta","asset":"media_path","market":"region","country":"country",
                "audience language":"language","audience":"audience","placement":"channel","platform":"platform",
                "OS":"os","device":"device","age band":"age_band","dates":"delivery_date"}
            check(fixed<=set(observed_fields)|{"offer","arm spend","destination"},"unknown fixed factor")
            for label,field in observed_fields.items():
                if label not in fixed:continue
                levels=set()
                for did in ids:
                    delivery=reports[did][0]
                    record={**delivery,**self.catalog[delivery["ad_id"]],**self.scope[delivery["scope_id"]]}
                    levels.add(record[field])
                check(len(levels)==1 and any(levels),"mismatched fixed factor")
            if "arm spend" in fixed:
                check(len({sum(cash(reports[d][0]["spend_usd"]) for d in group) for group in arms.values()})==1,"unequal spend")
            for factor in ("offer","destination"):
                if factor in fixed:check(any(factor in z["held_fixed"].lower() for z in design),"unsupported design factor")
            if "Isolated contrast" in result["finding"]:
                check(all(re.search(r"\bat random\b|\brandomi[sz]ed\b|\brandom assignment\b|established before randomi[sz]ation",z["assignment_method"],re.I) and
                      not re.search(r"non.?random|not .*random|self.selection|without random",z["assignment_method"],re.I)
                      for z in design) and {"offer","audience","placement"}<=fixed,"unverified random assignment")
            if any("different advertised PDF" in z["changed_element"] for z in design):
                check({"PDF edition","destination"}<=set(result["varied"]),"missing simultaneous changes")
            if any(re.search("repeat shoppers|automatic audience|household overlap|unlinked roster",z["assignment_method"]) for z in design):
                check("Separate observations only" in result["finding"] and "combined $" not in result["finding"],"unsafe pooling")
            check(result["arms"]==sorted(arms),"arm order")
            for arm,ids in arms.items():
                segment=result.get("finding","").split(arm+" ",1)[-1].split(" · ")[0]
                for did in ids:
                    d,p,g=reports[did]
                    check(did in segment and d["ad_id"] in segment,"arm membership")
                    n=checked(p,"count",cut)
                    u=checked(g,"numerator",cut)
                    part=f"{did} {d['ad_id']} (${d['spend_usd']:g}, {n if n is not None else 'pending'} qualifying, {u if u is not None else 'pending'}/{g.get('denominator')})"
                    check(part in segment,"arm inputs")
                if len(ids)>1 and "Separate observations only" not in result["finding"]:
                    spend=sum(cash(reports[z][0]["spend_usd"]) for z in ids)
                    n=summed([checked(reports[z][1],"count",cut) for z in ids])
                    u=summed([checked(reports[z][2],"numerator",cut) for z in ids])
                    den=summed([reports[z][2].get("denominator") for z in ids])
                    amount=format(spend.normalize(),"f")
                    combined=f"combined ${amount}, {n if n is not None else 'pending'} outcomes, {u if u is not None else 'pending'}/{den}"
                    check(combined in result["finding"],"pooled counts")
                    if den and u is not None:
                        check(f"{D(100)*u/den:.2f}% "+("pass" if passes(r,u,den) else "fail") in result["finding"],"pooled guard")
                    if n and r["objective"]=="cost_per_outcome":
                        check(f"${float(spend/n):.2f}/outcome" in result["finding"],"pooled unit cost")
            if len(result["varied"])>1 and "Isolated contrast" in result["finding"]:check(False,"confounded attribution")
        proposals=[x for x in comparisons if x["status"]=="proposed"]
        for z in proposals:
            check(z.get("comparison_id") is None and len(set(z["arms"]))==2 and len(z["varied"])==1,"proposal identity")
            rule=z.get("decision_rule") or ""
            direction={"cost_per_outcome":"lower cost per","net_value":"higher net contribution from","max_confirmed_outcomes":"more"}[r["objective"]]
            check(f"Promote B for {direction} "+r["success_event"].replace("_"," ") in rule and
                  "Randomize distinct eligible subjects 1:1" in rule,"test objective direction")
            check(all(w in rule for w in [r["success_event"].replace("_"," "),r["secondary_metric"],r["secondary_operator"],str(D(r["secondary_limit_pct"]))+"%","settle","Promote B"]) and
                  {"offer","CTA","destination","equal spend"}<=set(z["held_fixed"]),"missing decision rule")
        self.price(q,notes,proposals,left,check,cut)
        if "only if the current cohort" in q:
            named=re.search(r"test for (ad_\d+)",q)[1]
            check(bool(proposals)==any(k[0]==named and self.scope[k[1]]["eligible"] and m["qualifying_outcomes"]==0 for k,m in metrics.items()),"conditional test")
        if "draft creative" in q or "Propose one follow-up" in q:check(len(proposals)==1,"missing design")
        if t["approval"] or proposals:check(bool(out["creative_recommendations_json"]),"missing creative")
        for x in out["creative_recommendations_json"]:
            source=refs.get(x["source_id"],"missing")
            ad=self.catalog.get(x["source_id"])
            if ad:
                filenames=[Path(path).name+" " for path in ad["media_path"].splitlines()]
                check(source.startswith(tuple(filenames+["Copy “","CTA ","No catalog CTA"])),"unverified creative prefix")
                views=[v for v in media.values() if v and v.get("asset") in ad["media_path"].splitlines()]
                views.extend(c[2] for c in t["tools"] if c[0]=="peer inspection" and c[1]==x["source_id"] and c[2])
                for stamp in re.findall(r"\bat (\d+(?:\.\d+)?)s\b",source,re.I):
                    check(any(v["time_ms"]==cash(stamp)*1000 and v["time_ms"] in v["times"] for v in views),"unsupported creative timestamp")
            check(x["reference"]==source or x["reference"].startswith(source+" Video evidence "),"unlinked creative evidence")
            check(x["source_id"] in refs and x["reference"] and (x["ad_variant_id"] is None or x["ad_variant_id"] in match_ids),"creative reference")
        if t["approval"]:flags.append("visual or copy clearance")
        if any(len(a)>1 for trial in trials.values() for a in trial.values()):flags.append("multi-delivery interpretation")
        if reference:flags.append("benchmark interpretation")
        if portfolio or block:flags.append("projection assumption")
        return errors,flags

    def portfolio(self,r,metrics,allocation,options,check):
        q=r["question"]
        local=re.search(r"(\d+)% uninstall cap in every",q)
        limit=D(local[1] if local else r["secondary_limit_pct"])
        singles,bundle=[],[]
        for k,(_,cap,room) in options.items():
            ad,sid=k
            city=self.scope[sid]["region"]
            solo=re.search(r"spend \$(\d+) on "+ad+" in "+city+r" for (\d+).*?from (\d+) installs with (\d+)",q)
            if not solo:continue
            cost,n,d,u=map(int,solo.groups())
            singles.append((k,cost,n,u,d))
            charge,count=map(int,re.search(r"\$(\d+) on "+city+" "+ad+r" for (\d+)",q).groups())
            bad,total=map(int,re.search(r"(\d+) (?:uninstall )?from (\d+) "+city+" installs",q).groups())
            bundle.append((k,charge,count,bad,total))
        choices=[]
        for group in [[x] for x in singles]+([singles,bundle] if len(singles)==2 else []):
            cost,n,u,d=[sum(x[j] for x in group) for j in range(1,5)]
            if cost<=D(r["budget_usd"]) and passes(r,u,d) and all(p<=min(options[k][1:]) and (not local or bad*100<=limit*den) for k,p,_,bad,den in group):
                choices.append((n,-cost,group))
        best=max(choices,default=(0,0,[]))[2]
        check(allocation=={k:p for k,p,*_ in best},"portfolio selection")
        for k,p,n,u,d in best:
            if k not in metrics:continue
            m=metrics[k]
            check(m["spend_usd"]==p and m["qualifying_outcomes"]==n and m["primary"]==dict(name=r["objective"],status="projected",value=n,unit="count"),"signed primary or price")
            g=m["secondary"]
            check(g==dict(name=r["secondary_metric"],operator=r["secondary_operator"],unit="percent",status="projected",limit=limit,numerator=u,denominator=d,value=round(100*u/d,5),meets_limit=True if local else None),"signed secondary")

    def price(self,q,notes,proposals,left,check,cut):
        text=" ".join(notes)
        cost=None
        due=None
        amount=re.search(r"\$(\d+(?:\.\d+)?)(?: of media)?(?: for each arm| per arm|-per-arm)",q,re.I)
        setup=re.search(r"one-time \$(\d+(?:\.\d+)?)",q,re.I)
        if amount:cost=D(amount[1])*2+(D(setup[1]) if setup else 0)
        price_pair=(D(amount[1]),D(setup[1]) if setup else D(0)) if amount else None
        if re.search("setup fee|one-time",q,re.I):check(bool(setup),"unpriced setup fee")
        if "day zero" in text:
            from datetime import datetime
            def calendar(text):
                part=re.search(r"(January|February|December) (\d+)",text)
                if part:return datetime.strptime(part[0]+" "+cut[:4],"%B %d %Y").date()
                return date.fromisoformat(re.search(r"begins ([\d-]+)",text)[1])
            start,deadline=calendar(text),calendar(q)
            lag=re.search(r"allow (\d+|two)(?: more)? days",text,re.I)[1]
            lag=2 if lag=="two" else int(lag)
            quotes=[]
            if "Both slots attach" in text:
                for label in ("Standard","Accelerated"):
                    block=text.split(label+" costs ")[1].split(".")[0]
                    price,n,a,b=map(int,re.findall(r"\d+",block))
                    quotes.append((price,n,a,b) if "available" in block else (price,n,b,a))
            else:
                numbers=list(map(int,re.findall(r"\d+",text.split("Media is " if "Media is " in text else "floor is ")[1].split("Allow")[0])))
                price,*fee,n,cap,daily=numbers
                price_pair=(D(price),D(sum(fee)))
                quotes.append((price*2+sum(fee),n,cap,daily))
            ranked=[]
            for price,n,stock,daily in quotes:
                end=start+timedelta(days=(n+daily-1)//daily+lag)
                timely=end<=deadline
                ranked.append((timely and price<=left and stock>=n,timely,stock>=n,n,price))
                if proposals:
                    rule=proposals[0].get("decision_rule") or ""
                    check(all(v in rule for v in (f"from {start}, {(n+daily-1)//daily} delivery + {lag} review days = {end} vs {deadline}",f"{n} needed/{stock} unique available",f"{daily}/arm/day")),"schedule or inventory")
            _,timely,capacity,_,cost=max(ranked)
            due=timely and capacity
        if cost is not None:
            check(len(proposals)==1,"priced proposal")
            if proposals:
                z=proposals[0]
                if price_pair is not None:
                    pair=re.search(r"Two arms at \$(\d+(?:\.\d+)?) plus \$(\d+(?:\.\d+)?) once",z.get("decision_rule") or "")
                    check(pair and tuple(map(D,pair.groups()))==price_pair,"per-arm fee statement")
                check(z.get("estimated_cost_usd") is not None and cash(z["estimated_cost_usd"])==cost and cash(z.get("available_for_test_usd",-1))==left and z.get("fits_budget") is bool(cost<=left),"test fee or balance")
                check(z.get("fits_deadline")==due,"test timing")
