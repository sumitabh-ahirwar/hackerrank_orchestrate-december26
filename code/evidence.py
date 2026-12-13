"""Case isolation, point-in-time tools and request interpretation."""
import csv, hashlib, json, re, sqlite3
from dataclasses import dataclass
from pathlib import Path
from decimal import Decimal as D
from datetime import date
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "dataset"
WORK = ROOT / ".work"
FIELDS = (DATA/"output.csv").read_text(encoding="utf8").strip().split(",")
def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",",":"), allow_nan=False, default=str)
def digest(data):
    return hashlib.sha256(data).hexdigest()
def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix+".tmp")
    temp.write_text(data, encoding="utf8", newline="\n")
    temp.replace(path)
def load_requests(sample=False):
    with (DATA/("sample_marketing_requests.csv" if sample else "marketing_requests.csv")).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))
def money(x):
    cents=D(str(x))*100
    if not cents.is_finite() or cents<0 or cents!=cents.to_integral_value():
        raise ValueError("Expected a nonnegative whole-cent amount")
    return int(cents)
def usd(n):
    return n//100 if n%100==0 else n/100
def num(x):
    return None if x is None else round(float(x), 5)
def first(pattern, text, default=None):
    m=re.search(pattern,text,re.I)
    return m.group(1) if m else default

class Record(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True,allow_inf_nan=False)
class Scope(Record):
    scope_id:str
class Placement(Record):
    ad_variant_id:str
    scope:Scope
class Booking(Placement):
    allocation_usd:float=Field(gt=0)
class Measure(Record):
    name:str
    value:float|None
    unit:Literal["count","USD","percent"]
    status:Literal["confirmed","pending","unavailable","partial_window","projected"]
class Guard(Measure):
    operator:Literal["<=",">="]
    limit:float
    meets_limit:bool|None
    numerator:int|None
    denominator:int|None
class Metric(Placement):
    spend_usd:float
    qualifying_outcomes:int|None
    primary:Measure
    secondary:Guard
class Creative(Record):
    ad_variant_id:str|None
    element:str
    proposed_change:str
    reference:str
    reason:str
    source_id:str
class Comparison(Record):
    status:Literal["proposed","analyzed"]
    comparison_id:str|None
    arms:list[str]=Field(min_length=2)
    varied:list[str]=Field(min_length=1)
    held_fixed:list[str]=Field(min_length=1)
    finding:str|None=None
    decision_rule:str|None=None
    estimated_cost_usd:float|None=None
    available_for_test_usd:float|None=None
    fits_budget:bool|None=None
    fits_deadline:bool|None=None
class Citation(Record):
    source_id:str
    detail:str=Field(min_length=1)
SCHEMAS=dict(zip(FIELDS[1:2]+FIELDS[3:7],(Booking,Metric,Creative,Comparison,Citation)))

@dataclass
class Spec:
    case_id:str
    campaign_id:str
    question:str
    as_of:str
    decision_deadline:str
    budget:int
    objective:str
    event:str
    metric:str
    op:str
    limit:D
    unit_value:D|None
    incentive:D
    minimum:int
    shared:int
    shared_ads:list
    fixed:bool
    portfolio:bool
    gate:str
    conditional:str
    reference:str
    @classmethod
    def read(cls,r):
        q=r["question"]
        if not all(r.get(k) for k in ("case_id","campaign_id","question","success_event","secondary_metric")):
            raise ValueError("Missing decision evidence or request field")
        explicit=re.findall(r"\b(?:primary )?objective\s*(?:is|:|=)\s*(cost_per_outcome|net_value|max_confirmed_outcomes)\b",q,re.I)
        for pattern,goal in ((r"\bmaximize (?:net contribution|net value)\b","net_value"),
                             (r"\bminimize (?:the )?cost per (?:qualifying|confirmed)","cost_per_outcome"),
                             (r"\bmaximize (?:the number of )?confirmed outcomes","max_confirmed_outcomes")):
            if re.search(pattern,q,re.I):explicit.append(goal)
        if any(v.lower()!=r["objective"] for v in explicit):raise ValueError("Conflicting request objectives")
        if "subtract the per-order incentive" in q.lower() and not r.get("incentive_cost_usd"):
            raise ValueError("Incentive amount missing")
        for field in ("outcome_value_usd","incentive_cost_usd"):
            if r.get(field):money(r[field])
        if r["secondary_operator"] not in ("<=",">=") or r["objective"] not in ("cost_per_outcome","net_value","max_confirmed_outcomes"):
            raise ValueError("Unsupported goal or guardrail")
        if date.fromisoformat(r["as_of"])>date.fromisoformat(r["decision_deadline"]):
            raise ValueError("Request past deadline")
        if not D(0)<=D(r["secondary_limit_pct"])<=100:raise ValueError("Invalid rate limit")
        b=money(r["budget_usd"])
        caps=[(d,money(v)) for d,v in re.findall(r"shared cap published and effective on ([\d-]+) (?:is|was) \$(\d+(?:\.\d+)?)",q,re.I) if d<=r["as_of"]]
        group=first(r"shared cap covers (.*?) together",q,"")
        if len(set(caps))!=len(dict(caps)):raise ValueError("Conflicting shared caps")
        if len(re.findall("shared cap covers",q,re.I))>1:raise ValueError("Multiple shared groups require reconciliation")
        if "shared cap" in q.lower() and (not caps or len(re.findall(r"ad_\d+",group))<2):
            raise ValueError("Missing active shared terms")
        return cls(r["case_id"],r["campaign_id"],q,r["as_of"],r["decision_deadline"],b,
                   r["objective"],r["success_event"],r["secondary_metric"],r["secondary_operator"],
                   D(r["secondary_limit_pct"]),D(r["outcome_value_usd"]) if r["outcome_value_usd"] else None,D(r["incentive_cost_usd"] or 0),
                   int(first(r"at least (\d+) confirmed outcomes",q,1)),max(caps)[1] if caps else b,
                   re.findall(r"ad_\d+",group),"No partial blocks" in q or "full-budget alternatives" in q,
                   "combined projected" in q,first(r"approval requires .*? to use (.*?)\.",q,""),
                   first(r"test for (ad_\d+) only if",q,""),first(r"Use (delivery_\d+) as the reference",q,""))
    def passes(self,n,d):
        if n is None or not d:return None
        return n*100<=self.limit*d if self.op=="<=" else n*100>=self.limit*d
    def value(self,ad,note):
        terms=[]
        for day,body in re.findall(r"contribution terms published and effective on ([\d-]+) (?:are|were) (.*?)(?:\.(?:\s|$)|$)",self.question,re.I):
            if day<=self.as_of:
                terms.extend((day,D(v)) for v,a in re.findall(r"\$(\d+(?:\.\d+)?) (?:per qualifying unit )?for (ad_\d+)",body) if a==ad)
        if len(set(terms))!=len(dict(terms)):raise ValueError("Conflicting unit values")
        price=max(terms)[1] if terms else first(r"contribution is \$(\d+(?:\.\d+)?) per",note,self.unit_value)
        if price is None:return None
        money(price)
        return D(price)-self.incentive

def latest(rows):
    if not rows:return {}
    order=lambda r:(r.get("effective_on",""),r["reported_on"])
    best=max(rows,key=order)
    if any(order(v)==order(best) and v!=best for v in rows):
        raise ValueError("Conflicting revisions on the same date")
    return best

def visible_counts(rows,day):
    # A schedule may be known while its numeric fields are still provisional.
    result=[]
    for y in rows:
        if y["reported_on"]>day:continue
        if (y.get("settles_on") or "")>day:
            y={**y,("count" if "count" in y else "numerator"):None}
        for key in ("count","numerator","denominator"):
            value=y.get(key)
            if value is not None and (type(value)!=int or value<0):raise ValueError("Invalid report count")
        result.append(y)
    return result

def snapshot(rows,s):
    primary=[x for x in rows if x["stage"]=="outcome" and x["event"]==s.event and x["reported_on"]<=s.as_of
             and not (x["measurement_definition"] or "").lower().startswith("operational dashboard")]
    return latest(visible_counts(primary,s.as_of))

class Tools:
    def __init__(self):
        self.db=sqlite3.connect(":memory:",uri=True)
        self.db.row_factory=sqlite3.Row
        for path in sorted(DATA.glob("*.sqlite")):
            if not re.fullmatch(r"\w+",path.stem): raise ValueError(path)
            self.db.execute("ATTACH ? AS db_"+path.stem,(path.as_uri()+"?mode=ro",))
        self.db.execute("PRAGMA query_only=ON")
        self.briefs={}
        for f in (DATA/"campaign_briefs").glob("*.md"):
            text=f.read_text(encoding="utf8")
            self.briefs[re.search(r"campaign_\d+",text)[0]]=(f.name,text)
    def get(self,sql,*args):
        return [dict(r) for r in self.db.execute(sql,args)]
    def collect(self,s):
        brief,body=self.briefs[s.campaign_id]
        goal=first(r"Primary metric\*\* (.*)",body)
        outcome=first(r"Qualifying outcome\*\* (.*)",body)
        if not goal or not outcome:raise ValueError("Missing campaign brief evidence")
        rows=self.get("""SELECT s.*,d.*,a.* FROM case_scopes s JOIN delivery_report d USING(scope_id)
            JOIN ads a USING(ad_id) WHERE s.case_id=? AND a.campaign_id=? AND d.delivery_date<=?
            ORDER BY d.delivery_id""",s.case_id,s.campaign_id,s.as_of)
        peer=[]
        if s.reference or "peer creative" in s.question or "Ford Pro" in s.question:
            peer=self.get("""SELECT s.*,d.*,a.* FROM case_scopes s JOIN delivery_report d USING(scope_id)
            JOIN ads a USING(ad_id) WHERE s.case_id IS NULL AND a.campaign_id=? AND a.ad_source='peer'
            AND d.delivery_date<=? AND (d.delivery_id=? OR ?='' OR instr(?,a.brand)>0)
            ORDER BY d.delivery_id=? DESC,d.delivery_date DESC,d.delivery_id""",s.campaign_id,s.as_of,s.reference,s.reference,s.question,s.reference)
            if s.reference:
                peer=peer[:1]
            else:
                peer=list({x["ad_id"]:x for x in reversed(peer)}.values())
        ledger={s.case_id:f"Budget ${usd(s.budget)}, {s.event}, {s.metric} {s.op} {s.limit}%, cutoff {s.as_of}.",
                s.campaign_id:f"{brief} • {first(r'Qualifying outcome\*\* (.*)',body,s.event)}"}
        calls=[["brief",brief],["deliveries",s.case_id,s.as_of,len(rows)],["peer",s.reference,len(peer)]]
        calls.append(["objective precedence",goal,s.objective,"Structured request governs this buy"])
        if s.reference and not any(x["delivery_id"]==s.reference for x in rows+peer):
            raise ValueError("Named reference unavailable at cutoff")
        for x in rows+peer:
            d=x["delivery_id"]
            def reports(table):
                return self.get("SELECT * FROM "+table+" WHERE delivery_id=? AND reported_on<=? ORDER BY reported_on",d,s.as_of)
            outcomes=visible_counts(reports("outcome_reports"),s.as_of)
            secondary=visible_counts(reports("secondary_reports"),s.as_of)
            x["p"]=snapshot(outcomes,s)
            events={}
            for o in outcomes:
                if o["stage"]=="funnel" or x["ad_source"]=="peer":
                    events.setdefault((o["event"],o["stage"]),[]).append(o)
            x["f"]=[latest(items) for items in events.values()]
            x["g"]=latest([o for o in secondary if o["metric"]==s.metric])
            x["extra"]=latest([o for o in secondary if o["metric"]=="live_mode_misrouting_rate"]) if "zero live-mode" in s.question else {}
            tests=reports("ab_tests")
            if len({(a["comparison_id"],a["arm_id"]) for a in tests})>1:
                raise ValueError("Overlapping trial assignments")
            x["test"]=latest(tests)
            x["segments"]=sorted(reports("video_segment_metrics"),key=lambda t:t["segment_start_ms"])
            last_end=0
            for seg in x["segments"]:
                if not last_end<=seg["segment_start_ms"]<seg["segment_end_ms"]:
                    raise ValueError("Overlapping or invalid playback intervals")
                last_end=seg["segment_end_ms"]
            limits=self.get("""SELECT * FROM ad_limits WHERE scope_id=? AND ad_id=?
                            AND reported_on<=? AND effective_on<=?""",x["scope_id"],x["ad_id"],s.as_of,s.as_of)
            x["lim"]=latest(limits)
            # A peer outcome can match the client event and also appear in its own funnel.
            used=list({y["report_id"]:y for y in [x["p"],x["g"],x["extra"]]+x["f"] if y}.values())
            skipped=[o["report_id"] for o in outcomes+secondary if o not in used]
            skipped.extend(l["limit_id"] for l in limits if l!=x["lim"])
            calls.append(["as_of_reports",d,[y["report_id"] for y in used],skipped])
            ledger[x["scope_id"]]=f"{x['region']} · {x['audience']} · {x['channel']} {x['os']} {x['language']}. " + ("Approved" if x["eligible"] else "Outside buy") + (f", cap ${x['max_spend_usd']:g}" if x["max_spend_usd"] is not None else "")
            ledger[d]=f"{x['ad_id']} in {x['scope_id']} on {x['delivery_date']}, ${x['spend_usd']:g}, {x['clicks']}/{x['impressions']} clicks."
            ledger.setdefault(x["ad_id"],f"{x['brand']} {x['ad_source']}. "+("Copy “"+x["ad_copy"].splitlines()[0][:180]+"”" if x["ad_copy"] else "No catalog copy."))
            for y in used:
                detail=(f"{y['event']} {y['count'] if y['count'] is not None else 'pending'}" if "event" in y else
                        f"{y['metric']} {y['numerator'] if y['numerator'] is not None else 'pending'}/{y['denominator']} ({y['window_days']}d)")
                ledger[y["report_id"]]=f"{d} {y['reported_on']} · {detail}"+(f" due {y['settles_on']}" if y["settles_on"] else "")+(" · "+y["measurement_definition"] if y.get("measurement_definition") else "")
            if x["lim"]:
                l=x["lim"]
                ledger[l["limit_id"]]=f"{x['scope_id']} {x['ad_id']} ${l['max_spend_usd']:g} from {l['effective_on']}. {l['reason']}"
            if x["test"]:
                t=x["test"]
                ledger.setdefault(t["comparison_id"],"Assignment published "+t["reported_on"]+".")
                ledger[t["comparison_id"]]+=f" {t['arm_id']} {d}."
        return rows,peer,ledger,calls,body
