"""Assignment reconstruction and forward-only experiment costing."""
import re,math
from collections import defaultdict
from datetime import date,datetime,timedelta
from policy import Option,language,assignment_issue
from evidence import first,num,usd,money

def randomized(method):
    if re.search(r"non[- ]?random|not (?:at )?random|no random|self[- ]?selected|without random|wasn't random|not assigned at random",method,re.I):
        return False
    return bool(re.search(r"\bat random\b|\brandomi[sz]ed\b|\brandom assignment\b|\beligibility was established before randomi[sz]ation\b",method,re.I))

def analyze(s,opts):
    tests=defaultdict(lambda:defaultdict(list))
    for o in opts:
        for x in o.rows:
            t=x["test"]
            if t:tests[t["comparison_id"]][t["arm_id"]].append(x)
    findings=[]
    for tid,arms in tests.items():
        if len(arms)!=2:raise ValueError("incomplete comparison "+tid)
        rows=[x for vs in arms.values() for x in vs]
        if len({x["delivery_id"] for x in rows})!=len(rows):raise ValueError("overlap")
        notes=[]
        changed=[]
        fixed=[]
        weak=any(assignment_issue(x) for x in rows)
        for field,label in (("ad_copy","copy"),("cta","CTA"),("media_path","asset"),("region","market"),("country","country"),("language","audience language"),("audience","audience"),("channel","placement"),("platform","platform"),("os","OS"),("device","device"),("age_band","age band"),("delivery_date","dates")):
            vals=list(dict.fromkeys(x.get(field) for x in rows))
            if not any(vals):continue
            if len(vals)>1:
                if field=="ad_copy":
                    langs=[language(v or "") for v in vals]
                    if len(set(langs))>1:label="copy language "+" vs ".join(langs)
                    elif any(v and v.endswith(vals[0] or "*") for v in vals[1:]):label="opening line"
                    else:label="copy or offer wording"
                if field=="cta":label+=" "+" vs ".join(str(v) for v in vals)
                changed.append(label)
            else:fixed.append(label)
        windows={(x["segments"][0]["segment_start_ms"],x["segments"][-1]["segment_end_ms"]) for x in rows if x["segments"]}
        if len(windows)>1:changed.append("played window "+str(sorted(windows))+" ms")
        design=" ".join(dict.fromkeys(x["test"].get("held_fixed","") for x in rows)).lower()
        changes=" ".join(x["test"].get("changed_element","") for x in rows).lower()
        if "cup composition" in changes:
            changed.extend(["cup count","featured flavor"])
            for opt in opts:
                if opt.x["test"].get("comparison_id")==tid and opt.visual.get("detail"):
                    notes.append(opt.ad+" "+opt.visual["detail"]+".")
        if "asset" in changed and any(not x.get("media_path") for x in rows):
            changed.append("media attached versus copy only")
        if "different advertised pdf edition and destination" in changes:
            changed.extend(["PDF edition","destination"])
        if "offer" in design:fixed.append("offer")
        if "destination" in design and "destination" not in changed:fixed.append("destination")
        if not changed:changed.append(rows[-1]["test"]["changed_element"][:160])
        if weak:
            fixed=[v for v in fixed if v!="audience"]
            changed.append("assignment or roster integrity")
        summaries=[]
        for aid in sorted(arms):
            group=arms[aid]
            components=[]
            for x in group:
                components.append(f"{x['delivery_id']} {x['ad_id']} (${x['spend_usd']:g}, {x['p'].get('count') if x['p'].get('count') is not None else 'pending'} qualifying, {x['g'].get('numerator') if x['g'].get('numerator') is not None else 'pending'}/{x['g'].get('denominator')})")
            if weak and len(group)>1:
                detail=[]
                for x in group:
                    result=Option([x]).assess(s)
                    detail.append(x["delivery_id"]+" "+result.summary(s)+" "+{True:"pass",False:"fail",None:"unresolved"}[result.pass_guard])
                notes.append(f"{aid} "+", ".join(components)+" · Separate observations only. "+" / ".join(detail)+". Unique outcomes and arm clearance unresolved.")
                continue
            result=Option(group).assess(s)
            summaries.append(result)
            label="combined" if len(group)>1 else "result"
            total=f"${usd(result.spend)}, {result.n if result.n is not None else 'pending'} outcomes, {result.ng if result.ng is not None else 'pending'}/{result.den}"
            notes.append(f"{aid} "+", ".join(components)+f" · {label} {total} · {result.summary(s)} "+{True:"pass",False:"fail",None:"unresolved"}[result.pass_guard]+".")
        if len({sum(x["spend_usd"] for x in g) for g in arms.values()})==1:fixed.append("arm spend")
        else:changed.append("arm spend")
        if len(summaries)==2 and all(y.n is not None for y in summaries) and not weak:
            a,b=summaries
            if a.spend==b.spend and min(a.n,b.n)>0 and a.n!=b.n:
                hi,lo=sorted((a,b),key=lambda z:-z.n)
                notes.append(f"At equal spend {hi.ad} recorded {hi.n-lo.n} more qualifying outcomes ({100*(hi.n-lo.n)/lo.n:.2f}% more than {lo.ad}).")
            notes.append(f"B−A {b.n-a.n:+d} outcomes"+(f", {float(b.primary-a.primary):+.2f} {s.objective}" if a.primary is not None and b.primary is not None else "")+
                        (f", {float(b.rate-a.rate):+.2f} pp." if a.rate is not None and b.rate is not None else "."))
        notes.append("Audience locale "+", ".join(sorted({x["language"] or "unspecified" for x in rows}))+".")
        for aid in sorted(arms):
            x=arms[aid][0]
            if "copy" not in fixed and x["ad_copy"]:
                notes.append(f'{aid} opens “{x["ad_copy"].splitlines()[0][:110]}”.')
            if x["segments"]:
                notes.append(f'{aid} plays [{x["segments"][0]["segment_start_ms"]},{x["segments"][-1]["segment_end_ms"]}) ms.')
        if weak:
            notes.append(rows[0]["test"]["assignment_method"]+" Do not pool as unique lift or promote on this result.")
        elif any(r.n is None or r.pass_guard is None for r in summaries):
            notes.append("Hold promotion until the assigned cohorts settle.")
        elif any(r.n<s.minimum for r in summaries):
            notes.append(f"Insufficient evidence for promotion. Each arm requires {s.minimum} qualifying outcomes. No causal attribution.")
        else:
            random=all(randomized(x["test"].get("assignment_method","")) for x in rows)
            isolated=random and {"audience","placement","offer"}.issubset(fixed) and len(changed)==1 and changed[0]!="asset" and "played window" not in changed[0]
            notes.append("Isolated contrast within this sampled audience only." if isolated else "Compare whole packages only. No individual element gets causal credit.")
            if len(arms[sorted(arms)[1]])>1:notes.append(rows[0]["test"]["assignment_method"])
        approved=[o.ad for o in opts if o.used and o.x["test"] and o.x["test"]["comparison_id"]==tid]
        notes.append("Roll out "+", ".join(approved)+" under current clearance." if approved else "No rollout from this trial.")
        findings.append(dict(status="analyzed",comparison_id=tid,arms=sorted(arms),varied=changed,held_fixed=fixed,
                             finding=" ".join(notes).replace("\n"," ")))
    return findings

def quote(s,opts,left):
    q=s.question
    note=" ".join(dict.fromkeys(o.note for o in opts if o.x["eligible"]))
    fees=re.findall(r"one-time \$(\d+(?:\.\d+)?)",q,re.I)
    prices=re.findall(r"\$(\d+(?:\.\d+)?)(?: of media)?(?: |-)(?:for each|per)[ -]arm",q,re.I)
    if len(set(fees))>1 or len(set(prices))>1:raise ValueError("Conflicting experiment prices")
    if re.search("one-time|setup fee",q,re.I) and not fees:raise ValueError("Missing experiment setup amount")
    fee=usd(money(fees[0])) if fees else 0
    price=prices[0] if prices else None
    detail=""
    day=first(r"((?:February|January|December) \d+)",q)
    deadline=datetime.strptime(day+" "+s.as_of[:4],"%B %d %Y").date() if day else None
    options=[]
    if "Both slots attach" in note:
        start=datetime.strptime(first(r"Start ([A-Za-z]+ \d+)",note)+" "+s.as_of[:4],"%B %d %Y").date()
        # Standard lists capacity before daily throughput, accelerated reverses them.
        a=re.search(r"Standard costs \$(\d+) total, needs (\d+) assigned users per arm, has (\d+) available per arm in total, and delivers (\d+)",note)
        b=re.search(r"Accelerated costs \$(\d+) total, needs (\d+) per arm, can deliver (\d+) per arm per day, and has (\d+)",note)
        options=[("standard",int(a[1]),int(a[2]),int(a[3]),int(a[4])),("accelerated",int(b[1]),int(b[2]),int(b[4]),int(b[3]))]
    if "test slot is January" in note:
        start=date.fromisoformat(s.as_of[:4]+"-01-"+first(r"January (\d+)",note))
        a=re.search(r"floor is \$(\d+).*?setup is \$(\d+) once.*?book (\d+).*?with (\d+) available.*?and (\d+) assigned",note)
        fee=int(a[2])
        price=a[1]
        options=[("signed",2*int(price)+fee,*map(int,a.groups()[2:]))]
    if "talent clearance" in note:
        start=date.fromisoformat(first(r"begins ([\d-]+)",note))
        a=re.search(r"Media is \$(\d+) per arm.*?takes (\d+).*?with (\d+) available.*?assign (\d+)",note)
        price=a[1]
        options=[("signed",2*int(price),*map(int,a.groups()[1:]))]
    extra={}
    if options:
        review=first(r"(?:allow|and allow) (\d+|two)(?: more)? days after delivery",note)
        if review is None or deadline is None:raise ValueError("Incomplete experiment schedule")
        if start<date.fromisoformat(s.as_of):raise ValueError("Expired test start")
        review=2 if review=="two" else int(review)
        ranked=[]
        for label,cost,n,cap,daily in options:
            if daily<=0 or n<=0:raise ValueError("Invalid test throughput or size")
            duration=math.ceil(n/daily)
            end=start+timedelta(days=duration+review)
            fits=end<=deadline
            ok=fits and left>=cost and cap>=n
            detail+=f" {label} ${cost} total, {n} needed/{cap} unique available each, {daily}/arm/day in parallel from {start}, {duration} delivery + {review} review days = {end} vs {deadline}. "+("Feasible." if ok else "Defer or extend time or inventory.")
            ranked.append((ok,fits,cap>=n,n,label,cost))
        ok,fits,capacity,n,label,cost=max(ranked)
        detail+=(" Choose "+label+"." if ok else " Neither option is actionable." if len(options)>1 else " Do not launch.")
        extra["fits_deadline"]=fits and capacity
    elif price:
        cost=usd(2*money(price)+money(fee))
    elif fees or re.search(r"price per arm|media per arm|cost per arm|minimum per arm",q,re.I):
        raise ValueError("Missing per-arm price")
    else:return {},""
    if price:detail+=f" Two arms at ${price} plus ${fee} once."
    room=usd(max(0,money(left)-money(fee))//2)
    detail+=f" ${left:g} left, ${room:g} per arm after fees, ${usd(abs(money(left)-money(cost))):g} "+("spare." if left>=cost else "short.")
    return dict(**extra,estimated_cost_usd=cost,available_for_test_usd=left,fits_budget=left>=cost),detail

def proposal(s,opts,base,edit,left):
    extra,detail=quote(s,opts,left)
    q=s.question
    rule="lower cost per" if s.objective=="cost_per_outcome" else "higher net contribution from" if s.objective=="net_value" else "more"
    place=first(r"separate test slot in (.*?) using",q,base.x["region"])
    window=base.x["g"].get("window_days")
    changed="opening copy"
    if re.search("shot|selector|crop|framing|cut|visual|image|close-up|side view|final hold|type size",edit,re.I):changed="visual framing or opening only"
    if "sentence two" in edit:changed="verification sentence"
    controls=[place+" "+base.x["channel"],base.x["audience"],"offer","destination","CTA","delivery dates","equal spend","approved placement cue"]
    controls.append("other copy and media" if changed!="visual framing or opening only" else "copy and remaining footage")
    if "cup composition" in base.x["test"].get("changed_element","").lower():
        changed="cup count"
        controls[-1:]=["flavor of "+base.visual.get("product","the same drink"),"background","caption","crop"]
    if "delivery-eligibility" in edit:
        changed="delivery message"
        controls.append("price")
    if changed=="verification sentence":controls.extend(["opening line","assigned workflow"])
    rule=f"Randomize distinct eligible subjects 1:1 in {place}. Promote B for {rule} {s.event.replace('_',' ')} with {s.metric} {s.op} {s.limit}% after both outcomes and "+(f"{window}-day " if window else "")+"reviews settle. Stop on a breach, keep A if unclear. No test spend today."+detail
    return dict(status="proposed",comparison_id=None,arms=["A • current "+base.ad,"B • "+edit],varied=[changed],held_fixed=controls,decision_rule=rule,**extra)
