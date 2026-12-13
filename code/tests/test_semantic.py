"""Synthetic counterexamples for intent coverage and semantic validation."""
import sys, unittest, copy
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"evaluation"))
from semantic import metric_close,normalized
from test_agent import request,row
from agent import diagnostics
from creative import opening_evidence,composition,proposed_edit
from comparisons import proposal
from policy import candidates,allocate

class SamplePolicyTests(unittest.TestCase):
    def examine(self,s,rows):
        items=candidates(s,rows)
        allocate(s,items)
        selected=[o for o in items if o.used]
        return diagnostics(s,items,selected,(selected or items)[0])
    def test_display_precision_and_status(self):
        a=dict(value=8/3,name="cost",unit="USD",status="confirmed")
        self.assertTrue(metric_close(a,dict(a,value=2.67)))
        self.assertFalse(metric_close(a,dict(a,value=2.68)))
        self.assertFalse(metric_close(a,dict(a,status="projected")))
        self.assertFalse(metric_close(dict(a,value=None),dict(a,value=0)))
    def test_guard_direction(self):
        a=dict(value=5,name="x",unit="percent",status="confirmed",limit=5,operator="<=",meets_limit=True)
        self.assertFalse(metric_close(a,dict(a,operator=">="),True))
        self.assertFalse(metric_close(a,dict(a,limit=6),True))
    def test_copy_normalization(self):
        self.assertEqual(normalized("Open—TODAY!"),normalized("open today"))
        self.assertNotEqual(normalized("Free access"),normalized("No free access"))
    def test_city_overlap(self):
        x=dict(row("adA","one"),eligible=0,region="Metro",audience="unapproved")
        y=dict(row("adB","two",n=60),eligible=0,region="Elsewhere")
        z=dict(row("adC","three"),region="Metro")
        text=self.examine(request(question="In Metro, is the city name enough?"),[x,y,z])
        self.assertIn(x["delivery_id"],text)
        self.assertNotIn(y["delivery_id"],text)
        self.assertIn("ineligible",text)
    def test_pending_price_both_directions(self):
        for count,phrase in [(20,"is cheaper"),(5,"is no cheaper")]:
            x=row("later",n=count)
            x["g"].update(numerator=None,settles_on="2026-01-12")
            text=self.examine(request(question="Would a pending review change the buy?"),[x,row()])
            self.assertIn(phrase,text)
            self.assertIn("2026-01-12",text)
    def test_reversal_uses_unit_after_incentive(self):
        s=request(question="One retained order reversed",objective="net_value",outcome_value_usd="12",incentive_cost_usd="2")
        result=self.examine(s,[row(n=4)])
        self.assertIn("by $10.00 to $5.00",result)
    def test_ceil_for_guard_floor(self):
        s=request(question="percentage-point gap for the volume leader",secondary_operator=">=",secondary_limit_pct="81")
        text=self.examine(s,[row(bad=9,den=11)])
        self.assertIn("Threshold count 9 of 11",text)
    def test_zero_and_blank(self):
        x=row("unknown")
        x["g"].update(numerator=None,settles_on="2026-01-12")
        text=self.examine(request(question="zero versus blank"),[row(bad=0),x])
        self.assertIn("measured 0/10",text)
        self.assertIn("no verified numerator",text)
    def test_segment_uses_rate_and_preserves_original_time(self):
        class Reader:
            def ocr(self,x,target_ms):return "Learn more" if target_ms==4600 else "Pick the time"
        parts=[dict(segment_start_ms=lo,segment_end_ms=lo+1000,cta_clicks=c,playbacks_at_start=n,
                    segment_report_id=str(lo)) for lo,c,n in [(3000,9,10),(4000,3,10),(5000,5,100),(6000,9,0)]]
        base=NS(x=dict(segments=parts,delivery_id="delivery"),visual=dict(times=[3300,4600,5400,6500]))
        change,evidence=opening_evidence(base,"Which shot?",Reader(),[])
        self.assertIn("4.600s",change)
        self.assertIn("30.00 clicks",evidence)
        self.assertIn("5.400s",opening_evidence(base,"Use the selector",Reader(),[])[0])
    def test_visual_composition_changes_only_count(self):
        class Reader:
            def inspect(self,x,labels):
                return dict(asset=x["media_path"],observed=labels[0],labels=list(labels),times=[None],time_ms=None,
                            window=[0,None],margin=.1,mean_margin=.1,peak_margin=.1,panel=.2,green=.1,score=.3)
            def ocr(self,x):return "Vanilla"
        x=dict(row(),media_path="still.jpg",ad_copy="Choose vanilla or berry at the store.",test={"changed_element":"Cup composition and flavor"})
        o=candidates(request(),[x])[0]
        o.visual=composition(x,Reader())
        edit=proposed_edit(request(),o,"",[],None,[])
        self.assertIn("two cups of vanilla",edit)
        plan=proposal(request(),[o],o,edit,0)
        self.assertEqual(plan["varied"],["cup count"])
        self.assertIn("flavor of vanilla",plan["held_fixed"])
    def test_inference_modules_do_not_read_worked_plans(self):
        root=Path(__file__).resolve().parents[1]
        for file in root.glob("*.py"):
            self.assertNotIn("sample_output",file.read_text(encoding="utf8"))
