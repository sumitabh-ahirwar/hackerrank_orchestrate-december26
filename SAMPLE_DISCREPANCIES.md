# Sample plan review

## Decision

All 37 requests were rerun locally before and after the policy changes. All 59 booked placements kept their original amounts. The changes resolve missing explanations, weak creative evidence, and a test that could not answer the client's question. One different choice of experiment control remains defensible.

The original evaluator accepted every sample. Applying the **same expanded checks to both runs** flagged 20 of the original plans and none of the revised plans. These 20 are review findings, not 20 wrong purchases. Several concern the clarity of information already present in the evidence arrays. The comparison includes a human-readable review of each question and works from the underlying records. It is not a HackerRank score.

|Dimension|Before|After|How judged|
|---|---:|---:|---|
|Selected ads|37/37|37/37|Ad sets, including the two holds|
|Selected scopes|37/37|37/37|Scope sets and ownership of every funded pair|
|Ad and scope amounts|59/59|59/59|Order-independent maps in decimal USD|
|Unallocated balances|37/37|37/37|Rollout only. $4,407 booked and $1,420 retained out of $5,827|
|Primary metrics|270/270|270/270|Objective, units, value, settlement status and supplied cohort inputs|
|Secondary metrics|270/270|270/270|206 confirmed and 64 pending. Checked rates, operators, limits and nullable clearance|
|Cutoff compliance|37/37|37/37|Visible delivery, published report, settlement and effective dates|
|Creative or copy evidence issues|7 plans|0 flagged|Actual wording, image attribution, edit labels, timestamps and peer context|
|Completed comparisons fully explained|0/2|2/2|Both original comparisons had correct arm arithmetic but incomplete treatment descriptions|
|Evidence IDs from worked plans present|752/752|752/752|Also checked the validity of additional references against the native tables|
|Conditional decision or stress-test gaps|6 plans|0 flagged|Conditional costs, deadlines, missing counts, reversals and reopening|
|Proposed test controls or intervention gaps|2 of 7|0 of 7|Cup count versus crop and explicit price control on the peer-inspired test|
|Priced experiment feasibility|2/2|2/2|Both arms, balance and affordability. No proposed cost was deducted from rollout|
|Plans without a detected actionable discrepancy|17/37|37/37|Different eligible controls are evaluated separately|

No sample requires a separate projected count model, numerical confidence interval or priced trial result deadline. The requested contingencies are discrete sensitivity calculations. The samples do not validate all forecast branches used for scored requests. The agent makes no claim of statistical significance from the completed trials.

## Method and reproducibility

Baseline `d03dbed507204a9a928ff106dbbc5f9a` reproduced the saved sample CSV byte for byte. Final run `6b774bba9cd6424a86be8f7bf1120f78` used the same inputs. Their SHA-256 digests were `1d4daff7a0407ba933bc2865aec32149aa99c0b15c524e367eeb742b4004ee4b` and `13f057511776cdf7ebeacb09d06a256665910633dd89cdd42acabbea503ffadc`. Local sample inference changed from 86 to 91 model invocations and from 3,108 to 3,117 text tokens. The extra work includes four OCR calls and an additional CLIP text batch. No metered inference charges were incurred.

`code/evaluation/semantic.py` reads finished plans and trace digests, then loads worked examples by request ID only for comparison. It normalizes text for verifying quoted copy, compares structured units, amounts and statuses, checks numerical values within 0.005 of displayed units and tests decision implications. It checks whether the changed variable answers the question, whether the reference supports that change, and whether a different proposed control is funded. `code/evaluation/audit.py` separately reconstructs the database evidence and arithmetic. Neither the generator nor the budget policy reads the worked plans. The new rules are based on request intent, assignment language, visible data, OCR and constraints. Case identifiers below are audit references only.

The semantic checks are targeted tests on the supplied language. They can miss an unsupported paraphrase or flag a valid reformulation. Manual review distinguishes unsupported claims from legitimate alternatives. The two deliveries in a comparison are observations of the tested packages. A click rate observed later in a video conditions on the viewers who reached that point.

## Discrepancies by root cause

The following groups assign each of the 20 affected plans to one principal cause. The table above includes overlapping dimensions. Record IDs refer to the supplied SQLite databases.

### A. Scope identity and approval evidence

The original rationale considered only eligible runners-up. That hid the attractive records a client specifically wanted reconciled. The policy now identifies the excluded delivery and dimensions separately from any exhausted market cap. The explicit eligibility field controls the decision. Demographics alone do not establish why the client excluded a scope.

|Request|Evidence and adjudication|
|---|---|
|case_02|Chicago `delivery_20` had 30 kit requests for `ad_03` in excluded `scope_35`, ages 18–24. The approved Chicago delivery was `delivery_16` in `scope_40`, ages 18+, with 19 requests and 1/20 rejections. An identically sized Stockholm result was irrelevant. The original booking was correct, but the explanation omitted the source of 30.|
|case_15|`delivery_249` had 30 first opens under the excluded es-US area B scope. `delivery_246` under the approved en-US scope had 1/25 rejections. Area A is independently blocked by zero capacity. The earlier generic rationale omitted the archive.|
|case_29|Mexico City `delivery_481` recorded 27 verified publishes in excluded `scope_95`. The Texas buy uses `delivery_470` with 15/16 under `scope_55`. New York has no remaining capacity. The earlier explanation never identified the leading archive record.|

### B. Conditional decisions and reporting states

The prior summaries listed pending dates or unit prices without answering the counterfactual. The revised policy compares within the approved scope and keeps unsettled alternatives out of today's allocation.

|Request|Evidence and adjudication|
|---|---|
|case_04|Seattle `delivery_47` would cost $5.85 versus $3.94 for `delivery_46`. A May 27 pass would still leave the challenger more expensive. Boston has no spend room.|
|case_13|Northeast `delivery_203` can be reconsidered on January 20 under the 15% no-show cap. The settled alternative failed at 25%. West Coast results are due January 23 after the January 22 deadline. Keep the entire $200. Earlier dates without market labels were ambiguous because the same variant appears twice.|
|case_19|Atlanta `delivery_303` would cost $3.18 versus $3.45 for `delivery_302`. Revisit on July 8 only if substitutions clear 7%. Chicago is closed. The direction of this conditional decision is the opposite of case_04.|
|case_24|Eastern `delivery_390` had 0/30 measured misroutes. `delivery_391` had 13 checkouts and no settled misroute count at cutoff. The blank cannot pass as a measured zero. The metrics were already correct but the explanation omitted the distinction.|
|case_27|At $42 per retained order and constant spend, reversing one order changes `delivery_438` from $620 to $578 and `delivery_446` from $536 to $494. The earlier plan supplied the unit value without the impact.|
|case_35|`delivery_521` historically cost $3 per drive but has zero appointment capacity. `delivery_522` cost $5 and allows $50. Request reopening of the cheaper route for the remaining $20 conditional on capacity and clearance. The previous hold was correct but did not name the preferred route.|

### C. Funnel leaders and the correct denominator

|Request|Evidence and adjudication|
|---|---|
|case_14|Pacific `delivery_227` led with 20 verified publishes but cleared only 20/25, below 89%. `delivery_228` cleared 17/18 and Eastern `delivery_218` cleared 16/17. The old text supplied a percentage without the leading count.|
|case_22|Texas `ad_98` had 51 installs but only 10 qualified orders for $54. It passed the guard but lost on outcome efficiency. Colorado `ad_97` had 48 installs and an unsettled uninstall check. The previous raw Boolean labels obscured those different reasons.|
|case_23|Orange County `delivery_379` had 25 qualifying pickups with 6/31 cancellations. `delivery_380` had 21 with 1/22. The 9% ceiling disqualifies the volume leader. The original summary used its two exclusion slots on closed Los Angeles inventory.|

### D. Copy, peer context and experiment identity

|Request|Evidence and adjudication|
|---|---|
|case_09|`ad_38` emphasizes model and condition at $3.28 in California. `ad_40` emphasizes upgrade savings at $4.29 in New York. Both use the same image. The planner now quotes both messages instead of describing only the first funded ad.|
|case_17|`ad_71` explicitly names Panchvati, Nashik. The signed cap on `delivery_271` in Parbhani is zero. The generic nearby-parlour wording of `ad_73` supports `delivery_270` with 18 purchases and 1/19 rejection. Reuse remains subject to local approval.|
|case_33|The Meesho caption `ad_91` bundles free delivery with up to 35% off the first order. `delivery_736` ran November 12 and the client’s `delivery_519` ran November 6. A shared success event cannot isolate delivery's effect across different flights and offers. Test only approved delivery wording with price fixed. No peer discount is promised.|
|case_636|The $90 booking leaves $60. Two $25 arms fit with $10 spare. The original edit was correctly written for the second verification sentence but labeled as an opening and offer change. The corrected label and controls preserve the first sentence and assigned workflow.|
|case_637|The $120 booking leaves $30, supporting $15 per arm against a $25 minimum. Defer with a $20 shortfall. Same labeling error as the preceding request. The original arithmetic was sound.|

### E. Creative intervention and causal interpretation

|Request|Evidence and adjudication|
|---|---|
|case_01|Boston `ab-test_01` contrasted attached video and copy only. Both spent $72. Video cost $6 with 3/25 uninstalls and text $9 with 1/25. The earlier description only said asset. Seattle `delivery_03` had 36/690 CTA clicks at 3–4 seconds versus 15/580 at 4–7.8 seconds. A selector test was possible, but the stronger engagement hypothesis is the order-ahead shot. OCR at 3.500 s confirmed the instruction. Seattle text settles June 8 after the June 7 booking deadline.|
|case_32|`ab-test_32` explicitly changed cup composition and flavor. The original two linked stills confirm one Da Hong Pao cup and two matcha cups. At $36 each, `delivery_517` yielded 18 pickups at $2 and 2% cancellations versus 12 at $3 and 3% for `delivery_518`. Six more pickups is a 50% package difference. Cropping the same cup would not test the designer's claim. The revised test varies cup count and fixes oolong, background, crop and caption.|
|case_34|The original selector idea was defensible. Its evidence was generic. On `delivery_520`, `video-segment_473` shows 29/549 or 5.28 CTA clicks per 100 starts versus 7/980 or 0.71 in the opening. OCR at 5.900 s verifies the pickup-time interface. The new citation makes the link explicit. There is no new rollout budget.|

### Defensible alternative

**case_30** uses West Coast `ad_135` as the future copy control, while the example uses Northeast `ad_137`. The request specifies neither test market. `delivery_494` had 16 qualified reviews with 1/17 failures at $3.62 each. `delivery_486` had 14 with 1/15 at $3.93. Both clear the 16% cap and both are funded. The catalog also contains `ad_136` with a test-before-submission instruction. That line is a hypothesis, not a proven effect. The proposed experiment randomizes within one market and changes only the starter-test instruction. Keeping the more efficient funded base is defensible. The cross-market difference does not establish a wording effect.

## Other 16 samples checked

|Request|Independent check and conclusion|
|---|---|
|case_03|The Chicago leader had four late orders in 23. At most one fits 6%. The selected variant had 1/24.|
|case_05|West Midlands 41.51 versus London 28.57 claims per $100 gives the correct booking order.|
|case_06|$105 divided by 37 confirmed deliveries gives $2.84. The two funded cohorts had 81 form submissions.|
|case_07|26 qualified households and 2/28 failures give 7.14% combined.|
|case_08|A second return in 16 gives 12.50%, above 9%.|
|case_10|California is full. Texas has $3 of additional room.|
|case_11|20/25 is 80%, twelve points below the 92% floor.|
|case_12|Midwest net yield of $5.39 per dollar beats $4.70 in the Northeast despite lower total net value.|
|case_16|London uses $30 plus $45 under one $75 cap. The separate $89 West Midlands allocation leaves $36.|
|case_18|The attendance complements are 13/14 and 12/13, or 92.86% and 92.31%.|
|case_20|Delivered shares are 20/37 and 18/52, or 54.05% and 34.62%.|
|case_21|Returns cushions are 4.12 and 4.44 percentage points.|
|case_25|47/50 meets the inclusive 94% floor. One fewer gives 92% and fails.|
|case_26|Florida uses $25 plus $50 under the $105 cap. California takes $87. No budget remains.|
|case_28|Either reviewed sample would reach 2/21 or 9.52%, exceeding 9%.|
|case_31|Verified outcomes cost $3.06 and $3.75. Only the West Coast has room, for $7.|

## Verification files

All 42 existing regressions and 11 new tests passed. The new tests cover metric rounding, guard direction, normalized copy, duplicate city labels, conditional price direction, after-incentive reversals, floor rounding, unknown counts, segment ranking, composition and sample independence. The evaluator also rejected all 21 in-memory faults. The scored rerun `d04c7c91367146ee98320f9b78e0d093` retained all 500 allocation maps, balances and decision metric arrays compared with the preceding scored output. Its independent evaluation classified 345 as pass, 155 for interpretive review and zero as mechanical failures. The packaged runner reproduced one scored row byte for byte after extraction without either sample CSV. The run manifests exclude the worked answers.

The 2,696 sample references include the 752 IDs requested by the examples within the corresponding cases. Additional records document eligibility, excluded candidates, funnel steps and video segments. ID coverage alone cannot verify the meaning of a claim. The checks also reconcile linked delivery facts, reported counts, segment engagement and approval status, with direct media inspection for the disputed creative recommendations.

Run `python code/evaluation/semantic.py .work/semantic-before` against the saved control on this checkout, then `python code/evaluation/semantic.py` against the latest generated sample. The JSON files `.work/semantic-baseline.json` and `.work/semantic-current.json` contain the findings by request. The full evaluator also checks the scored data and writes its own verdicts and usage report. There are 256 additional metric pairs in the generated plans. They provide context about excluded scopes, not additional bookings. No sample was removed to obtain these results.
