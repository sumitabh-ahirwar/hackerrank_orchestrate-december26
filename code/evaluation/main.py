"""Run the independent audit, sample comparison and adversarial checks."""
import copy,hashlib,sys,json,csv,re
from collections import Counter
from pathlib import Path
from audit import Audit,ROOT,DATA,WORK,FIELDS,read,parse,key,digest,dump,cash
from evidence import atomic

FOLDER=Path(__file__).resolve().parent

def evaluate(sample):
    folder=WORK/"sample" if sample else FOLDER.parent/"traces"
    path=WORK/"sample.csv" if sample else ROOT/"output.csv"
    raw=path.read_bytes()
    if not (b"\r" not in raw and raw.endswith(b"\n")):raise ValueError("Integrity check failed at 14")
    if not (raw.splitlines()[0].decode()==",".join(FIELDS)):raise ValueError("Integrity check failed at 15")
    rows=read(path)
    req=read(DATA/("sample_marketing_requests.csv" if sample else "marketing_requests.csv"))
    traces=[json.loads(l) for l in (folder/"cases.jsonl").read_text(encoding="utf8").splitlines()]
    meta=json.loads((folder/"run.json").read_text(encoding="utf8"))
    if not (len(rows)==len(traces)==len(req)==len(set(r["case_id"] for r in rows))==(37 if sample else 500)):raise ValueError("Integrity check failed at 20")
    if not (meta["completed"]==len(rows) and meta["output_sha256"]==digest(raw)):raise ValueError("Integrity check failed at 21")
    if not (not set(r["case_id"] for r in read(DATA/"sample_marketing_requests.csv")) & set(r["case_id"] for r in read(DATA/"marketing_requests.csv"))):raise ValueError("Integrity check failed at 22")
    audit=Audit()
    stats=Counter()
    data=[]
    for r,row,t in zip(req,rows,traces):
        if not (r["case_id"]==row["case_id"]==t["case_id"]):raise ValueError("Integrity check failed at 27")
        if not (t["row_sha256"]==digest(dump(row).encode()) and t["run_id"]==meta["run_id"]):raise ValueError("Integrity check failed at 28")
        stats.update(t["usage"])
        out=parse(row)
        errors,flags=audit.inspect(r,out,t)
        data.append((r,out,t,errors,flags))
    if not (stats==meta["usage"]):raise ValueError("Integrity check failed at 33")
    return meta,data,audit

def worked(data):
    # Worked examples use several optional shapes. Our writer has a stricter contract.
    expected={r["case_id"]:{k:json.loads(v) if k.endswith("_json") else cash(v) if k=="unallocated_budget_usd" else v for k,v in r.items()}
              for r in read(DATA/"sample_output.csv")}
    counts=Counter()
    differences=[]
    for r,p,t,errors,flags in data:
        ref=expected[r["case_id"]]
        def allocations(o):return {key(x):cash(x["allocation_usd"]) for x in o["allocations_json"]}
        def comparisons(o):return {(v["status"],v["comparison_id"],v.get("estimated_cost_usd")) for v in o["comparisons_json"]}
        def citations(o):return {v["source_id"] for v in o["evidence_refs_json"]}
        def metrics(o):return {key(x):x for x in o["decision_metrics_json"]}
        measured=metrics(p)
        required=metrics(ref)
        counts["extra_metric_pairs"]+=len(set(measured)-set(required))
        counts["reference_pairs"]+=len(required)
        for k,m in required.items():
            pred=measured.get(k)
            if pred and all(pred[x]["status"]==m[x]["status"] and
                ((pred[x]["value"] is None and m[x]["value"] is None) or
                 (pred[x]["value"] is not None and m[x]["value"] is not None and abs(pred[x]["value"]-m[x]["value"])<=.00501))
                 for x in ("primary","secondary")) and pred["secondary"]["meets_limit"]==m["secondary"]["meets_limit"]:
                counts["matching_pairs"]+=1
            else:differences.append(r["case_id"]+" metric "+str(k))
        tests={"allocation":allocations(p)==allocations(ref) and p["unallocated_budget_usd"]==ref["unallocated_budget_usd"],
               "comparison":comparisons(p)==comparisons(ref),
               "creative_coverage":not ref["creative_recommendations_json"] or bool(p["creative_recommendations_json"]),
               "internally_consistent":not errors}
        for k,ok in tests.items():
            if ok:counts[k]+=1
            else:differences.append(r["case_id"]+" "+k)
        if p["creative_recommendations_json"] and not ref["creative_recommendations_json"]:counts["extra_creative"]+=1
        counts["worked_citations"]+=len(citations(ref))
        counts["shared_citations"]+=len(citations(ref)&citations(p))
        if citations(ref)-citations(p):differences.append(r["case_id"]+" additional worked sources "+", ".join(sorted(citations(ref)-citations(p))))
    return counts,differences

def mutations(data,audit):
    results={}
    def run(name,selector,edit,expected):
        r,p,t,errors,_=next(case for case in data if not case[3] and selector(*case[:3]))
        changed=copy.deepcopy(p)
        edit(changed)
        failures,_=audit.inspect(r,changed,t)
        results[name]=dict(case=r["case_id"],detected=expected in failures,violations=failures)
    def funded(r,p,t):return bool(p["allocations_json"])
    run("overspend",funded,lambda p:p["allocations_json"][0].update(allocation_usd=100000),"budget reconciliation")
    run("ineligible ad",lambda r,p,t:funded(r,p,t) and any(not audit.scope[x["scope"]["scope_id"]]["eligible"] for x in p["decision_metrics_json"]),
        lambda p:p["allocations_json"][0].update(next({k:x[k] for k in ["ad_variant_id","scope"]} for x in p["decision_metrics_json"] if not audit.scope[x["scope"]["scope_id"]]["eligible"])),"unsupported booking")
    future=dict(audit.future)
    run("future citation",lambda r,p,t:r["case_id"] in future,
        lambda p:p["evidence_refs_json"].append({"source_id":future[p["case_id"]],"detail":"late"}),"unknown or future source")
    run("wrong denominator",lambda r,p,t:p["decision_metrics_json"][0]["secondary"]["denominator"] is not None and "combined projected" not in r["question"],
        lambda p:p["decision_metrics_json"][0]["secondary"].update(denominator=987654),"secondary arithmetic")
    run("swapped arm",lambda r,p,t:p["comparisons_json"] and p["comparisons_json"][0]["status"]=="analyzed",
        lambda p:p["comparisons_json"][0]["arms"].reverse(),"arm order")
    run("invented source",funded,lambda p:p["evidence_refs_json"].append({"source_id":"imaginary","detail":"invalid"}),"unknown or future source")
    def double(p):
        x=p["comparisons_json"][-1]
        question=next(r["question"] for r,o,*_ in data if p["case_id"]==r["case_id"])
        x["estimated_cost_usd"]+=int(re.search(r"one-time \$(\d+)",question)[1])
    run("fee twice",lambda r,p,t:"one-time $" in r["question"],double,"test fee or balance")
    return results

def usage_report(meta,n):
    c=Counter(meta["usage"])
    total=c["text_tokens"]+c["clip_tokens"]
    calls=c["text_calls"]+c["clip_calls"]+c["vision_calls"]+c["ocr_calls"]
    text=f"""# Inference usage

Run \x60{meta['run_id']}\x60 on {n} scored requests. Output SHA-256 \x60{meta['output_sha256']}\x60.
Started {meta['start']}, ended {meta['ended']}. Active time {meta['elapsed']:.1f} seconds.

|Local model and operation|Calls|Input text tokens|Generated tokens|Input images|USD|
|---|---:|---:|---:|---:|---:|
|{meta['models']['text'][0]} via PyTorch {meta['device']}|{c['text_calls']}|{c['text_tokens']}|0|0|0|
|{meta['models']['clip'][0]} ONNX text|{c['clip_calls']}|{c['clip_tokens']}|0|0|0|
|Same CLIP ONNX vision|{c['vision_calls']}|0|0|{c['images']}|0|
|RapidOCR ONNX 1.4.4, pipeline invocations|{c['ocr_calls']}|0|N/A|{c['ocr_calls']}|0|
|Total|{calls}|{total}|0|{c['images']+c['ocr_calls']}|0|

Total text tokens {total}, {total/n:.3f} per request. Estimated inference charges USD 0 total, USD 0 per request.
Basis as of {meta['start'][:10]} is local execution on participant hardware with downloaded weights and no metered provider or billable preprocessing. Electricity, hardware and connectivity excluded. OCR produces character strings without an LLM token meter. Embeddings produce no generated tokens. Images are counted separately, without assigning a fictitious token equivalent.

Input counts sum non-padding tokenizer attention masks, including special tokens. Each batch counts once. Prompt batches can cover several cases. Usage belongs to the first case that computed each batch or asset. Resumed checkpoints preserve their original counts.
Cache hits for MiniLM, CLIP text, CLIP vision and OCR were {c['text_hits']}, {c['clip_hits']}, {c['vision_hits']} and {c['ocr_hits']}. Case retries {meta['retries']}. No paid preprocessing. MiniLM revision \x60{meta['models']['text'][1]}\x60. CLIP revision \x60{meta['models']['clip'][1]}\x60. The run manifest records individual file digests.

The evaluator uses no inference. Development, sample checks and Codex assistance are excluded. Development-session token costs are unavailable here.
"""
    atomic(FOLDER/"usage_report.md",text)

def report():
    sample,dev,_=evaluate(True)
    counts,differences=worked(dev)
    from semantic import run as compare_samples
    meaning=compare_samples()
    gaps=sum(bool(item["issues"]) for item in meaning.values())
    meta,data,audit=evaluate(False)
    corrupt=mutations(data,audit)
    sys.path.insert(0,str(FOLDER.parent/"tests"))
    from review_checks import probe
    faults=probe(data,audit)
    if not all(z["caught"] for z in faults.values()):raise ValueError("Review regression",faults)
    from mutate import probes
    adversarial=probes(audit,data)
    if any(not ok for ok,_,_ in adversarial.values()):raise ValueError("Undetected mutations",[name for name,(ok,_,_) in adversarial.items() if not ok])
    totals=Counter("FAIL" if errors else "REVIEW" if flags else "PASS" for *_,errors,flags in data)
    pool=Counter(reason for *_,errors,flags in data for reason in errors+flags)
    money=sum(cash(o["unallocated_budget_usd"]) for r,o,*_ in data)
    budget=sum(cash(r["budget_usd"]) for r,*_ in data)
    lines=["# Independent evaluation","",f"Run \x60{meta['run_id']}\x60 · SHA-256 \x60{meta['output_sha256']}\x60","",
           f"Of {len(data)} plans, {totals['PASS']} passed mechanical checks, {totals['REVIEW']} require interpretive review and {totals['FAIL']} failed. Internal results only. No official labels or score are available.",
           f"Rollout USD {budget-money} of {budget}, unallocated USD {money}. Proposed experiments are excluded.","",
           "An independent scan of the eight databases reconstructs delivery ownership, time-visible reports, latest valid limits, count ratios, projected blocks, assigned arms, quoted fees and room for better allocations. It checks media paths, played timestamps, citations and trace linkage. REVIEW means the mechanical checks passed but interpretation warrants inspection. PASS does not certify prose, creative identity, causal effects or future performance. The evaluator uses recorded clearance scores for alternatives and does not independently rerun vision. Local rate forecasts assume stable performance within the next buy.","",
           "## Review and failure reasons",""]+[f"- {k} ({n})" for k,n in pool.items()]
    lines+=["","## Checks by objective","","Review reasons can overlap. Each case has one verdict below.","",
            "|Objective|Pass|Review|Fail|","|---|---:|---:|---:|"]
    for objective in sorted({r["objective"] for r,*_ in data}):
        group=Counter("FAIL" if e else "REVIEW" if f else "PASS" for r,o,t,e,f in data if r["objective"]==objective)
        lines.append(f"|{objective}|{group['PASS']}|{group['REVIEW']}|{group['FAIL']}|")
    lines+=["","## Worked examples","",f"Sample run \x60{sample['run_id']}\x60. Compared by placement and case, ignoring ordering and prose. A different valid optimum requires review. Counts are matches out of 37 cases except where marked.",""]+[f"- {k.replace('_',' ')} · {n}" for k,n in counts.items()]
    lines+=["","Extra metrics include excluded scopes to explain eligibility. Extra creative entries answer copy questions. Reference overlap is descriptive. Missing or alternative source IDs do not by themselves invalidate equivalent evidence. Creative coverage checks presence and source linkage, not semantic equivalence.",""]+["- "+v for v in differences]
    lines+=["","## Sample meaning and evidence checks","",
            f"Evaluation-only checks in \x60evaluation/semantic.py\x60 flagged {gaps} of {len(dev)} sample plans. They compare structured allocations, guard direction, thresholds, cutoff evidence, conditional arithmetic, creative grounding, experiment design and test costs. Rounding tolerance is half a cent or half of the last displayed percentage point digit. These rules can miss paraphrases or coordinated errors. A different test base requires judgment.",
            "","|Sample|Findings or supported alternative|","|---|---|"]
    for cid,result in meaning.items():
        detail=[group+" – "+", ".join(findings) for group,findings in result["issues"].items()]+result["alternatives"]
        lines.append(f"|{cid}|"+(" / ".join(detail) or "No flagged discrepancy")+"|")
    lines+=["",
            "","## Corrective run","","The first scored audit raised six failures. Two pending net values lost their status during arithmetic. Three multi-delivery variants recorded one media lookup for the whole group. One proposed experiment had enough calendar days but too few eligible subjects for a settled result. The fixes preserve pending values, inspect each assigned delivery window and test total roster capacity separately from daily throughput. The table below uses the regenerated files.","",
            "## Fault injection on isolated copies",""]+[f"- {name} · {v['case']} · "+("detected" if v["detected"] else "MISSED")+" · "+", ".join(v["violations"]) for name,v in corrupt.items()]
    lines+=["","## Development findings","","A newer operational export could displace the signed reconciliation. The selector now filters measurement definitions first. A generic frame similarity maximum confused a chat prompt with a populated calendar and a running caption with a side profile. Panel coverage and caption OCR now complement the visual model. A negated product in the second sentence could reverse clearance, so the parser uses the first binding cue. The assigned comparison initially failed on absent locale, now explicitly marked unspecified. Visual interpretation and potential changes in marginal response remain the largest review risks.","",
            "## Case verdicts","","Line numbers point into \x60traces/cases.jsonl\x60. Each line contains tool inputs, candidate arithmetic, exclusions and comparison results.","",
            "|Case|Verdict|Reason and evidence|Trace line|","|---|---|---|---:|"]
    for i,(r,p,t,err,flags) in enumerate(data,1):
        status="FAIL" if err else "REVIEW" if flags else "PASS"
        reason=", ".join(err or flags) or "Verified eligibility, objective, rates, budget and sources"
        reason+=". "+(" / ".join(x["ad_variant_id"]+" "+x["scope"]["scope_id"]+" $"+str(x["allocation_usd"]) for x in p["allocations_json"]) or "Hold")+". "+t["candidates"][0]["delivery"][0]
        lines.append(f"|{r['case_id']}|{status}|{reason}|{i}|")
    lines.extend(["","## Additional fault injections",""]+[f"- {name} rejected in {v['case']} by "+", ".join(v["errors"]) for name,v in faults.items()])
    lines.extend(["","## Reliability review","",
        f"The independent evaluator rejected {sum(v[0] for v in adversarial.values())} of {len(adversarial)} additional mutations. These edits target parsed plan and trace objects, bypassing file hashes. Every corresponding unmodified control had to pass first. A detected mutation means at least one audit violation. Some probes exercise related failure modes.","",
        "|Mutation|Control|Violation|","|---|---|---|"]+
        [f"|{name}|{cid}|{', '.join(errors)}|" for name,(_,cid,errors) in adversarial.items()])
    atomic(FOLDER/"evaluation.md","\n".join(lines)+"\n")
    usage_report(meta,len(data))
    print(totals,pool,counts,"mutations",sum(c["detected"] for c in corrupt.values()),"spend",budget-money,"held",money)
    print("failures",[(r["case_id"],errors) for r,_,_,errors,_ in data if errors][:10])
    if gaps or totals["FAIL"] or counts["internally_consistent"]!=len(dev) or not all(v["detected"] for v in corrupt.values()):raise SystemExit(1)

if __name__=="__main__":report()
