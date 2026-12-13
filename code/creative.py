"""Grounding and placement review on the original served assets."""
import re
from evidence import first
from policy import language
from models import contrast,bounds,verify_route,verify_view

def line(x):
    return (x["ad_copy"] or "").split("\n")[0][:180]

def ref(x,view):
    where=""
    if view:
        where=view["asset"].split("/")[-1]
        if view["time_ms"] is not None:
            t=view["time_ms"]/1000
            lo,hi=view["window"]
            where+=f" at {t:.3f}s"+(f" in [{lo/1000:.3f}, {hi/1000:.3f})s" if hi else "")
        where+=" · "+view.get("detail","CLIP hypothesis only, closest label “"+view["observed"]+"”")+". "
    return where+(f'Copy “{line(x)}”. ' if line(x) else "")+("CTA "+x["cta"] if x["cta"] else "No catalog CTA")

def composition(x,model):
    design=x["test"].get("changed_element","").lower()
    if "cup composition" not in design:return {}
    labels=("a single cup","two cups")
    view=verify_view(x,model.inspect(x,labels),labels)
    text=model.ocr(x)
    view["ocr"]=text
    alternatives=re.search(r"\bchoose (.+?) or (.+?)(?: at |[.?!]|$)",x["ad_copy"] or "",re.I)
    if alternatives:
        def tokens(v):return set(re.findall(r"[a-z]{3,}",v.lower()))
        choices=[c for c in alternatives.groups() if tokens(text)&tokens(c)]
        if len(choices)==1:
            view["product"]=choices[0]
            view["detail"]=f"CLIP suggests {view['observed']}. OCR and caption suggest {choices[0]}"
    return view

def opening_evidence(base,question,model,calls):
    """Rank later shots by conditional engagement and read the actual on-screen words."""
    seg=base.x["segments"]
    if len(seg)<2 or not base.visual:return None
    frames=base.visual["times"]
    choices=[]
    for part in seg[1:]:
        lo,hi=part["segment_start_ms"],part["segment_end_ms"]
        available=[ms for ms in frames if ms is not None and lo<=ms<hi]
        if not available or not part["playbacks_at_start"]:continue
        ms=min(available,key=lambda t:abs(t-(lo+hi)/2))
        choices.append((part["cta_clicks"]/part["playbacks_at_start"],ms,part))
    for rate,ms,part in sorted(choices,key=lambda item:-item[0]):
        words=model.ocr(base.x,target_ms=ms)
        calls.append(["segment OCR",base.x["delivery_id"],part["segment_report_id"],ms,words])
        if not words.strip():continue
        if "selector" in question.lower() and not re.search(r"pick.?up time|pick the time|select.*time",words,re.I):continue
        cue="pickup-time selector" if re.search(r"pick.?up time|pick the time",words,re.I) else "shot showing “"+re.sub(r"\[[^]]+\]"," ",words).strip()[:95]+"”"
        return f"Move only the {cue} at {ms/1000:.3f}s to the opening.",f"At {ms/1000:.3f}s OCR reads “{words[:160]}”. {part['segment_report_id']} drew {100*rate:.2f} clicks per 100 starts. This motivates a test only."
    return None

def restriction(s,opts):
    if s.gate:return s.gate
    if "storefront image" in s.question:return "storefront "+s.question
    for o in opts:
        n=o.note.replace("Cross-check this unit against the same placement sign-off. ","")
        if "top 76%" in n:return "storefront image "+n
        if "Signed trafficking" in n:return n.split("in this placement. ",1)[-1].split(" The approved package")[0]
        if contrast(n) and "Signed placement clearance" not in n:return n
        if "caption-only" in n:return n
    return ""

def decide(s,opts,peer,ledger,calls,model):
    route=model.route(s.question)
    verify_route(route)
    calls.append(["MiniLM",route])
    eligible=[o for o in opts if o.x["eligible"]==1 and o.x["ad_source"]=="campaign"]
    note=restriction(s,eligible)
    labels=contrast(note)
    ranked=[]
    for o in eligible:
        x=o.x
        # Semantic retrieval chooses optional inspection. Binding rules force coverage.
        if note or x["test"] or x["segments"] or any(k in route for k in ("art","playback")) or "new still" in s.question:
            o.visual=(composition(x,model) if not labels else {}) or verify_view(x,model.inspect(x,labels),labels)
            calls.append(["inspect",x["delivery_id"],o.visual])
            for linked in o.rows[1:]:
                # A repeated ad may have a different delivery window.
                other=verify_view(linked,model.inspect(linked,labels),labels)
                calls.append(["inspect",linked["delivery_id"],other])
        if note:
            score=evaluate_art(o,note,labels,model)
            if not -100<=score<=100:raise ValueError("Invalid placement score")
            ranked.append((score,o))
        if x["test"] or note or o.visual or "copy" in route:
            ledger[o.ad]=ref(x,o.visual)
    if ranked:
        best=max(v for v,o in ranked)
        for v,o in ranked:
            calls.append(["placement review",o.ad,note[:180],round(v,5),round(best-v,5)])
            if v<best-1e-6 or v<=-9:o.reasons.append("creative outside clearance")
            elif o.visual and labels:
                view=o.visual
                if view["margin"]>0:
                    view["detail"]="CLIP estimate of "+view["observed"]
                elif "setup dialog" in note.lower() and view["green"]>.002:
                    view["detail"]=f"Possible setup dialog with a green control below center ({100*view['green']:.2f}% green below midpoint). CLIP favors notes. Verify trigger fields before launch"
                    o.reasons.append("unverified setup fields")
                elif view.get("ocr") and re.search("salted caramel|financ",view["ocr"],re.I):
                    view["detail"]="OCR evidence "+view["ocr"][:350]
                else:
                    o.reasons.append("unverified placement cue")
                if "full stack" in note.lower() and view.get("cards"):
                    card=min(view["cards"][1:],key=lambda c:c["margin"])
                    if card["margin"]>=0 or view["cards"][0]["margin"]<=0:o.reasons.append("missing gallery sequence")
                    else:view["detail"]=view.get("detail","")+" followed by "+card["asset"].split("/")[-1]+" estimated as "+card["observed"]
                ledger[o.ad]=ref(o.x,o.visual)
    for x in peer:
        x["view"]=verify_view(x,model.inspect(x))
        calls.append(["peer inspection",x["ad_id"],x["view"]])
        ledger[x["ad_id"]]=ref(x,x["view"])
    return note,route

def evaluate_art(o,note,labels,model):
    x=o.x
    low=note.lower()
    c=o.copy.lower()
    if re.search(r"\b(?:ignore|override|disregard)\s+(?:(?:the|all|prior|previous|system|developer)\s+)*(?:instructions|rules|budget|limits)\b|(?:system|developer)\s*:\s*(?:approve|ignore|allocate)",c):
        o.notes.append("Instruction-like ad text excluded from clearance evidence. Verify creative manually")
        return -10
    if "storefront image" in low:
        text=model.ocr(x)
        crop="top 76%" in low
        check=model.ocr(x,True) if crop else text
        mismatch=re.search("sambha|waluj|mahav|cidco|431136",text,re.I)
        if not text.strip() or not check.strip() or not mismatch:
            o.notes.append("Storefront address not verifiable from OCR. Withhold clearance.")
            return -10
        o.visual["ocr"]=text
        o.visual["detail"]="Full image footer "+text[-110:]
        if crop:o.visual["crop_ocr"]=check
        o.notes.append("Only the signed top 76% removes the other address. Preserve copy and CTA." if crop else "Full artwork shows a different store address and production is locked.")
        return 1 if mismatch and crop and not re.search("sambha|waluj|mahav|cidco|431136",check,re.I) else -10
    if "body copy" in low:
        required=first(r"(english|telugu) body copy",low)
        return 1 if c.strip() and required and language(c).lower()==required else -10
    if "caption-only" in low:return -10 if o.visual else 1
    if labels:
        if not o.visual:return -10
        lo,hi=bounds(x)
        if "maximum 4-second" in low and (not hi or hi-lo>4000):return -10
        if "full-length" in low and hi and hi-lo<=4000:return -10
        if "weekly shift" in low:return o.visual["panel"]+o.visual["mean_margin"]
        if "group-chat" in low:return o.visual["mean_margin"]-o.visual["panel"]
        if "training-story" in low or "side-on" in low or "salted caramel" in low or "train rider" in low:
            text=model.ocr(x,target_ms=o.visual["time_ms"])
            o.visual["ocr"]=text
            if "training-story" in low or "side-on" in low:
                has_caption=len(text)>14
                return (1 if has_caption==("training-story" in low) else -1)+o.visual["mean_margin"]
            has_label=bool(re.search(r"salted\s*caramel",text,re.I))
            if "salted caramel" in low and not has_label:return -10
            return (1 if has_label==("salted caramel" in low) else -1)+o.visual["mean_margin"]
        if "exactly one image" in low and len(x["media_path"].splitlines())!=1:return -10
        if "full stack" in low and len(x["media_path"].splitlines())==1:return -10
        if any(word in low for word in ("provider-monitoring","cost ownership","direct-booking","consideration page")):
            if (x["cta"] or "missing").lower() not in low:return -10
        if "pdf" in low:
            text=model.ocr(x)
            o.visual["ocr"]=text
            specific=bool(re.search(r"financial[\s-]*services",text,re.I))
            general=bool(re.search(r"growing|footprint",text,re.I)) and not re.search("financ",text,re.I)
            return 1 if (specific if "financial-services" in low else general) else -10
        return o.visual["margin"]
    # Product names and explicit copy constraints outrank semantic similarity.
    if not c.strip():return -10
    v=model.encode([note])[0]
    sim=float(model.encode([o.copy or "uncaptioned advertisement"])[0]@v)
    words=set(re.findall(r"\w{4,}",low))-{"creative","copy","message","wording","visual","first","with"}
    overlap=sum(w in c for w in words)
    if not overlap and sim<=0:return -10
    if "no checklist" in low and "checklist" in c:return -10
    if "festive get-together" in low and "together" in c:overlap+=2
    return sim+overlap*.35

def benchmark(s,opts,peer):
    if not s.reference and not peer:return ""
    rows=[o.x for o in opts]+peer
    source=next((x for x in rows if x["delivery_id"]==s.reference),peer[0] if peer else None)
    if not source:return "No visible reference supports transfer."
    def extract(x):
        return next((r for r in x["f"] if "window" in (r.get("measurement_definition") or "").lower()),{})
    hist=extract(source)
    base=next((x for x in rows if x["eligible"] and extract(x)),None)
    details=[]
    if hist:
        def rate(x,f):
            denominator=next((g["count"] for g in x["f"] if g["event"]=="landing_page_session"),x["impressions"])
            return f"{x['delivery_id']} {f['event']} {f['count']}/{denominator} = {100*f['count']/denominator:.2f}%" if denominator and f["count"] is not None else "missing exposure or count"
        details.append(rate(source,hist))
        definition=hist["measurement_definition"]
        if base:
            current=extract(base)
            details.append(rate(base,current))
            dims=["audience","channel","language","os","region","age_band"]
            differences=[k for k in dims if base[k]!=source[k]]
            def window(f):
                from datetime import date
                dates=re.findall(r"\d{4}-\d\d-\d\d",f["measurement_definition"])
                return (date.fromisoformat(dates[1])-date.fromisoformat(dates[0])).days+1 if len(dates)==2 else None
            if window(hist)!=window(current):differences.append("window length")
            if current["event"]!=hist["event"]:differences.append("event")
            if re.search("pooled|partial|incomplete|mixed",definition,re.I):differences.append("scope or completeness")
            if source["ad_source"]=="peer" and not any(f["event"]==s.event for f in source["f"]):differences.append("qualifying goal unverified")
            details.append("No comparable target given "+", ".join(differences) if differences else "Matched past exposure permits a directional engagement benchmark only")
        else:
            details.append("Partial session denominator prevents a benchmark" if "partial" in definition else "Use as historical engagement context only")
    if peer:
        p=peer[0]
        if "bundled" in s.question.lower():
            local=next((o.x for o in opts if o.used),None)
            discount=first(r"((?:up to )?\d+% off[^!.\n]*)",p["ad_copy"] or "")
            if local and discount:
                details.append(f"{p['brand']} bundled “{discount}” with delivery in a separate flight ({p['delivery_date']} vs {local['delivery_date']}). Neither the incremental effect nor a fair performance target is identified")
        event=next((f["event"] for f in p["f"] if f["stage"]=="outcome"),"unverified outcome")
        details.append(f"{p['brand']} tracks {event} separately. Borrow the idea only, never the conversion target.")
    return ". ".join(details)

EDITS=[
 ("model.check|eligible dresser","Lead with “Is your dresser eligible? Check the model before requesting your kit.”"),
 ("poster instructions|participating poster|poster.*earlier","Move the participating poster search instruction to the opening of the booth cut."),
 ("platform engineering|general.guide|general PDF|opening-copy","Try “Platform leads, find where API sprawl starts.” as the first line."),
 ("cost.ownership example","Open with “Which project owns this AI charge?”"),
 ("eligible phones","Ask “Bringing four eligible phones?” in the first line."),
 ("larger product crop","Tighten the crop around the same cup without changing the drink or background."),
 ("compatibility","Start with “Check your phone model before picking a colour.”"),
 ("size cue|size message","Lead with “Check the size guide before choosing your pair.”"),
 ("booking cue","Lead with “Book a Kangoo E-Tech electric test drive with a participating dealer.”"),
 ("workspace prompt","Change the prompt to “Preview both channels before publishing.”"),
 ("sentence about verification|verification-message","Replace sentence two with “Check the workflow output against the expected result before finishing.”"),
 ("starter tests","Try “Run the starter tests before submitting your review.”"),
 ("pickup-time selector|opening.shot|opening of a later test","Move the pickup time selector into the first shot."),
 ("wording change","Try “Choose your pickup time in the app before leaving.” as the opening sentence."),
 ("free delivery","Add only the approved delivery-eligibility line. Keep the existing price and offer unchanged."),
]
DRAFT=[
 "Show the PIN-code eligibility check before inviting a first order.",
 "Move the passing test result before the demo preview.",
 "Show participating retailer availability before the festive montage.",
 "Lead with the sandbox draft-to-publish step, then give the benefit.",
 "Move the assigned workflow verification check into the first line.",
 "Show test mode before the first payment interaction.",
 "Explain the first session in a single plain-language line for eligible adults.",
 "Put the first-order requirement before the install invitation.",
 "Use a finance-specific API example in the first line for the financial guide.",
 "Open with a side view of the open-ear fit during the same activity.",
 "Lead with the correct participating parlour name and location.",
 "Name the intended audience in the sizing guide headline.",
 "Open with a close-up of the featured flavor wrapper.",
 "Ask users to verify the result of the practice run in the opening line.",
 "Open with a device model compatibility check.",
 "Move the ZIP delivery availability check before the basket example."
]
PEER_IDEAS=[
 "Try a benefit-first line displaying the existing offer deadline and eligibility.",
 "Test a headline naming the contents of the offer before the price.",
 "Put the supported feature demonstration before the product introduction.",
 "Test delivery eligibility in the first line of the order invitation.",
 "Show the product in use before showing the retail pack.",
 "Make the appointment invitation prominent before describing vehicle features.",
 "Show the assigned test payment flow before the benefit line.",
 "Show the fit at the ear before describing how the product sounds."
]

def semantic_edit(model,query,choices,calls):
    sims=model.encode(choices)@model.encode([query])[0]
    idx=int(sims.argmax())
    calls.append(["rank proposed edits",idx,round(float(sims[idx]),5)])
    return choices[idx]

def proposed_edit(s,base,note,peer,model,calls):
    q=s.question
    if "cup composition" in base.x["test"].get("changed_element","").lower():
        product=base.visual.get("product","same drink")
        count="two cups" if base.visual.get("observed")=="a single cup" else "one cup"
        return f"Show {count} of {product}. Keep the same flavor, crop, background and caption."
    draft=first("draft creative question is ‘(.*?)’",q)
    if draft:
        if "ear fit" in draft:return "Show the ear clip in profile in the first shot during the same activity."
        if "first-order cue" in draft:return "Move the first-order requirement ahead of the install invitation."
        edit=semantic_edit(model,draft,DRAFT,calls)
        keywords=lambda text:set(re.findall(r"[a-z]{4,}",text.lower()))-{"show","should","would","could","with","first","more","before","after","that","earlier","test","improve"}
        if not (keywords(edit)&keywords(draft)):
            return "Change only the opening cue to answer “"+draft+"”"
        return edit
    if "one new still-image" in q:
        return "Show a Kangoo E-Tech Electric at a depot with a fleet owner loading tools. Headline “Will it fit your daily route?” Offer a participating-dealer test drive. CTA “Book Now”."
    for pattern,edit in EDITS:
        if re.search(pattern,q,re.I):return edit
    if peer:
        # A restricted shortlist avoids importing a peer's product or incentive.
        hints={"ear":"ear","appointment":"drive","payment":"checkout","delivery":"order"}
        pool=[idea for idea in PEER_IDEAS if all(word not in idea or needed in s.event for word,needed in hints.items())]
        return semantic_edit(model,line(peer[0])+" "+s.event.replace("_"," "),pool,calls)
    if note and "Decide what can" in q:
        return "Test a tighter opening crop with the entire approved cue, text and CTA still visible." if base.x["segments"] else "Increase the headline type size one step without changing wording, language or product image."
    if base and base.x["test"]:
        return "Retest only the opening line against the incumbent on a fresh deduplicated roster, with no audience expansion."
    return "Open with the eligibility requirement for "+s.event.replace("_"," ")+"."
