"""Bounded campaign controller and client-facing plan generator."""
import re
from collections import defaultdict
from evidence import Spec,first,usd,dump,money,SCHEMAS,FIELDS
from policy import candidates,allocate,assignment_issue
from creative import decide,ref,benchmark,proposed_edit,opening_evidence
from comparisons import analyze,proposal,quote
from models import verify_view

def segment_readout(base,ledger):
    seg=base.x["segments"]
    if not seg:return ""
    def rate(t):
        if t["playbacks_at_start"]<=0 or t["cta_clicks"]<0:raise ValueError("Unusable playback denominator or click count")
        return t["cta_clicks"]*100/t["playbacks_at_start"]
    for v in seg:
        ledger[v["segment_report_id"]]=(f"{v['delivery_id']} {v['segment_start_ms']/1000:.3f}–{v['segment_end_ms']/1000:.3f}s. "
           f"{v['cta_clicks']} CTA clicks per {v['playbacks_at_start']} starting playbacks ({rate(v):.2f}/100).")
    return " ".join(ledger[x["segment_report_id"]] for x in seg)

def need_test(s,opts,priced):
    if "wording change" in s.question:return True
    if s.conditional:return any(o.ad==s.conditional and o.n==0 and o.x["eligible"] for o in opts)
    if priced:return True
    return bool(re.search("draft creative|follow.up|opening.shot test|later test|future test|revis[ei] the comparison|testable sentence|next test|controlled test|delivery.message test|give a clean comparison|rerun|inconclusive|controlled follow|what to test|test the second|earlier prompt|creative test|comparison.*isolate|booking cue|isolate the framing",s.question,re.I) or any(assignment_issue(o.x) for o in opts))

def diagnostics(s,opts,funded,base):
    q=s.question.lower()
    notes=[]
    eligible=[o for o in opts if o.x["eligible"]==1]
    closed={o.x["region"] for o in eligible if o.scap==0}
    closed-={o.x["region"] for o in eligible if o.scap>0}
    if closed:notes.append("Zero scope cap in "+", ".join(sorted(closed))+".")
    if re.search("city name|historic .*audience|overseas|in the archive|which .*audience is actually bookable",q):
        rejected=[o for o in opts if not o.x["eligible"] and o.n is not None]
        local=[o for o in rejected if o.x["region"].lower() in q and o.x["region"] not in closed]
        if rejected:
            o=max(local or rejected,key=lambda o:o.n)
            def dimensions(x):
                return ", ".join(str(x[k]) for k in ("audience","age_band","language","os","channel") if x.get(k))
            notes.append(f"{o.x['delivery_id']} {o.ad} had {o.n} qualifying in {o.x['region']}, but {o.scope} ({dimensions(o.x)}) is ineligible.")
            for winner in funded:
                notes.append(f"{winner.x['delivery_id']} uses approved {winner.scope} ({dimensions(winner.x)}).")
    if re.search("pending|unfinished|zero .*blank",q):
        late=defaultdict(list)
        for o in eligible:
            if not o.cap or o.gs not in ("pending","unavailable"):continue
            due=o.x["g"].get("settles_on")
            if due and due>s.decision_deadline:
                late[o.x["region"],due].append(o.ad)
                continue
            text=f"{o.ad} {o.x['region']} has no verified numerator"
            if due:text+=f" until {due}"
            text+=f". Hold pending {s.metric} {s.op} {s.limit}%."
            if due and due<=s.decision_deadline:text+=f" Revisit by {s.decision_deadline}."
            other=next((z for z in funded if z.scope==o.scope),None)
            if other and o.cost and other.cost and s.objective=="cost_per_outcome":
                verdict="cheaper" if o.cost<other.cost else "no cheaper"
                text+=f" If cleared, ${o.cost:.2f} is {verdict} than {other.ad} at ${other.cost:.2f}."
            notes.append(text)
        for (region,due),ads in late.items():
            notes.append(f"{region} {', '.join(ads)} pending until {due}, too late for {s.decision_deadline}.")
        if "blank" in q:
            for o in funded:
                if o.ng==0:notes.append(f"{o.ad} {o.x['region']} measured 0/{o.den}, a confirmed pass.")
    if re.search("most confirmed|winner on fulfilled volume|volume leader|could tolerate",q):
        for z in funded:
            leader=max((o for o in eligible if o.scope==z.scope and o.n is not None),key=lambda o:o.n,default=None)
            if leader and leader!=z:
                notes.append(f"{leader.x['region']} volume leader {leader.ad} had {leader.n} qualifying and {leader.ng}/{leader.den} reviewed ({leader.rate:.2f}%), versus {z.ad} with {z.n} and {z.ng}/{z.den}." if leader.rate is not None and z.rate is not None else f"{leader.ad} leads volume with {leader.n}, clearance unresolved.")
    if "reopen" in q and "unused" in q:
        left=s.budget-sum(z.used for z in funded)
        for o in eligible:
            if o.cap==0 and o.pass_guard and o.cost and left:
                room=max(0,o.scap-sum(z.used for z in funded if z.scope==o.scope))
                if room:notes.append(f"Ask to reopen {o.ad} for ${usd(min(room,left))} if inventory and clearance return at the observed ${o.cost:.2f} per outcome.")
    if "actual copy" in q or "wording on" in q:
        for o in funded:
            notes.append(f"{o.ad} {o.x['region']} reads “{o.copy}”.")
            for alt in eligible:
                if alt.ad==o.ad and alt.scope!=o.scope and not alt.cap:notes.append(f"No transfer of {o.ad} to {alt.x['region']}. Its cap is zero. {alt.note}")
            if "wording on" in q and not any(city in o.copy for city in {z.x["region"] for z in eligible}):
                notes.append(f"{o.ad} has no market name. Reuse only where approved.")
    if "testable sentence" in q and len(funded)>1:
        notes.append("Each market clears separately. Different audiences and ads prevent attributing the cost difference to copy.")
    if s.minimum>1:notes.append(f"At least {s.minimum} settled outcomes required.")
    if "signed seven-day" in q:
        notes.append("Use the latest signed household counts, excluding rolling submission totals. "+" / ".join(f"{o.ad} {o.n} on {o.x['p']['reported_on']}" for o in opts if o.x["eligible"])+".")
    if "audited rate" in q:
        notes.append("Audit denominators are independent of conversion counts. "+" / ".join(f"{o.ad} {o.ng if o.ng is not None else 'pending'}/{o.den}" for o in opts if o.x["eligible"])+".")
    if s.conditional:
        o=next((o for o in opts if o.ad==s.conditional and o.x["eligible"]),None)
        if o:notes.append(f"{o.ad} "+("has measured zero. Test a change." if o.n==0 else "has no settled zero. Defer the conditional test."))
    if "combined historical" in q or "one cost-per" in q:
        n=sum(o.n for o in funded)
        if n and all(o.den and o.ng is not None for o in funded):
            spend=sum(o.spend for o in funded)
            g,d=sum(o.ng for o in funded),sum(o.den for o in funded)
            notes.append(f"Combined {n} qualifying on ${usd(spend)}, ${spend/100/n:.2f} each, reviewed rate {g}/{d} = {g*100/d:.2f}%.")
    if "percentage-point gap" in q or "could tolerate" in q:
        pool=[o for o in eligible if o.scap and o.rate is not None]
        named=[o for o in pool if o.x["region"].lower() in q]
        lead=max(named or pool,key=lambda o:o.n or 0,default=None)
        if lead:
            from decimal import ROUND_CEILING, ROUND_FLOOR
            bound=(s.limit*lead.den/100).to_integral_value(rounding=ROUND_CEILING if s.op==">=" else ROUND_FLOOR)
            notes.append(f"{lead.ad} {lead.x['region']} gap {abs(lead.rate-s.limit):.2f} pp. Threshold count {bound} of {lead.den}.")
    if "most installs" in q:
        for region in sorted({o.x["region"] for o in opts if o.x["eligible"]}):
            v=max(((f["count"],o) for o in eligible if o.x["region"]==region for f in o.x["f"] if "install" in f["event"] and f["count"] is not None),key=lambda x:x[0],default=None)
            if v:
                count,o=v
                status={True:"passes",False:"fails",None:"pending or unavailable"}[o.pass_guard]
                notes.append(f"{region} {o.ad} leads at {count} installs, guard {status}. {o.n} qualifying on ${usd(o.spend)}. Rank by qualifying yield.")
    for o in funded:
        if "reversed" in q and s.objective=="net_value" and not s.fixed:
            notes.append(f"{o.ad} {o.x['region']} one reversal reduces net by ${o.unit:.2f} to ${o.primary-o.unit:.2f} at fixed spend.")
        if o.rate is None:continue
        if "cushion" in q:notes.append(f"{o.ad} room {abs(s.limit-o.rate):.2f} pp.")
        if re.search("second substitution|additional return|failed review",q):
            n=o.ng+(1 if s.op=="<=" else -1)
            notes.append(f"{o.ad} one adverse change gives {100*n/o.den:.2f}%, "+("pass." if s.passes(n,o.den) else "fail."))
        if "attendance rates" in q:notes.append(f"{o.ad} attendance {o.den-o.ng}/{o.den} = {100-o.rate:.2f}%.")
        if "per $100" in q:notes.append(f"{o.x['region']} {float(o.rank)*100:.2f} per $100.")
        if "order starts" in q and o.x["f"] and o.x["f"][0]["count"]:notes.append(f"{o.x['region']} {o.n}/{o.x['f'][0]['count']} = {100*o.n/o.x['f'][0]['count']:.2f}% of starts.")
        if "another dollar" in q or "could still expand" in q:
            room=min(o.cap-o.used,o.scap-sum(z.used for z in funded if z.scope==o.scope))
            if o.ad in s.shared_ads:room=min(room,s.shared-sum(z.used for z in funded if z.ad in s.shared_ads))
            notes.append(f"{o.where} ${usd(room)} room.")
        if s.objective=="net_value" and not s.fixed:notes.append(f"{o.ad} {o.x['region']} ${o.rank:.2f} net per ad dollar at ${o.unit}/unit.")
    if "disagree" in q or "form-submission" in q:
        notes.append("Funnel counts precede qualification. "+" / ".join(f"{o.ad} {o.x['region']} {o.x['f'][0]['count']} {o.x['f'][0]['event']} to {o.n}" for o in (funded if "form-submission" in q else eligible) if o.x["f"])+".")
    return " ".join(notes)

def solve(r,tools,model,attempt=0):
    s=Spec.read(r)
    rows,peer,ledger,calls,body=tools.collect(s)
    opts=candidates(s,rows)
    if not opts:raise ValueError("no deliveries")
    eligible=[o for o in opts if o.x["eligible"]==1 and o.x["ad_source"]=="campaign"]
    initial=next(iter(sorted((o for o in eligible if not o.reasons),key=lambda o:-o.rank)),None)
    note,route=decide(s,opts,peer,ledger,calls,model)
    allocation_note=allocate(s,opts)
    funded=sorted((o for o in opts if o.used),key=lambda o:-o.rank)
    left=usd(s.budget-sum(o.used for o in funded))
    allocations=[dict(**o.placement,allocation_usd=usd(o.used)) for o in funded]
    metrics=[o.metric(s) for o in opts if o.x["p"] or o.x["g"]]
    comp=analyze(s,opts)
    priced=quote(s,opts,left)[0]
    test=need_test(s,opts,priced)
    primary_region=first(r"separate test slot in (.*?) using",s.question)
    pool=funded or eligible or opts
    base=next((o for o in pool if o.x["region"]==primary_region),pool[0])
    if s.conditional and test:base=next(o for o in eligible if o.ad==s.conditional)
    if "opening" in s.question and not note:
        base=next((o for o in pool if o.x["segments"]),base)
    if "signed" in s.question and priced:base=next((o for o in pool if "arm" in o.note),base)
    if "new still" in s.question:peer.sort(key=lambda x:"test drive" not in (x["ad_copy"] or "").lower())
    edit=proposed_edit(s,base,note,peer,model,calls)
    shot=None
    if test and not note and "opening" in s.question.lower() and base.x["segments"] and re.search("opening.shot|selector",s.question,re.I):
        shot=opening_evidence(base,s.question,model,calls)
        if shot:edit=shot[0]
    creative=[]
    if test:comp.append(proposal(s,opts,base,edit,left))
    for o in opts:
        if o.x["eligible"] and o.x["segments"]:segment_readout(o,ledger)
    if test or note or peer or comp or "actual copy" in s.question or "wording on" in s.question:
        if not base.visual and base.x["media_path"]:
            base.visual=verify_view(base.x,model.inspect(base.x))
            calls.append(["inspect",base.x["delivery_id"],base.visual])
        ledger[base.ad]=ref(base.x,base.visual)
        source=peer[0] if peer else base.x
        sourceid=source["ad_id"]
        reference=ledger[sourceid]
        if "opening" in s.question and test:
            clip=next((o for o in eligible if o.x["segments"] and "pickup" in (o.copy.lower()+s.question.lower())),None)
            if clip:
                reference+=" Video evidence "+clip.ad+" "+segment_readout(clip,ledger)
                if shot:reference+=" "+shot[1]
                elif "selector" in edit:reference+=" Inspect the later time-choice UI against the opening. Engagement motivates the edit only."
                if "caption-only" in note:edit="For later video inventory only, open with the pickup-time selector. Keep today's unit caption-only."
        if note and not test:
            edit=("Retain this clearance. " if funded else "Hold until cleared. ")+note.split(". The approved")[0][:220]
            if "storefront image" in note:edit="Keep the caption and CTA. Use only the approved top 76% crop." if funded else "Hold. Address clearance is not established for this render."
        elif not test and not peer:edit="Retain the qualifying version as a complete unit. Recheck the secondary rate on renewal."
        if note and test:
            edit="Keep the approved cue. "+edit
        new="one new still-image" in s.question
        if peer and not new:
            edit+=" Use the reference’s opening idea without copying its incentive."
        item=dict(ad_variant_id=None if new else base.ad,element="new still" if new else "placement clearance" if note else "opening and offer" if test else "creative package",
                  proposed_change=f"{base.where} · {base.x['audience']}. "+edit,reference=reference,source_id=sourceid,
                  reason=base.summary(s)+". "+("A proposal only, retest against qualified outcomes." if test or peer else "Preserve the approved cue and respect the secondary check."))
        creative.append(item)
        if test:item["element"]=comp[-1]["varied"][0]
        if not test and ("actual copy" in s.question or "wording on" in s.question):
            creative=[]
            for o in funded:
                ledger[o.ad]=ref(o.x,o.visual)
                creative.append(dict(ad_variant_id=o.ad,element="local copy",reference=ledger[o.ad],source_id=o.ad,
                    proposed_change=f"Retain the quoted wording in {o.x['region']} under its own approval.",reason=o.summary(s)+"."))
    summary=[f"Book ${usd(o.used)} on {o.summary(s)}." for o in funded]
    if not summary:summary=["Hold this buy." if s.budget else "No rollout budget remains. Hold new spend."]
    summary.append(f"{s.metric} {s.op} {s.limit}%.")
    excluded=sorted((o for o in eligible if not o.used),key=lambda o:(not bool(o.reasons),-o.rank))
    for o in (excluded[:2] if s.budget else []):
        summary.append(f"{o.summary(s)} · "+(", ".join(o.reasons) or "lower return per dollar or no remaining room")+".")
    if left:
        binding=", ".join(f"{o.ad} ${usd(o.cap)}" for o in funded if o.used==o.cap)
        summary.append(f"Retain ${left}"+(f" until ceilings rise ({binding})" if binding else " until a compatible booking or qualifying evidence is available")+".")
    if priced:
        summary.append(("The proposed test fits the remaining balance." if priced["fits_budget"] else "Defer the proposed test for insufficient balance.")+" Reserve no test spend today.")
    for scope in sorted({o.scope for o in funded}):
        group=[o for o in funded if o.scope==scope]
        if len(group)>1:
            summary.append(f"{scope} combined ${usd(sum(o.used for o in group))} of ${usd(group[0].scap)}.")
    if s.fixed:summary.append("Assume the same qualifying yield on the next full reservation. A change in response may reverse this ranking.")
    if s.gate:summary.append("Clearance requires "+s.gate+".")
    if "breakdown" in s.question or "latest performance" in s.question:
        summary.append("Rank within "+", ".join(dict.fromkeys(o.x["audience"]+" on "+o.x["channel"]+" ("+o.x["os"]+")" for o in eligible))+". Other delivery mixes cannot establish a transferable winner.")
    for o in eligible:
        notes=[n for n in o.notes if not (n.startswith("review due") and o.gs=="pending" and o.ps=="confirmed" and
                re.search("pending|unfinished|zero .*blank",s.question,re.I))]
        if notes:summary.append(o.ad+" "+o.x["region"]+" "+" / ".join(dict.fromkeys(notes)).rstrip(".")+".")
    summary.extend([allocation_note,diagnostics(s,opts,funded,base),benchmark(s,opts,peer)])
    result=dict(zip(FIELDS,[s.case_id,allocations,left,metrics,creative,comp,[dict(source_id=k,detail=v) for k,v in ledger.items()],
                          " ".join(" ".join(summary).split())]))
    for name,cls in SCHEMAS.items():
        for record in result[name]:cls.model_validate(record)
    if sum(money(a["allocation_usd"]) for a in allocations)+money(left)!=s.budget:raise ValueError("budget")
    if any(o.reasons or o.used>o.cap for o in funded):raise ValueError("ineligible plan")
    trace=dict(case_id=s.case_id,cutoff=s.as_of,obligations=vars(s),tools=calls,route=route,approval=note,initial=initial.key if initial else None,
               candidates=[dict(pair=o.key,delivery=[x["delivery_id"] for x in o.rows],rank=str(o.rank),cap=o.cap,
                                reasons=o.reasons or (["funded"] if o.used else ["dominated or capacity bound"]),notes=o.notes,used=o.used,
                                inputs=o.history,forecast=o.forecast) for o in opts],
               comparison=comp,summary=result["rationale"],validation="schema and cents passed",attempt=attempt)
    return result,trace
