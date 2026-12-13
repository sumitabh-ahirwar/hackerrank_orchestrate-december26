# Engineering review of Are the Campaigns Working?

Reviewed on December 12, 2026 against `problem_statement.md`, `dataset/output_json.md`, the request and brief files, the eight SQLite databases, media, worked plans, `AGENTS.md`, `SUBMISSION.md` and `agent_trace_instructions.md`. The saved baseline in `.work/review-before/` is the source of the line numbers below. Paths start inside its `code/` directory. Current functions have the same names unless noted. No private scores are available.

## What changed

One scored decision changed. At 4.533 s in the original [2.700, 6.200) s clip, the GitHub setup dialog is plausible. The green control covers about 0.48% of the lower half, but neither the classifier nor the text reader establishes the required trigger fields. The new plan holds the $130 in `case_268` pending verification. It may forgo a valid placement. This is a conservative clearance decision, not proof of an unsuitable creative.

|Measured on the same inputs|Before|After|
|---|---:|---:|
|Scored plans|500|500|
|Cases with spend|496|495|
|Rollout dollars|63,054|62,924|
|Unallocated dollars|7,082|7,212|
|Local pass / review / failure|345 / 155 / 0|345 / 155 / 0|
|Original fault injections caught|7/7|7/7|
|Additional fault injections caught|1/14|14/14|
|Synthetic allocation optima matched|391/400|400/400|
|Unit tests passed|29|42|
|Worked allocations and balances|37/37|37/37|
|Worked metric pairs|270/270|270/270|
|Worked citation IDs present|750/752|752/752|
|Cases with an isolation claim|58|37|
|Compromised trials reporting a pooled pass|4|0|
|Scored inference calls|286|286|
|Input text tokens|39,715|39,681|
|Generated tokens and metered charges|0 and USD 0|0 and USD 0|
|Active seconds on this machine|422.1|473.8|

The 14 new probes mutate a single output or trace field at a time after parsing. They run against unmodified controls and bypass the file hashes to test the evaluator's reasoning. The original evaluator happened to flag a removed approval as a superior alternative. No other new mutation was caught. The synthetic oracle enumerates every feasible integer allocation for two markets, four ads, and a shared cap with seed 110. Those misses do not imply nine wrong client plans. None of the signed shared-cap requests changed.

## Findings and evidence

Critical means a release check can accept an invalid spend decision or forecast. High means an observed claim or supported constraint can materially mislead a decision. Medium covers bounded design risks and latent data errors. Low covers maintenance.

|Priority|Contract area and original evidence|Change or remaining risk|
|---|---|---|
|Critical|Forecast validation. `evaluation/audit.py:208–232,270–280` bypassed funded portfolio arithmetic and allowed portfolio eligibility by exception. On a signed plan it accepted primary 999, denominator 99999, limit 99 and spend 12345 in separate trials. `policy.py:136–165` cleared all reasons on the winner.|Reconstruct four choices from the request and match market, ad, capacity, cost, volume, numerator, denominator, guard status and threshold. Keep disqualifications. The two standalone buys in `case_293` yield 20 orders at 4/40 account-wide. The extra 12% local cap in `case_442` selects the $100 bundle at 2/30, 17 orders. History stays separate from projections.|
|High|A/B pooling. `comparisons.py:34–62` pooled incompatible treatment deliveries in `case_52`, `case_219`, `case_541` and `case_596`. In the first, 24 and 57 receipts became 81 outcomes, $4.35 each, 27/321 and a pass despite repeat shoppers.|Show delivery-level figures and withhold combined clearance. Reconstruct pooled results only for compatible arms. Test repeated IDs, membership, rates, denominators and cost.|
|High|Causal attribution. `comparisons.py:17–31,54–62` relied on the number of detected changes. `case_241` and `case_579` reported only an asset change even though the handoff explicitly changed PDF edition and destination.|Use recorded controls and assignments, audience locale, platform, age, device, served intervals, CTA and copy. Restrict isolation claims to a single supported change with assignment evidence. Treat complete cuts as packages.|
|High|Creative grounding. `models.py:186–199` reported a maximum margin beside a different selected frame. `creative.py:54–61` assigned the desired label to the relative winner. Three winners had negative margins. `case_268` had a peak of −0.02431 and a cited-frame margin of −0.04802.|Store peak and cited-frame margins, label hypotheses, and OCR separately. The wrapper in `case_397` and edition in `case_579` have OCR corroboration. Hold the unverified setup. Verify gallery order and retain an existing base ID for `case_188`.|
|High|Missing semantic checks. `evaluation/audit.py:69–140,240–268` accepted a nonexistent timestamp, fabricated delivery detail, altered candidate inputs, unlinked rationale, duplicate completed comparison, invented controls, bogus proposal ID and “Always promote B.”|Compare delivery evidence to SQLite, sampled timestamp to window and citation, candidate inputs to history and summary to output. Check proposal identity, controls, settled metrics and rule. Trace consistency cannot certify arbitrary prose.|
|High|Test feasibility. `comparisons.py:73–108` assumed a February 22 start and two review days. `evaluation/audit.py:281–303` embedded roster sizes, throughput, dates and one preferred slot.|Parse signed schedules independently. Check inventory, parallel delivery, lag, deadline, both arms, setup and cash after rollout. In `case_433` the accelerated roster has 17 for 16 needed. In `case_459` it has only 13.|
|High|Allocation. `policy.py:166–181` greedily exhausted a shared cap in a market with a substitute. With $10 per market and $10 shared, choosing yield 10 blocked the combination yielding 9 + 8.|Integer-cent minimum-cost flow with reverse edges for one shared group. The exhaustive regression covers crossing limits. Multiple arbitrary overlapping groups remain outside this grammar.|
|Medium|Cutoff and joins. `evidence.py:124–127,151–199` lacked dates on parsed per-product terms, exposed counts before settlement if populated, and retained all funnel snapshots. `comparisons.py:42–48` displayed raw fields. No premature populated count or numerator occurred across the 537 requests.|Filter terms, mask pending counts, keep one visible revision per event and reject ambiguous ties. Reject duplicate deliveries and conflicting trial assignments. Distinct deliveries may share a placement.|
|Medium|Model use and benchmarks. `models.py:12–46,137–150` uses six MiniLM descriptions and fixed CLIP alternatives. In 231 baseline traces routing led to no inspection, placement review, peer inspection or edit ranking. `creative.py:121–150,208–230` could call mismatched goals comparable or repeat a draft question.|Require goal evidence for peer benchmarks. Give concrete first-order and ear-fit tests. Routing alone supplies little evidence on numeric cases. Copy ideas and vision labels still use constrained templates. There is no free-form model prompt, generated explanation or learned budget response.|
|Medium|Reproducibility and safety. `main.py:12–25,67–95` omitted runtime versions from the cache key. `evaluation/main.py:13–36` and `tests/package.py:22–63` used checks disabled by optimized Python. `evidence.py:25–30` rounded fractional cents.|Record runtime versions, validate checkpoint identity, publish manifest last, enforce explicit exceptions and reject invalid money and impossible counts. Numeric version ranges, hardware differences and downloaded model availability remain sources of variation.|
|Low|Dependency and parsing overhead. `requirements.txt:1–14` specifies torchvision although the project source does not import it directly. `models.py:76–108` maintains two decoder paths. `creative.py` and `comparisons.py` depend on release-specific wording.|Retained the tested environment. Check transitive imports in a clean environment before removing packages. The decoder fallback is purposeful. New contract language needs new fixtures.|

## Coverage and limitations

The release has 2,155 delivery records, 4,571 outcome reports, 2,193 secondary reports and 210 assignment rows. The read-only inventory decoded 60 stills and 28 videos, totaling 15,457 video frames. Inference samples frames from the relevant interval. The ownership path is case to scope to delivery to catalog, with reports fetched by delivery. Ten repeated scope and ad pairs are distinct deliveries. No orphan joins or duplicate trial assignments were found. Of 57 explicit references, 40 are historical client records and 17 are peer records. Treating every reference as a peer would lose valid evidence.

The agent optimizes observed yield with constant marginal response on divisible buys. Fixed offers use integer outcomes and signed terms. Small samples, selection effects and diminishing returns remain unmodeled. No significance or guaranteed improvement is claimed. The evaluator checks recorded visual evidence and does not independently classify every pixel. The 155 review cases indicate judgment calls on visual clearance, historical benchmarks, multi-delivery arms or projections.

The regenerated sample run matched all 37 comparison sets by status, comparison ID and estimated cost. It included 256 additional metric pairs and two additional creative recommendations. The checks do not establish that the prose matches or that every additional recommendation is useful.

## Reproduction

The baseline run is `a6a7d38a74d34598aa3a0f639101f3ff`. The new scored run is `86ab121d98da431baf575a1412f61045`. Its output SHA-256 is `f90c1b5dd382b792ee4591ddd2dd659a0fb8cd8f0f5ace9da815ce83800bf206`. Use the environment and commands in `code/README.md`. For the saved control use `python code/tests/review_checks.py .work/review-before`, then omit the directory to test the new output. The sample answers are read only by the evaluation workflow. The local package excludes the development transcript, private notes, models and supplied data.
