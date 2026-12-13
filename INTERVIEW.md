# Defending the marketing decision agent
December Orchestrate · Are the Campaigns Working? · 30-minute practice session

## 01 / Your 90-second opening
“Suppose a campaign has $166 left. The cheapest ad produces eligible requests at $3.25 each, but one in seven requests fails the quality check. The client permits at most 12%. Should the agent spend on that ad? In this IKEA request the answer was no.

The system takes a marketing question, a decision date, a budget and a definition of success. It reconstructs what the buyer could know on that date from eight SQLite databases, campaign briefs and the creative that actually ran. It distinguishes a signed result from a dashboard submission and an unanswered review from a measured zero.

The machine learning has bounded responsibilities. MiniLM helps choose evidence to inspect and rank proposed edits. CLIP and OCR check images and video against placement requirements. Python calculates the metrics and enforces the spending rules. For a shared cap, a flow algorithm can undo an earlier allocation when a better combination exists.

In the IKEA example, the plan booked $47 in New York and $68 in Chicago. It kept $51 available and separately priced a $50 test. That separation prevents spending the same money twice.

Across 500 requests, the agent allocated $62,924 and retained $7,212. An independent local evaluator found zero mechanical failures and flagged 155 plans for judgment. The biggest open question is whether visual clearance and historical response rates transfer reliably. Those are the first things I’d validate before allowing live spend.”

Practice this aloud. Shorten by dropping the totals if you run long. Say what you actually contributed. The development log documents substantial Codex assistance with implementation, tests and debugging. It cannot establish which lines you personally wrote.

## 02 / The architecture in one minute
Draw seven boxes from left to right. Request → typed contract → dated evidence → candidate metrics → creative clearance → allocation → plan and trace. Draw an eighth box below them, the auditor, with separate arrows from the raw evidence, request, CSV and trace. This is a bounded tool-using controller. Its sequence is programmed and its optional inspections depend on request semantics and evidence. It has no autonomous planner loop, hosted text generator or ad-buying API.

The three boundaries matter. The request defines the job. The data determines what can be supported. A proposed test describes a future choice and cannot consume new rollout dollars. Code paths below are relative to code/ unless marked otherwise.

## 03 / Trace one request through every major call
Use case_50 throughout. Find it on JSONL line 11 in traces/cases.jsonl and in output.csv by case_id. The numeric suffix is not the row index.

1. main.run calls evidence.load_requests, checks expected coverage, computes fingerprint and uses Tools. A cache miss initializes Models. Models.prepare encodes up to 16 questions. The encoder sees questions, never the worked answer CSV.
2. agent.solve calls evidence.Spec.read. The typed request fixes campaign_01, 2026-01-27, 16,600 cents, confirmed_eligible_kit_request and rejection ≤12%. The quote and test question create separate obligations. The brief supplies context. Explicit conflicts in recognized request wording raise an error.
3. Tools.collect resolves ikea.md, scopes and deliveries. It returns rows, peer rows, a citation ledger, tool-call records and brief text. The controller uses structured request fields for the buy. The full returned brief body is not passed to a generative model. Three deliveries are relevant here.
4. policy.candidates groups by ad and scope. Option.assess totals spend and compatible counts, applies maturity and capacity, and appends rejection reasons. The cheapest option fails. The trace field initial records ad_01 / scope_287 before creative review. It is diagnostic.
5. creative.decide calls Models.route. The two highest similarities are art 0.2821 and copy 0.2336. The art route triggers inspection of all three units. A route score is a similarity, never a probability of eligibility. No special creative veto changes this result.
6. policy.allocate uses ordinary ranked allocation here. agent.solve constructs funded, left, allocations and metrics. Decision metrics include losing alternatives. comparisons.analyze finds no completed study here. quote finds the signed test price. need_test requests a proposal. proposed_edit selects the dresser eligibility line. proposal sets the comparison and prices it against the remaining $51.
7. agent.diagnostics and creative.benchmark add applicable explanations. The agent builds five JSON arrays, an ID, a cash balance and rationale. SCHEMAS validates each object. It checks the budget identity and funded options, returns the plan plus a trace with candidates, observations, reasons and tool calls.
8. main.as_csv serializes compact cells. run attaches usage, run ID and row hash, writes a checkpoint, parses the final CSV back, checks order and digests and replaces files individually via evidence.atomic. evaluation/main.py then audits the saved outputs via a separate command. One atomic file replacement does not make the entire set a transaction.

## 04 / What the models actually decide
**No generative LLM ran during scoring.** Codex assisted development. The deployed text model is sentence-transformers/all-MiniLM-L6-v2, an encoder. Models.encode uses attention-mask-weighted mean pooling and L2 normalization. For normalized vectors the dot product is cosine similarity. MiniLM truncates at 320 tokens in this code, CLIP at 77. There are no chat system prompts for scored reasoning.

**Text prompts.** models.ROUTES has playback, art, copy, audit, comparison and benchmark. The art prototype reads “Inspect visual artwork, placement approval, image detail, brand or product shown in the creative.” The audit prototype reads “Reconcile qualified outcomes, eligibility, rates, reporting date, costs and limits.” route returns the top two. Art and playback can add visual work. Copy can enrich citations. A comparison label does not itself run a trial. Required tests, notes and segments can force inspection independent of the route.

**Recommendations.** creative.semantic_edit scores finite alternatives by dot product. proposed_edit also has literal EDITS, DRAFT and PEER_IDEAS rules and a keyword sanity fallback. For case_82 the draft rank was index 1 at 0.78091. For case_50 the dresser edit comes from a pattern. The latter is templated. In evaluate_art a generic copy check combines embedding similarity with 0.35 per lexical overlap plus specific rules. That score is heuristic.

**Vision and computation.** Xenova/clip-vit-base-patch32 uses separate quantized ONNX text and image encoders. PAIRS and GENERAL contain visual hypotheses. RapidOCR reads text selectively. A model can change eligibility through creative.decide. Models never directly assign a dollar amount, create a SQL statement or establish statistical significance. Evidence, policy and comparison functions do that arithmetic.

## 05 / Defend the design choices
**Documented decisions.** log.txt records local model setup, stalled model downloads, actual sample comparisons and subsequent reviews. ENGINEERING_REVIEW.md documents replacing shared-cap greedy allocation with flow. The controller keeps IDs and arithmetic inspectable, avoids metered inference and allows isolated replays. The price is brittle language coverage and a narrowly curated visual vocabulary.

**Alternatives to discuss as proposals.** A general multimodal LLM could interpret unfamiliar instructions but still needs schema checks and evidence validation. SQL alone handles dated records well but cannot verify which screen appears in a cut. A mixed-integer solver could unify bundles, binary reservations and multiple shared constraints at the cost of another dependency and solver testing. No controlled head-to-head trial of these alternatives is documented. Avoid claiming a measured advantage.

## 06 / Eight databases and the correct unit of analysis
Tools.__init__ creates an in-memory SQLite connection, validates file stems, attaches release databases with mode=ro and sets query_only. Briefs are indexed by embedded campaign ID. Tools.get binds values. The table names used by the reports helper come from fixed internal calls. Several tables are referred to without schema prefixes, relying on unique release table names.

- case_scopes → delivery_report via scope_id → ads via ad_id. Filter by case, campaign and delivery_date ≤ as_of. The scope carries audience, geography, platform and eligibility. The delivery carries spend. The ad carries copy, source and media.
- outcome_reports, secondary_reports, ab_tests and video_segment_metrics are read separately by delivery_id with reported_on ≤ as_of. A direct join of two outcomes to three secondary rows would create six spend rows. Resolve each stream first.
- ad_limits is keyed by scope_id and ad_id with both publication and effective dates checked. An ad cleared in one scope cannot inherit that limit in another.
- Peer retrieval uses a separate path for null-case scopes and peer-source ads of the campaign. Named references can be local. benchmark compares event, exposure, windows and audience dimensions. A peer can inform a creative idea without becoming a buying candidate.

## 07 / Time, duplicates and missingness
Distinguish when a delivery ran, when a report was published, when its count settles, when a price takes effect and when the client needs the decision. Only as_of governs current knowledge. The booking deadline can make waiting sensible without making a later count knowable today.

snapshot keeps outcome-stage matches to success_event and excludes operational-dashboard definitions by prefix. visible_counts drops later publications and masks an unsettled count or numerator. latest selects the highest effective date then report date, rejecting conflicting records at the top tie. It does not add successive cumulative totals. The chosen latest report can remain pending. The algorithm cannot reconstruct individual household identities from aggregates.

candidates rejects repeated delivery IDs, mixed assignments and recognized incompatible cohorts. Option.assess aggregates compatible deliveries, preserves unknowns and withholds a secondary result if window lengths conflict. Separate deliveries can still contain the same people if the upstream ledger is wrong. The signed definition filter is vocabulary-dependent. A general semantic contract for every conceivable reporting definition is absent.

## 08 / Compute metrics without losing the denominator
Let S be historical ad spend in dollars, N confirmed qualifying outcomes, G secondary numerator, D the independently reported denominator and V unit contribution after incentive. Internally spend and caps are integer cents. Decimal handles prices. num rounds output values to five decimal places.

- cost_per_outcome = S/N when N > 0. A confirmed zero remains a count of zero and its CPA is undefined. A pending count remains null. Ranking uses N/S because higher yield is better.
- max_confirmed_outcomes displays N for history. For a fixed price P, forecast floor(P × N/S). Historical counts remain in trace inputs. Whole reservations are indivisible.
- net_value = N × V − S. Spec.value resolves visible dated terms, then a note or supplied unit value, less the incentive. For divisible spend rank by net per historical dollar. For a reservation compare projected whole-count net after price. Unsupported or nonpositive value blocks spend.
- Secondary percent = 100 × G/D. Use the sum of numerators over the sum of compatible denominators. Spec.passes compares 100G with limit × D using the supplied direction, inclusive of equality. Zero denominator gives unknown. A lower-bound attendance rule needs ≥. A rejection ceiling needs ≤.
- Pending evidence ordinarily prevents funding. An explicit worst-case audit can use known failures plus every unresolved item, with fixed denominator. case_642 cleared at 2/100 worst case. This is a bound, not an observed final rate.

## 09 / Explain the allocator at a whiteboard
For placement i let xᵢ be additional integer cents, b the remaining budget in cents, cᵢ the placement ceiling, Mₛ the scope ceiling and H a shared ceiling for a named ad group. Let rᵢ be outcomes per dollar or net dollars per dollar. The divisible objective is maximize Σ rᵢ xᵢ / 100, subject to these restrictions.

- 0 ≤ xᵢ ≤ cᵢ and xᵢ = 0 for any blocked option.
- Σ xᵢ ≤ b. For each scope s, Σ within s ≤ Mₛ. For the shared group, Σ inside the group ≤ H.
- Unallocated = b − Σ xᵢ. The upper bound allows a hold. When capacity K is given in outcomes, the code additionally caps cents by floor(K × historical cents / N).

**Ordinary buys.** allocate orders by descending rank then ad and scope. With constant returns and disjoint scope caps, moving a feasible cent to a higher yield improves value. Maximizing qualifying yield with these spending rules is a policy choice. Minimizing a bare average CPA without a volume objective could lead to spending almost nothing. There is no learned saturation curve.

**Shared group.** split builds budget → shared → scope → spent, plus budget → scope for unrestricted options. Candidate edges have negative Fraction(rank) costs. The rank was first computed in Decimal. Repeated edge relaxation finds an improving path, sends its bottleneck and adds reverse capacity. It stops when no negative-cost path remains or cash runs out. Reverse edges permit exchanges.

**Numerical counterexample from tests/test_agent.py.** Budget $20. Markets X and Y each permit $10. Ads A and B share $10. A in X yields 10 per $10, B in Y yields 9, unrestricted C in X yields 8. Greedy takes A, exhausting both X and the group. The better plan takes C in X and B in Y for 17. The residual path adds C, reverses A and adds B, gaining 8 − 10 + 9 = 7. These are synthetic test values, not a measured campaign lift.

**Other branches.** For fixed buys, allocate ranks feasible complete bookings and stops after one. This is appropriate for an at-most-one choice. It is not a general knapsack algorithm. portfolio explicitly checks each singleton, both singles together and the exclusive bundle. It compares feasible projected volume then lower cost, aggregates account counts before checking rates, applies a market cap only when specified and can leave a local verdict null. Multiple independent shared groups are rejected by Spec.read.

## 10 / Completed experiments and future designs
comparisons.analyze groups assignment rows by comparison_id then arm_id. It requires two arms and distinct delivery IDs, compares copy, media, served intervals, targeting, platform, dates and spend, and reads held-fixed metadata. Option(group).assess recomputes compatible arm economics from counts. For recognized weak assignments with multiple deliveries it gives separate observations, withholding a pooled unique-outcome claim. Read the sorted arms before interpreting B−A.

randomized screens assignment wording including negations. Isolation requires evidence of randomization, common audience, placement and offer, and one supported change. A whole-asset or played-window swap is treated conservatively. A measured gap is descriptive. No p-values, confidence intervals, uplift estimator or formal power calculation were produced. Allocation happens before the completed narrative. Assignment checks can already restrict a candidate, but a comparison finding is not fed back into a second optimization.

agent.need_test combines explicit wording, a priced quote, conditional settled zero and known assignment problems. proposal specifies fresh distinct subjects, 1:1 assignment, a single edit, controls, a settlement rule and retaining A if unclear. quote checks two media floors plus a single setup fee or a signed total. Parallel arms need ceil(subjects per arm / daily throughput per arm) delivery days, then review days. Insufficient unique capacity can make fits_deadline false even when the calendar alone fits. Unknown prices stay absent. A proposed experiment never spends today’s money.

If challenged on statistical rigor, propose preregistering the randomization unit, baseline rate, minimum detectable effect, alpha, power, stopping rule, attribution and guard noninferiority margin. For CPA, use assignment-level spend and outcomes and a ratio-aware interval or bootstrap at the assignment unit if those data become available. Neither a quote for 15 users nor a minimum conversion rule establishes power.

## 11 / How to defend a frame
models.bounds uses the first segment start and last end. decode samples PyAV presentation times in the half-open interval, including offsets of 200, 650 and 975 ms, fractional positions, segment midpoints and selected scene changes. A change is a mean absolute thumbnail difference above 38. Sampling stops at 24 frames. Without a served end the normal PyAV path targets up to eight seconds. The OpenCV fallback uses a different ceiling of 60 seconds. Segment overlaps are rejected but gaps inside the outer interval deserve a separate check.

Stills use RGB and a null timestamp. inspect letterboxes thumbnails into 224 × 224 input, normalizes channels, batches at most six frames and compares normalized 512-dimensional outputs with CLIP text vectors. For paired labels the signed margin is first similarity minus second. The selected frame can be cue-specific. Its margin, mean margin and peak margin have different meanings. The overall score can come from another frame. A high similarity cannot establish a particular piece of small text.

ocr can target a sampled frame or the upper 76% of a still where the signed crop is allowed. It resizes to width 1,000 and keeps recognized words above 0.65 confidence. evaluate_art uses checks for editions, flavors, address markers and CTA restrictions. verify_view validates asset, labels, scores, timestamp membership and interval. agent.segment_readout computes CTA clicks per 100 starting playbacks. A click rate motivates a test and does not measure incremental conversions. No audio analysis.

## 12 / Hallucinations, prompt injection and trust
There is no execution path from an ad sentence to arbitrary code or SQL. The typed request controls amounts. Model outputs must be finite, correctly shaped and linked to known assets. Strict Pydantic records reject extra fields and nonfinite values. Evidence ledger keys are request, brief, ad, delivery, scope, report, test and limit IDs as applicable. The audit checks references against original inputs.

A real attack was padding an instruction with approval words to raise lexical overlap. evaluate_art rejects recognized override language with a score of −10 during clearance. This regex does not screen every possible copy pathway. A paraphrase, OCR error, misleading visual hypothesis, wrong source or unrecognized negation can survive. A valid citation also does not guarantee the sentence follows from it. Restricting the output vocabulary reduces exposure but cannot prove truthful interpretation.

## 13 / Independent evaluation and mutation testing
evaluation/main.py calls evaluate, worked, mutations and reporting helpers. evaluation/audit.py parse shares schemas, while Audit.__init__ independently scans each table into per-key indexes. Audit.inspect checks row and trace linkage, source ownership, visibility, budgets, metrics, comparisons and better feasible choices. Audit.portfolio and Audit.price independently check special buys and test feasibility. It does not call the planner or independently rerun vision. Shared schemas, repeated assumptions and recorded visual judgments create correlated failure risks.

Results on the production run were 345 PASS, 155 REVIEW, zero FAIL. Reviews covered 66 creative, 57 benchmark, 14 multi-delivery and 22 projection flags. Their sum of 159 exceeds 155 because flags overlap. The 37 worked plans matched allocations and balances, 270 reference metric pairs and 752 reference IDs. The sample report also lists 256 extra metric pairs. Reference coverage does not mean identical outputs or unseen accuracy. The worked examples influenced development. Scored execution excluded sample_output.csv.

For mutation testing start with a passing control, copy plan and trace, introduce one fault and require an explicit audit error. tests/mutate.py bypasses the row-hash shortcut to exercise semantic checks. Examples in the report include wrong start date, reversed objective and synchronized price edits. The seven original checks, 14 review checks and 40 reliability mutations were all detected after fixes. RELIABILITY_REVIEW.md records 17/40 → 40/40 on the last set, and 25/50 → 50/50 adversarial agent fixtures. An expected rejection can pass a safety test while still stopping the job. The 54 unittest methods are a separate count with nested subtests. Do not add these numbers into a single accuracy score.

## 14 / Runtime, cost and recovery
Run ae8e47efb59a401a89e0d5784a607782. The reports give 101.1 seconds active for 500 requests, approximately 4.95 requests per active second. PRODUCTION_RUN.md distinguishes process time from active time. This one local run is not a latency guarantee.

- MiniLM on CUDA ran 90 batches with 38,664 text tokens. CLIP text ran 45 with 1,017. CLIP vision ran 141 with 475 image inputs. RapidOCR ran 10 with 10 inputs. Totals are 286 invocations, 39,681 input tokens, 79.362 per case on average, 485 image inputs, zero generated tokens and $0 metered inference. These counts exclude hardware, power, development and sample work. Repeated frames need not be unique assets.
- Tokens are nonpadding attention-mask sums including special tokens. The first computing case is charged for a shared batch. Text, CLIP text, vision and OCR hits were 594, 525, 477 and 16. Text cache keys include the exact ordered tuple. Vision keys include content hash, outer window, segment boundaries and CLIP revision. OCR keys use path, crop, bounds and target time. Do not claim every cache uses a content hash.
- Requests run serially. Torch has three CPU threads and seed 11. ONNX uses three intra-op threads and one inter-op thread for CLIP. fetch_models.py has separate thread pools for files and ranges and bounded retries for transfers including 408 and 429. These are setup routines. No remote inference rate limit was encountered.
- main.run retries solve once after 0.5 seconds for ValueError, OSError or RuntimeError. A repeated exception aborts. Preparation and initialization outside that loop have different failure paths. No scored retry occurred. Retrying a deterministic bad contract is unlikely to fix it.
- fingerprint includes top-level code files, release inputs, model files and selected package versions. --resume loads matching progress and per-case checkpoints, verifies run, case and row digests, and preserves usage. Progress is updated after the first case, every 25 indices and at the end. A process restart can lose in-memory reuse. Hashes detect accidental mismatches, not malicious coordinated rewrites.

## 15 / Tell one genuine failure story
“During engineering review, the original greedy allocator matched 391 of 400 tiny exhaustive allocation problems. It could spend a scarce group allowance in a market that also had an unrestricted substitute. I can demonstrate the failure with a $20 example. The fix was to give the solver reverse edges, allowing it to undo an earlier choice and use the scarce allowance elsewhere. The same oracle then matched 400 of 400. That test covers this constraint family. It does not establish optimality for arbitrary groups or a live increase in ROI.”

Source anchors are ENGINEERING_REVIEW.md and tests/test_agent.py test_exhaustive_allocation_oracle, seeded with 110. The documented change in actual booked dollars came from creative clearance in case_268. Do not attribute that reduction to the flow fix.

## 16 / Scaling to one million requests — proposed design
One million is 2,000 times this run. Naively multiplying 101.1 seconds by 2,000 gives about 56.2 hours. This is a sizing thought experiment, not a benchmark. New media diversity, cold caches, skewed request complexity and storage change throughput.

1. Freeze a versioned input snapshot and assign an idempotency key from case, cutoff, input version, model revision and policy version. Replace repeated per-delivery queries with indexed bulk reads or partitioned tables. Keep publication and settlement filters per request. A global latest row would leak.
2. Partition independent cases across workers with separate read-only connections. If accounts share real money across requests, serialize reservations per account or jointly optimize and transact against one ledger. Splitting by case alone could double-spend.
3. Batch text and vision independently. Cache neutral features in a bounded store by content, preprocessing version, interval and weights. Re-evaluate eligibility per case. Use backpressure and batch timeouts. Measure cold and warm throughput before choosing a fleet.
4. Stream output shards and trace records instead of retaining all rows in StringIO and history. Reconcile IDs, digests and usage, then publish one manifest. Quarantine invalid cases for repair while blocking publication of an incomplete final batch. Keep audit data partitioned too.

## 17 / Deployment, monitoring and rollback — proposed design
Package immutable application and model versions. Run read-only with scoped media access and no ad-platform write credentials. Use a scheduler, worker queue, independent audit job, human approval and a versioned output store. Before rollout, shadow a previous approved policy against the same frozen snapshot. Compare allocation deltas by cause, guard failures and review volume. Canary by account where budgets are independent.

Track case latency, queue lag, retry and abort rates, tokens, image calls, cache hits, missing evidence, settlement lag, cap utilization, spend held, citation errors and review rates. Treat any ledger violation or future citation as a publication blocker. Compare guard rates and CLIP margin distributions by placement and language with a historical baseline. Evaluate forecast error only on settled cohorts. A rise in holds could reflect new policy or delayed data rather than model drift.

For rollback, pause publication, preserve failed artifacts, restore known-good code, weights and parser configuration, replay the frozen snapshot and re-audit. Retracting a recommendation and reversing a live spend are different operations. This agent only writes recommendations.

## 18 / Weaknesses an interviewer should uncover
- **Generalization.** Literal strings in Spec.read, quote, PAIRS and EDITS cover this release. proposed_edit even includes a Kangoo-specific still concept. There is no case-ID answer lookup in the allocator. There is substantial domain-specific engineering. Evaluate on held-out brands and paraphrased clauses before claiming generality.
- **Creative precision.** The best of two imperfect labels can still be wrong. A positive margin has no calibrated reliability guarantee. Special frame selectors and English-centric rules may miss cues. Require manual review or calibrated abstention on unfamiliar examples.
- **Inference and uncertainty.** Constant marginal yields ignore saturation, seasonality and sample uncertainty. A signed quote makes cost knowable, not response. Add sensitivity bounds, historical backtests and controlled validation before authorizing spend.
- **Evaluation leakage.** Samples guided changes, so sample agreement is a regression check. Independent mechanics do not verify every phrase or pixel. A blind reviewer and held-out challenges would add evidence.
- **Scope.** One shared group, specific offer grammar and supported months in quote are deliberate boundaries. No multi-account transaction manager, distributed workers, continuous monitoring or automated rollback currently exist.
- **Language in outputs.** A proposed edit can say “approved cue” while the rollout is held. Explain it as conditional on clearance and acknowledge the wording should be clearer. A dated quote may specify a different review period from historical metrics. Escalate that ambiguity before an actual launch.

## 19 / Five decisions you can reconstruct on paper
Each example below uses production output.csv, the original request and SQLite source rows. The trace candidate inputs are [historical cents, qualifying count, secondary numerator, secondary denominator]. Trace used and cap are cents. The CSV uses dollars. Use the expandable evidence under each case to check the precise wording.

### A · case_164 / Why the latest visible number can be wrong
IKEA, campaign_01, January 29, 2026. Trace line 99. PASS. Count one eligible fulfilled kit request per household in seven days.

- delivery_923 for ad_01 in scope_400 spent $111.83. outcome-report_1879 on Jan 26 gives 23 signed requests. outcome-report_5212 on Jan 29 gives 27 rolling submissions with repeats and pending checks. outcome-report_1882 on Jan 30 replaces the signed total with 13. Only 23 is valid for this buy. The later correction is visible here for retrospective debugging only.
- $111.83 / 23 = $4.86. secondary-report_992 gives 12/129 = 9.30% rejected. delivery_924 for ad_05 spent the same, with 17 from outcome-report_1881, giving $6.58 and 10/104 = 9.62% from secondary-report_993. Both pass 12%. delivery_925 has 28 but scope_401 is excluded.
- **Final** ad_01 / scope_400 gets $120. Retain $0. If the cutoff moved to Jan 30 and all else stayed equal, $111.83 / 13 = $8.60 and the ranking would flip. That is a counterfactual calculation.

### B · case_82 / When leaving cash is optimal
Cursor, campaign_29, October 6, 2026. Trace line 37. PASS. The event is a first submitted review after the assigned change passes tests.

- delivery_2376, outcome-report_4988 and secondary-report_2387 give $407.45 / 80 = $5.09 and 60/660 = 9.09%. delivery_2377, outcome-report_4990 and secondary-report_2388 give $407.45 / 50 = $8.15 and 36/344 = 10.47%. Both meet the 12% ceiling.
- The October 5 group limit of $110 replaces $133. ad-limit_490 caps ad_135 at $72, ad-limit_491 caps ad_136 at $53. ad-limit_492 was published on Oct 6 but takes effect Oct 10. Its $125 cannot be used.
- **Final** ad_135 / scope_1381 gets $72. ad_136 / scope_1382 gets min($53, $110 − $72) = $38. Retain $125 − $110 = $15. The proposal moves a passing result before the demo preview. The draft question says it awaits approval. No rollout money goes to that edit. The proposal uses the funded base, so clarify which ad the client means by “second variant” before launch.

### C · case_59 / Fewer orders, higher net
CHAGEE, campaign_22, July 24, 2026. Trace line 17. REVIEW for projection. One full $135 Los Angeles booking is allowed. The request changes the brief’s cost objective to net contribution.

- delivery_832 / ad_101 has 160 fulfilled orders on $1,024.20 from outcome-report_1668. At $135, floor(135 × 160 / 1024.20) = 21. ad-limit_737 gives $9.20 before a $0.55 incentive. Projected net = 21 × $8.65 − $135 = $46.65. secondary-report_901 gives 60/970 = 6.19%.
- delivery_831 / ad_102 has 220 orders on $1,024.20 from outcome-report_1666. Forecast 28. ad-limit_739 gives $6.30 before incentive. Net = 28 × $5.75 − $135 = $26.00. secondary-report_900 gives 47/799 = 5.88%. Both pass 8%. The 270 orders in scope_341 are ineligible. The July 25 finance revision is future evidence.
- **Final** ad_101 / scope_340 gets $135. Retain $0. A sensitivity check you can do aloud is that 19 orders yield $29.35 and 18 yield $20.70. Holding the rival at $26, the choice flips at 18. This arithmetic illustrates uncertainty and was not a model-produced interval.

### D · case_50 / Cheaper is ineligible, affordable is not booked
IKEA, campaign_01, January 27, 2026. Trace line 11. PASS. Budget $166. Each historical row spent $91.

- NYC delivery_750 / ad_01 has 21 (outcome-report_1499), CPA $4.33 and 4/48 rejected (secondary-report_819), 8.33%. Chicago delivery_751 / ad_05 has 15 (outcome-report_1501), $6.07 and 4/45 (secondary-report_820), 8.89%. NYC delivery_752 / ad_05 has 28 (outcome-report_1503), $3.25 and 8/56 (secondary-report_821), 14.29%. Only the last breaches 12%.
- ad-limit_10 gives $47 for NYC, superseding $91. The $42 revision becomes visible Jan 28. Chicago can take $68. **Final** ad_01 / scope_287 gets $47 and ad_05 / scope_288 gets $68. Retain $51.
- Test eligibility wording first against the current opener. Equal spend, destination, offer, CTA and audience. Two $22 media amounts + $6 once = $50. At 15 needed, 34 available and 18/day per arm, parallel delivery takes one day. Jan 28 day zero + 1 + 2 signed reporting days = Jan 31. The stored flags are true for budget and deadline. The proposal also mentions a historical three-day window. If three full days after delivery were required, readout would be Feb 1. Confirm the signed two-day schedule governs before promising readiness. The unallocated CSV value stays $51.

### E · case_268 / Why the numerical winner was held
GitHub, campaign_30, November 13, 2026. Trace line 185. REVIEW for creative clearance. ab-test_268 assigned mutually exclusive users. The same master video ran in different windows. Both arms spent $419.46.

- Arm 01 is ad_203 / delivery_2123, [8.700, 11.600) seconds. outcome-report_5239 gives 64, CPA $6.55. secondary-report_2171 gives 24/294 = 8.16%. Arm 02 is ad_202 / delivery_2122, [2.700, 6.200) seconds. outcome-report_5238 replaces 66 with 47, CPA $8.92. secondary-report_2170 gives 25/305 = 8.20%.
- Both clear 12%. Arm 01 saw 17 more outcomes or 17/47 = 36.17% more at equal spend. Sorted B−A is −17, +$2.37 CPA and about +0.03 percentage points from unrounded rates. The footage changed as a package. No individual screen element earns causal credit.
- The brief needs an automation setup dialog with trigger fields. ad_203 shows the wrong cue. For ad_202 at 4.533 s CLIP favors the generated-notes label. The dialog margin is −0.04802 and the peak is still −0.02431. Green covers 0.478% of the lower half. A color cue cannot verify trigger fields. The third delivery is outside scope.
- **Final** no bookings, $130 retained. The suggested tighter crop needs a verified source before testing. ENGINEERING_REVIEW.md records this as the single changed scored buy during that review. The hold may sacrifice a valid placement. No observed revenue gain is claimed.

## 20 / Rehearsal plan
For a 30-minute rehearsal use 0–2 minutes for the pitch, 2–7 for architecture and temporal evidence, 7–13 for the optimizer, 13–18 for the visual case, 18–22 for experiments, 22–26 for audit and the failure story, and 26–30 for scaling and limitations. This is a practice allocation, not a prediction of the interview format.

Answer a question in four moves. Give the decision, identify its source, show the arithmetic or control, then state one thing that could invalidate it. Try each question before revealing the answer. Follow-ups are deliberately harder.

### Architecture and AI

#### 1. Where does the agent exercise judgment if the sequence is scripted?

creative.decide selects optional inspections from the route and required evidence. Visual clearance can disqualify the initial favorite. agent.solve then selects a funded or fallback base for a proposal. It is bounded orchestration.

**Follow-up** Which step can change spending without changing a single historical count?

#### 2. What exactly did the LLM write during inference?

There was no generative LLM in scoring. MiniLM encoded text, CLIP scored visual descriptions, OCR extracted strings and code assembled plans. Codex helped develop the implementation.

**Follow-up** What evidence in usage_report.md supports that answer?

#### 3. Which text is actually a model prompt?

ROUTES contains six reference sentences. PAIRS provides competing CLIP descriptions. DRAFT and PEER_IDEAS contain candidate edits. These are inputs to similarity models, while Python formatting supplies the final prose.

**Follow-up** Give one case where an edit came from a literal rule.

#### 4. What if the router picks the wrong two categories?

Required notes, assignments, video segments and explicit triggers can force inspection. Numeric retrieval runs regardless. Optional visual inspection can still be missed or wasted.

**Follow-up** How would you measure missed mandatory evidence separately from wasted calls?

#### 5. Why use cosine similarity and what does 0.78 mean?

Models.encode normalizes each vector, so a dot product measures direction similarity. In case_82 the chosen draft scored 0.78091. That is a ranking signal with no calibrated probability meaning.

**Follow-up** How could a negated instruction still rank highly?

#### 6. Why not use a general multimodal chat model?

Closed labels and structured calculations reduce unconstrained financial claims and support local replay. They reduce coverage of novel cues. No comparative benchmark establishes which architecture would win.

**Follow-up** Which component would you replace first on unfamiliar brands?

#### 7. What is the difference between campaign context and buying authority?

Tools.collect logs the brief goal and request objective. Spec.read gives the specific request authority for the current buy. case_59 uses net despite a cost-oriented campaign brief.

**Follow-up** Which explicit contradiction makes Spec.read stop?

#### 8. How could you prove that sample answers were unnecessary at runtime?

main.run reads scored requests and fingerprints release inputs. A clean extracted run without sample CSVs reproduced the CSV exactly. The development log still shows that worked examples informed design.

**Follow-up** Why does that reproduction fail to establish out-of-sample generalization?


### Evidence and time

#### 9. What is the grain of a row in each phase?

delivery_id identifies historical spend. A report is a dated observation about that delivery. Candidates group ad_id and scope_id. The published CSV has one plan per case_id.

**Follow-up** What breaks if an ad ID is used as the only key?

#### 10. Show a join bug that would silently inflate spend.

Two cumulative outcome reports joined to three secondary rows produce six copies of a delivery. Tools.collect resolves each per-delivery stream separately before Option.assess sums spend.

**Follow-up** Why would SUM(DISTINCT spend) also be wrong?

#### 11. Why is the newest report sometimes the wrong one?

case_164 has a Jan 29 operational rolling count of 27 and a Jan 26 signed household count of 23. snapshot filters stage, event and definition before latest. Jan 30’s signed 13 is future information.

**Follow-up** Would every operational synonym be recognized by this filter?

#### 12. What if the latest visible record settles tomorrow?

visible_counts masks the outcome count or secondary numerator. mature can preserve pending. A known denominator is not permission to infer zero. A later deadline cannot make the value known today.

**Follow-up** Would you fall back to an older settled snapshot automatically?

#### 13. What if two revisions tie on the same effective and reported dates?

evidence.latest rejects conflicting top records. Identical copies select just one. The separate audit latest function sorts and picks a record, so tie behavior is not equally strong there.

**Follow-up** What source field would permit deterministic revision ordering?

#### 14. Can an already announced price still be unusable?

Yes. ad-limit_492 was published Oct 6 but effective Oct 10. case_82 uses the $72 limit active Oct 5. Both dates must pass the cutoff.

**Follow-up** Why use effective date first when ranking eligible limits?

#### 15. How do you prevent a competitor from receiving spend?

Peer retrieval uses a separate list. Option.assess also requires campaign ownership and the requested campaign ID. benchmark can reference the peer’s idea while warning about mismatched exposure.

**Follow-up** When is a historic client delivery a legitimate reference?

#### 16. What does the system do when an ad has two deliveries?

candidates checks delivery uniqueness, trial membership and recognized cohort incompatibility. Option.assess sums compatible counts and spend and withholds conflicting guard windows. This depends on trustworthy upstream identities.

**Follow-up** How would you detect repeat users without person-level IDs?


### Metrics and optimization

#### 17. Why can’t the qualifying count be the guard denominator?

The measured populations differ. case_50 NYC ad_01 has 21 successes but 48 reviewed requests and four rejections. Dividing by 21 would reverse the decision incorrectly.

**Follow-up** What would an equally weighted average of market rates assume?

#### 18. Can a zero be good, bad and unknown?

Zero failures over a positive denominator can pass. Zero outcomes leaves CPA undefined. Zero denominator leaves the secondary rate unavailable. A blank count is not a zero.

**Follow-up** How does a confirmed zero change a conditional test request?

#### 19. Why compare counts before rounding?

Spec.passes compares 100G against limit × D with Decimal. Display rounding can make a slight breach look equal. The exact operator determines which side passes.

**Follow-up** What is the maximum integer failure count at 12% of 56?

#### 20. What makes a partially reviewed population spendable?

Only an explicit supported worst-case instruction with a known fixed denominator. Add all open items to confirmed failures and require that upper bound to pass. case_642 reached 2/100 worst case.

**Follow-up** What happens if the denominator itself can grow?

#### 21. Why not simply buy the cheapest CPA?

The policy maximizes incremental qualifying yield subject to guardrails and caps. In case_50 the $3.25 option breaches the rejection ceiling. A cheap but blocked edge contributes no spend.

**Follow-up** Would constant yield remain credible if the budget grew 100 times?

#### 22. How is remaining outcome capacity converted to a dollar ceiling?

For capacity K and observed N on S cents, Option.assess uses integer floor of K × S / N. This estimates room at historical yield. A stated capacity of zero closes the option.

**Follow-up** Does this guarantee the realized number of outcomes stays under K?

#### 23. Prove the simple greedy rule in its supported setting.

For divisible positive yields under a total budget and disjoint scope ceilings, a lower-yield cent can be replaced by a higher-yield feasible cent. Sorting saturates beneficial opportunities in that order. Cross-cutting constraints can defeat that exchange.

**Follow-up** Give the smallest crossing-limit example you can draw.

#### 24. Walk through the residual path that fixes the greedy bug.

From budget add unrestricted C in X, reverse shared A out of X, then use that shared capacity for B in Y. The net objective change for $10 is 8 − 10 + 9 = 7. Final outcomes are 17 in the synthetic fixture.

**Follow-up** Why does the shared edge not need another $10?

#### 25. Why does split stop at a nonnegative path cost?

Candidate costs are negative yields. An improving path has negative total cost after accounting for reversals. The budget is an upper bound so there is no requirement to send unhelpful flow.

**Follow-up** How would a contractual minimum spend change the model?

#### 26. Why does the fixed allocator stop after one booking?

The supported request describes mutually exclusive reservations. The branch compares complete feasible bookings then breaks. Multiple independent indivisible bookings would need a different search.

**Follow-up** Construct a knapsack example where ranking by largest individual net fails.

#### 27. How can 21 forecast orders beat 28?

In case_59 each ad_101 order contributes $8.65 after incentive against $5.75 for ad_102. Subtracting $135 gives $46.65 versus $26. The observed cancellation rates both qualify.

**Follow-up** How many orders would make the winner lose if the rival stayed at $26?

#### 28. Why can a funded market show a null local pass?

portfolio can enforce an account-only rule. case_293 passed at 4/40 combined. A null local verdict avoids falsely imposing a per-market threshold. case_442 also had a local ceiling.

**Follow-up** Why sum installs before dividing rather than averaging percentages?


### Experiments and causality

#### 29. How does the A/B workflow distinguish treatment from correlation?

analyze reconstructs assigned arms, cross-checks observed changes and looks for credible randomization, common audience, placement and offer. Bundled changes receive only package-level interpretation.

**Follow-up** What causal assumption remains untestable from this ledger?

#### 30. What is the sign of the effect in case_268?

Sorted arm_02 minus arm_01 is 47 − 64 = −17 outcomes and about +$2.37 CPA. Saying arm_01 recorded 36.17% more uses arm_02 as the denominator.

**Follow-up** Why is that percentage not a statistically established lift?

#### 31. What if a trial replenished a treatment roster with repeat shoppers?

assignment_issue detects supported warning phrases. Weak multi-delivery arms receive separate batch observations. Unique pooled lift and clearance are withheld. Recognized compromised treatment can be blocked.

**Follow-up** How would household-level randomization change your audit?

#### 32. Could the recommended test be underpowered even if it fits?

Yes. quote checks signed cost, roster capacity and dates. A commercial minimum is not a statistical power calculation. Baseline risk, effect size, power and error tolerance are needed.

**Follow-up** What is the experimental unit for the IKEA eligibility test?

#### 33. Why did case_50 leave $51 when the test costs $50?

The two rollout allocations consume $115 of $166. The experiment is proposed separately. Its two $22 floors and $6 fee fit with $1 spare. The output keeps the full $51 available.

**Follow-up** What ledger change would be required once the experiment is actually approved?

#### 34. Defend the January 31 readout against the three-day warning.

The signed slot explicitly uses Jan 28 as day zero, one delivery day and two review days. The template also cites three days from history. The flag follows the signed schedule. Verify the applicable SLA before launch.

**Follow-up** What is the conservative result date if review requires three full days?


### Creative evidence

#### 35. How do you know a cited video timestamp was actually served?

bounds and verify_view compare the selected sampled millisecond with the linked asset and half-open outer playback window. Internal gaps remain a limitation. The same asset can have different playable windows.

**Follow-up** How would you reject a timestamp inside a gap?

#### 36. Why preserve the entire image instead of center-cropping it?

Letterboxing at 224 pixels preserves peripheral prices, labels and footers. It can also shrink small text, so selected cues receive OCR on a separate larger rendition.

**Follow-up** How is an approved top-76% crop different from model preprocessing?

#### 37. What is the difference between CLIP margin and peak margin?

margin compares labels at the chosen frame. peak_margin is the maximum difference across sampled frames. The chosen frame may be selected by a cue-specific rule. A peak elsewhere cannot support the reported timestamp.

**Follow-up** What does a negative margin at every sampled time imply?

#### 38. Why hold $130 when the model sees a green control?

case_268 requires specific setup fields. At 4.533 seconds the field evidence is insufficient and CLIP favors notes. Color alone has low specificity. The hold is conservative and might reject a valid ad.

**Follow-up** What additional evidence would reverse the decision?

#### 39. How might an ad manipulate this system without executing a command?

It can repeat approval words to influence lexical overlap or embedding similarity. evaluate_art blocks recognized override phrases. Copy and OCR remain untrusted data. The finite regex leaves paraphrase risk.

**Follow-up** How would you measure false rejection of benign copy?

#### 40. Why is a valid model response still insufficient evidence?

verify_route and verify_view enforce shapes, labels, scores and provenance. These checks cannot prove the label describes the pixels or that the inferred cue satisfies the client. Separate semantic review is needed.

**Follow-up** What independent ground truth would you collect for clearance accuracy?


### Evaluation and operations

#### 41. What exactly makes the evaluator independent?

Audit builds separate raw-table indexes and reconstructs financial and temporal facts without calling solve or allocate. It shares schema helpers and uses recorded creative scores. It is an independent calculation path with shared assumptions.

**Follow-up** Which systematic error could pass both implementations?

#### 42. How do you avoid a meaningless mutation score?

Start from a passing control, deep-copy plan and trace, require a real change and call Audit.inspect on parsed objects. A semantic rejection counts. A crash or simple whole-file hash mismatch is not the test.

**Follow-up** Give an example where both the trace and plan must be mutated.

#### 43. Why do 159 review flags yield only 155 reviewed cases?

Flags can overlap. The final report assigns one verdict per request. The counts do not tell us exactly which combinations overlap without examining rows.

**Follow-up** Would zero failed plans imply 100% marketing accuracy?

#### 44. What do the 37 samples prove and what do they miss?

They support regression consistency on reference allocations, 270 metric pairs and 752 citation IDs. Extra rows exist. Presence of a creative recommendation does not measure the usefulness of its wording.

**Follow-up** How would you design a blind benchmark for novel request structures?

#### 45. How were 500 requests served with 286 model calls?

Invocations count batches, not cases. MiniLM pre-encodes questions in groups up to 16. Vision processes up to six frames per batch. Neutral features are reused. The call totals are 90, 45, 141 and 10.

**Follow-up** Why can one request appear to consume an entire batch of tokens?

#### 46. What prevents a cached prediction from leaking into another placement?

Vision embeddings are keyed on bytes, bounds, segment intervals and revision. Candidate-specific clearance is recomputed. OCR uses a different path-based key, so immutable assets matter.

**Follow-up** What happens if a file changes in place during the process?

#### 47. How would you recover a crash after 300 cases?

Run main.py with --resume under the same fingerprint. Check run ID, case and digest on each cached plan and restore recorded usage. Expect cold embedding caches after restart. Verify the final run manifest.

**Follow-up** How could interrupted file-by-file publication create a mixed run?

#### 48. What does a provider 429 do during scoring?

There is no hosted inference provider in this configuration. fetch_models.py handles transfer retries at setup. The controller retries certain solve exceptions once. Provider failure fixtures are simulations.

**Follow-up** Why could retrying ValueError waste time?

#### 49. How would a million requests change the architecture?

Batch point-in-time retrieval, partition independent cases, use bounded feature caches and streamed manifests, and coordinate account-level money centrally. Validate identical results on a fixed slice before scaling.

**Follow-up** Which metric would distinguish database saturation from GPU starvation?

#### 50. What did you personally contribute and what would you improve first?

State only work you actually did. The log shows Codex-assisted implementation, review and tests. Explain one decision you can reproduce, such as the flow counterexample. A defensible next step is blinded evaluation of creative gates and unfamiliar clauses.

**Follow-up** Which artifact would you open to support that explanation?

## Reference desk
- code/main.py, code/agent.py and code/evidence.py for orchestration, typed fields and dated access.
- code/models.py, code/creative.py and code/fetch_models.py for prompts, inference, evidence gates and setup.
- code/policy.py and code/comparisons.py for allocation, comparisons and quotes.
- code/evaluation/audit.py, code/evaluation/main.py and code/evaluation/semantic.py for independent checks.
- code/traces/cases.jsonl, code/traces/run.json, output.csv, dataset/marketing_requests.csv and the original SQLite tables for reproduction.
- code/evaluation/evaluation.md, code/evaluation/usage_report.md and PRODUCTION_RUN.md for the reported final run. ENGINEERING_REVIEW.md and RELIABILITY_REVIEW.md describe historical controls. log.txt documents the development process.
- Rehearse locally with python code/main.py --case case_50 in the configured environment. This writes a single-case result under .work and does not replace the scored CSV. Batch accounting may differ. Never use a case suffix as a file line number.
