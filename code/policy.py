"""Exact local arithmetic and finite booking search."""
from collections import defaultdict
from decimal import Decimal as D
from fractions import Fraction
from dataclasses import dataclass, field
import re
from evidence import money,usd,num,first

def mature(y,key,day):
    if not y: return "unavailable"
    if y.get("settles_on") and y["settles_on"]>day: return "pending"
    if y[key] is None:return "pending" if y.get("settles_on") else "unavailable"
    return "confirmed"

def ratio(n,d):
    return D(str(n))/D(str(d)) if n is not None and d else None

def total(items):
    return None if None in items else sum(items)

def language(copy):
    if re.search("[\u0c00-\u0c7f]",copy):return "Telugu"
    if re.search("[\u0900-\u097f]",copy):return "Devanagari"
    if re.search("[áéíóúñ¿]|\\b(?:pago|enlace|prueba)\\b",copy,re.I):return "Spanish"
    return "English" if copy else "no copy"

def assignment_issue(x):
    return bool(re.search("automatic audience expansion|cannot clear household overlap|repeat shoppers|unlinked roster",x["test"].get("assignment_method",""),re.I))

@dataclass
class Option:
    rows:list
    ad:str=""
    scope:str=""
    spend:int=0
    cap:int=0
    used:int=0
    rank:D=D(0)
    reasons:list=field(default_factory=list)
    notes:list=field(default_factory=list)
    visual:dict=field(default_factory=dict)
    def __post_init__(self):
        x=self.rows[0]
        if len({r["delivery_id"] for r in self.rows})!=len(self.rows):
            raise ValueError("duplicate observation")
        self.x=x
        self.ad=x["ad_id"]
        self.scope=x["scope_id"]
        self.key=(self.ad,self.scope)
        self.copy=(x["ad_copy"] or "").replace("\n"," / ")
        self.note=x["lim"].get("reason","")
        self.where=x["region"]+" "+x["channel"]
        self.placement=dict(ad_variant_id=self.ad,scope={"scope_id":self.scope})
    def assess(self,s):
        x=self.x
        if any(r["eligible"] not in (0,1) for r in self.rows):raise ValueError("Unknown eligibility")
        if x["eligible"]!=1:self.reasons.append("scope excluded")
        if x["ad_source"]!="campaign" or x["campaign_id"]!=s.campaign_id:self.reasons.append("outside campaign")
        self.scap=money(x["max_spend_usd"]) if x["max_spend_usd"] is not None else s.budget
        self.cap=min(self.scap,money(x["lim"]["max_spend_usd"]) if x["lim"] else s.budget)
        if x["lim"].get("remaining_capacity")==0:self.cap=0
        if self.cap==0 and s.budget:self.reasons.append("capacity closed")
        self.spend=sum(money(y["spend_usd"]) for y in self.rows)
        def read(k,key):
            states={mature(y[k],key,s.as_of) for y in self.rows}
            status=next((v for v in ("pending","unavailable") if v in states),"confirmed")
            return (sum(y[k][key] for y in self.rows) if status=="confirmed" else None),status
        self.n,self.ps=read("p","count")
        self.ng,self.gs=read("g","numerator")
        self.den=total([y["g"].get("denominator") for y in self.rows])
        self.history=[self.spend,self.n,self.ng,self.den]
        self.local_limit=None
        if self.n is not None and self.n<0:raise ValueError("Negative outcome count")
        if self.ng is not None and self.den is not None and not 0<=self.ng<=self.den:
            raise ValueError("invalid secondary counts")
        if len({y["g"].get("window_days") for y in self.rows})>1:
            self.ng,self.gs=None,"unavailable"
        if not self.den and self.gs!="pending":self.gs="unavailable"
        self.pass_guard=s.passes(self.ng,self.den)
        self.rate=ratio(100*self.ng,self.den) if self.ng is not None else None
        if self.n is None or not self.n or self.n<s.minimum:self.reasons.append(self.ps+" outcomes" if self.n is None else f"{self.n} below {max(1,s.minimum)} required")
        if not self.spend:self.reasons.append("no spend base")
        self.unit=s.value(self.ad,self.note)
        self.cost=ratio(self.spend,self.n)
        self.cost=self.cost/100 if self.cost is not None else None
        self.primary=self.cost
        if s.objective=="cost_per_outcome" and self.cost is None and self.ps=="confirmed":self.ps="unavailable"
        if s.objective=="max_confirmed_outcomes":self.primary=self.n
        if s.objective=="net_value":
            self.primary=self.n*self.unit-D(self.spend)/100 if self.n is not None and self.unit is not None else None
            if self.unit is None:self.notes.append("Missing contribution evidence. Net value unavailable")
            if self.primary is None and self.ps!="pending":self.ps="unavailable"
            if self.primary is None or self.primary<=0:self.reasons.append("no supported positive net")
        self.rank=(ratio(self.primary if s.objective=="net_value" else self.n,self.spend) or D(0))*100
        if self.cost and x["lim"].get("remaining_capacity"):
            self.cap=min(self.cap,int(x["lim"]["remaining_capacity"])*self.spend//self.n)
        self.price=money(x["lim"]["max_spend_usd"]) if x["lim"] else None
        self.forecast=None
        if s.fixed and x["eligible"]:
            if self.price is None:raise ValueError("No signed reservation price")
            if s.objective=="net_value" and self.unit is None:raise ValueError("No signed contribution")
            if self.price>self.cap or self.price>s.budget or not x["lim"]:self.reasons.append("block unavailable")
            if self.n is not None and self.spend:
                self.forecast=self.price*self.n//self.spend
                self.rank=self.forecast*self.unit-D(self.price)/100 if s.objective=="net_value" else D(self.forecast)
                self.notes.append(f"${usd(self.price)} × {self.n}/${usd(self.spend)} floors to {self.forecast} outcomes"+
                    (f", net ${self.rank:.2f} at ${self.unit} after incentive" if s.objective=="net_value" else ""))
                if self.rank<=0:self.reasons.append("nonpositive projection")
        if s.conditional==self.ad and self.n==0:self.notes.append("confirmed zero, cost undefined")
        if "worst-case" in s.question and self.gs=="pending" and self.den:
            known=int(first(r"records (\d+) misroutes",s.question))
            open_count=self.den-int(first(r"(\d+) have been adjudicated",s.question))
            if not 0<=known<=self.den-open_count<=self.den:raise ValueError("audit bounds")
            tolerance=int(s.limit*self.den/100)-known
            self.pass_guard=s.passes(known+open_count,self.den)
            self.gs="partial_window"
            self.notes.append(f"Spanish audit {known} known plus {open_count} open over {self.den}. Best {known*100/self.den:g}% to worst {(known+open_count)*100/self.den:g}%, tolerates {tolerance} more. Require final misroutes ≤{known+tolerance} to retain approval.")
        if self.pass_guard is not True:self.reasons.append("secondary failed" if self.pass_guard is False else "secondary "+self.gs)
        if "zero live-mode" in s.question:
            audit=x["extra"]
            if mature(audit,"numerator",s.as_of)!="confirmed" or audit["numerator"]!=0:self.reasons.append("zero live-mode requirement unproven")
            self.notes.append("Live-mode misroutes "+str(audit.get("numerator"))+"/"+str(audit.get("denominator")))
        if assignment_issue(x) and "treatment" in x["test"]["assignment_method"].split(".")[0].lower():
            self.reasons.append("assignment compromised")
        for k in ("p","g"):
            for y in self.rows:
                date=y[k].get("settles_on")
                if date and date>s.as_of:self.notes.append(f"review due {date} "+("after" if date>s.decision_deadline else "by")+" booking deadline")
        return self
    def metric(self,s):
        forecast=self.forecast is not None
        return dict(**self.placement,spend_usd=usd(self.price if forecast else self.spend),
            qualifying_outcomes=self.forecast if forecast else self.n,
            primary=dict(name=s.objective,value=num(self.rank if forecast else self.primary),unit="count" if s.objective=="max_confirmed_outcomes" else "USD",status="projected" if forecast else self.ps),
            secondary=dict(name=s.metric,value=num(self.rate),unit="percent",status=self.gs,operator=s.op,limit=float(s.limit if self.local_limit is None else self.local_limit),
                           numerator=self.ng,denominator=self.den,meets_limit=self.pass_guard))
    def summary(self,s):
        p=self.metric(s)["primary"]
        value=p["value"]
        val=(f"${value:.2f}" if p["unit"]=="USD" else str(value)) if value is not None else p["status"]
        return f"{self.ad} {self.x['region']} {val}"+("/outcome" if s.objective=="cost_per_outcome" else " net" if s.objective=="net_value" else " outcomes")+(", "+(f"{self.rate:.2f}%" if self.rate is not None else self.gs))

def candidates(s,rows):
    if len({r["delivery_id"] for r in rows})!=len(rows):raise ValueError("duplicate delivery")
    groups=defaultdict(list)
    for x in rows:groups[x["ad_id"],x["scope_id"]].append(x)
    for group in groups.values():
        if len(group)>1 and len({(x["test"].get("comparison_id"),x["test"].get("arm_id")) for x in group})>1:
            raise ValueError("Different assignments within placement")
        if len(group)>1 and any(assignment_issue(r) for r in group):
            raise ValueError("incompatible cohorts for a single placement")
    return [Option(v).assess(s) for v in groups.values()]

def portfolio(s,opts):
    """Enumerate mutually exclusive subset choices from the signed projections."""
    market=first(r"also a (\d+)% uninstall cap",s.question)
    eligible=[o for o in opts if o.x["eligible"]]
    lookup={(o.x["region"],o.ad):o for o in eligible}
    if len(lookup)!=len(eligible):raise ValueError("ambiguous market")
    singles=[]
    for price,a,city,n,d,bad in re.findall(r"spend \$(\d+) on (ad_\d+) in (\w+) for (\d+) qualifying orders from (\d+) installs with (\d+)",s.question):
        singles.append((lookup[city,a],money(price),int(n),int(bad),int(d)))
    line=s.question.split("bundle:")[1].split(".")[0]
    bundle=[]
    for price,city,ad,n in re.findall(r"\$(\d+) on (\w+) (ad_\d+) for (\d+)",line):
        g,b=re.search(r"(\d+) (?:uninstall )?from (\d+) "+city+" installs",s.question).groups()
        bundle.append((lookup[city,ad],money(price),int(n),int(g),int(b)))
    if len(singles)!=2 or len(bundle)!=2 or len({x[0].key for x in singles})!=2 or {x[0].key for x in singles}!={x[0].key for x in bundle}:
        raise ValueError("incomplete signed alternatives")
    plans=[]
    for group in [[x] for x in singles]+[singles,bundle]:
        price,n,g,b=[sum(x[k] for x in group) for k in range(1,5)]
        by_scope=defaultdict(int)
        for o,p,_,ng,dn in group:
            if not 0<=ng<=dn or not dn:raise ValueError("invalid projected denominator")
            by_scope[o.scope]+=p
        ok=(price<=s.budget and s.passes(g,b) and
            sum(p for o,p,*_ in group if o.ad in s.shared_ads)<=s.shared and
            all(not o.reasons and 0<p<=o.cap and by_scope[o.scope]<=o.scap and
                (not market or 100*ng<=int(market)*dn) for o,p,_,ng,dn in group))
        plans.append((ok,n,-price,group,f"${usd(price)} buys {n} with {g}/{b} ({100*g/b:.2f}%) "+("cleared" if ok else "blocked")))
    best=max(plans,key=lambda v:v[:3])
    if best[0]:
        for o,p,n,g,b in best[3]:
            o.used=p
            o.price=p
            o.rank=o.forecast=n
            o.rate=D(g*100)/b
            o.ng,o.den,o.gs=g,b,"projected"
            o.local_limit=int(market) if market else None
            o.pass_guard=(100*g<=int(market)*b) if market else None
    return f"Combined projected counts against the account limit {s.limit}%. "+ " / ".join(z[4] for z in plans)+". "+(f"Each funded market also requires ≤{market}%." if market else "Only the account rate binds. Individual checks are descriptive.")

def split(s,opts):
    """Integral min-cost flow. Reverse edges let unrestricted spend free shared room."""
    edges=[]
    def edge(a,b,room,cost=0):
        i=len(edges)
        edges.extend([[a,b,room,cost],[b,a,0,-cost]])
        return i
    edge("budget","shared",s.shared)
    taken={}
    scopes={}
    for o in sorted(opts,key=lambda v:(v.ad,v.scope)):
        if o.reasons:continue
        scopes[o.scope]=o.scap
        start="shared" if o.ad in s.shared_ads else "budget"
        taken[o.key]=edge(start,o.scope,o.cap,-Fraction(o.rank))
    for scope,limit in scopes.items():edge(scope,"spent",limit)
    left=s.budget
    while left>0:
        dist={"budget":0}
        parent={}
        for _ in range(len(scopes)+2):
            changed=False
            for i,(a,b,cap,cost) in enumerate(edges):
                if cap and a in dist and (b not in dist or dist[a]+cost<dist[b]):
                    dist[b],parent[b],changed=dist[a]+cost,i,True
            if not changed:break
        if dist.get("spent",0)>=0:break
        v="spent"
        path=[]
        while v!="budget":
            path.append(parent[v])
            v=edges[parent[v]][0]
        amount=min(left,*(edges[i][2] for i in path))
        for i in path:
            edges[i][2]-=amount
            edges[i^1][2]+=amount
        left-=amount
    for o in opts:
        if o.key in taken:o.used=edges[taken[o.key]^1][2]

def allocate(s,opts):
    if s.portfolio:return portfolio(s,opts)
    if s.shared_ads and not s.fixed:
        split(s,opts)
        return f"Current shared ceiling ${usd(s.shared)}."
    room=s.budget
    shared=s.shared
    used=defaultdict(int)
    for o in sorted(opts,key=lambda a:(-a.rank,a.ad,a.scope)):
        if o.reasons:continue
        amount=min(room,o.cap,o.scap-used[o.scope],shared if o.ad in s.shared_ads else room)
        if s.fixed:
            if amount<o.price:continue
            amount=o.price
        o.used=amount
        room-=amount
        used[o.scope]+=amount
        if o.ad in s.shared_ads:shared-=amount
        if s.fixed or not room:break
    return f"Current shared ceiling ${usd(s.shared)}." if s.shared_ads else ""
