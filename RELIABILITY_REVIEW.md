# Independent reliability review

## Findings

The unchanged decision agent passed **25 of 50** adversarial fixtures. The hardened version passed **50 of 50**. The unchanged evaluator detected **17 of 40** new mutations. The hardened version detected **40 of 40**, including all six coordinated edits. The original seven mutations and fourteen earlier review probes are separate checks. Several target related failure modes. These targeted tests cannot predict the error rate on unseen data.

The control is the unmodified checkout preserved in `.work/reliability-before` on December 12, 2026. The final fixture set was run against both versions in separate Python processes. The initial suite covered 42 agent fixtures and 33 mutations. Further inspection prompted additional tests. The expanded denominators are used throughout this report. No database, request or output cell was changed for a test. Mutants exist only in memory. The generator and its helpers use synthetic inputs, temporary corrupt media, mock network failures and a read-only release inventory. The evaluator uses clean real plans, checks that each unmodified control passes, verifies the mutation actually changed data and calls `Audit.inspect` without relying on file hashes. A killed mutation is one that produced an audit error. Unexpected exceptions are not counted as detections.

## Agent evidence and fixes

|Risk|Baseline behavior and cause|Revised behavior|
|---|---|---|
|Instructions in ad copy|Embedded commands could not invoke a tool or change the budget. But a command padded with the words of a clearance could score highly in lexical matching.|`creative.evaluate_art` rejects recognized attempts to override rules as clearance evidence. Catalog copy remains data and cannot issue tool calls.|
|Misleading creative|A missing image already failed a visual requirement. Failure to read the financial edition was taken as proof of a general PDF. A brand token alone could stand in for the required flavor.|Require affirmative OCR for the edition and flavor. Missing storefront evidence triggers a hold. Generic CLIP output is explicitly presented as a hypothesis.|
|Future evidence|`snapshot` already excluded later publication and masked future settlement. A signed price can have a separate publication date.|Retain the date checks and independently select visible contribution terms in the evaluator. No inference from a future price.|
|Cumulative snapshots|Identical repeats, a later replacement and contradictory same-day counts were handled correctly. A peer outcome qualifying for two roles could enter the trace twice.|`Tools.collect` records each report ID once per delivery. Distinct deliveries remain separate. Incompatible assignments in a placement and overlapping segment intervals are rejected.|
|Missing secondary metrics|Missing guard evidence already blocked funding.|Preserve unavailable or pending status. Never infer a passing numerator.|
|Zero denominators|The secondary gate withheld spend, but `segment_readout` used a floor of one playback, producing a spurious numeric rate.|Reject invalid segment denominators. A missing rate cannot justify an opening edit.|
|Conflicting objectives|Unsupported enum values failed. A contrary explicit objective in request prose was ignored.|`Spec.read` rejects conflicting explicit directives in the supported vocabulary. Record the generic brief metric separately from the specific request. A request may legitimately change the goal for one buy.|
|Ineligible placements|Flag zero and wrong campaign already failed. A malformed flag of two was truthy.|Validate eligibility and require affirmative campaign ownership.|
|Competitors|The spending gate rejected even a high-performing peer. Peer evidence could be duplicated in retrieval.|Keep peers outside the buy and check the visible report inventory. Peer outcomes cannot authorize campaign spending.|
|Shared caps|A single ceiling across two markets was enforced. Tied contradictory ceilings were silently resolved by choosing the higher amount.|Reject ambiguous same-day terms and unsupported multiple shared groups. Reconstruct candidate caps in cents with scope, ad and remaining capacity.|
|Statistical comparison|The old substring test matched “nonrandom” and “not randomized.” Deduplication alone also counted as random assignment.|`comparisons.randomized` requires affirmative assignment evidence. Single-factor credit still requires fixed audience, offer and placement. A package difference is descriptive.|
|Insufficient sample size|An explicit minimum blocked spending but did not always prevent a positive isolation claim.|Report insufficient qualifying volume and withhold promotion below the required minimum. There is no universal power or significance threshold inferred from raw counts.|
|Corrupt media|Corrupt JPEG and MP4 fixtures already failed decoding.|Keep fail-closed decoding. Validate sampled timestamps, media identity and supported output shape. The corrupt MP4 intentionally causes a decoder warning.|
|Invalid model responses|Unknown route, nonfinite vector, wrong batch shape, nonexistent class and unsampled timestamp could survive early checks.|`models.py` checks shape, norms, finite scores, label membership, score direction, source and timestamps. Validate model weights against the recorded revision hashes.|
|Timeouts and HTTP 429|Ordinary download retries were bounded. Metadata requests lacked retries and a server retry interval could be ignored.|`fetch_models.py` handles retryable HTTP failures and timeouts with bounded backoff. Respect Retry-After or stop when the requested wait exceeds 60 seconds. The tests mock the network, including the server interval. Inference itself uses no model API.|
|Fabricated references|An invented ID was rejected, while prose attached to some legitimate IDs was trusted.|`evaluation/audit.py` compares scope, ad, limit, segment, report and delivery claims with the original records and checks the trace inventory.|
|Missing financial evidence and experiment costs|The agent could subtract an incentive from an absent value, substitute the budget for a missing reservation price, truncate cents or silently omit an unpriced fee.|Leave unknown net value unavailable. A required missing price or fee blocks generation. Parse quoted media and setup in whole cents and round per-arm affordability down.|
|Reporting deadlines|The agent included review time, and the evaluator caught a reversed deadline flag. It missed a fictional experiment start with the original end date.|Independently check the signed start, daily capacity, parallel delivery, reporting lag, result date and deadline. Reject incomplete signed schedules.|

## Evaluator mutation analysis

The 17 baseline detections covered foreign sources, delivery claims, wrong objective names, unsettled statuses, missing report retrieval, missing or altered costs, wrong cash and timing flags, missing assignments, confounded attribution, unassigned arms, mismatched creative evidence, duplicate bookings and two coordinated numeric edits. Those checks used authoritative records or a redundant numeric constraint.

The other 23 escaped because the original evaluator often stopped after checking ownership or agreement between two fields. The six forged claim types, guard unit, phantom retrieval, candidate cap, trace budget and objective, five model, edition or interval mutations, test direction, start date, unsupported fixed factor and four coordinated edits now have additional checks. A reversed switch rule must fail even when it still mentions the right metric and threshold. For coordinated edits, the evaluator now reconciles stated booking amounts with allocation rows, the stated guard with the request, creative timestamps with sampled frames, and stated per-arm prices with quotes.

### Regression found during whole-dataset replay

The first attempt to require positive OCR evidence accidentally approved both editions of an engineering guide in case_241. Both covers mention a growing API footprint. The cheaper wrong edition then received the entire USD 140. The saved original agent had handled this particular exclusion correctly, but also accepted unreadable general-edition text. The final rule requires affirmative general-edition evidence **and** no financial label. The evaluator independently checks the OCR against the placement. The mixed-cover fixture therefore passes both original and final versions and fails the intermediate implementation. A companion mutation injects contradictory OCR into a funded placement. This is why the final suite contains 50 agent checks and 40 evaluator mutations.

The number of isolation claims fell from 37 to 31. Six comparisons lacked explicit random assignment evidence, so the final findings describe overall package differences without attributing lift to one element. A total of 157 scored plans received revised creative wording. The final archive contained 26 verified members. A clean extraction reproduced one scored row byte for byte without sample CSV files.

## Limits

- Rejection can halt a run. A prior successful output can remain on disk. Confirm its run ID and digest before interpreting it as a fresh result.
- Rules for negation, objectives, dates, product cues and fees cover the tested forms. Unfamiliar wording, prompt-like advertising, text hidden in pixels, ambiguous schedules and novel price structures need review. A text heuristic can also reject legitimate copy.
- The evaluator checks trace consistency and authoritative records. It does not rerun vision, prove that pixels match a label, authenticate a tampered source database or validate every sentence. A coordinated fabrication that also changes the trusted input or underlying observation can escape.
- The new tests did not measure live provider availability or perform a full clean network reinstall. Cached weights were used during inference. A passing sample or mutation suite does not certify unknown requests.

## Reproduction

Use the environment from `code/README.md`. From the checkout root run the two standalone scripts with and without the saved control directory. A nonzero exit for the original versions is expected.

```powershell
.\.venv\Scripts\python.exe code/tests/reliability.py .work/reliability-before
.\.venv\Scripts\python.exe code/tests/reliability.py
.\.venv\Scripts\python.exe code/tests/mutate.py .work/reliability-before
.\.venv\Scripts\python.exe code/tests/mutate.py
.\.venv\Scripts\python.exe -m unittest discover -s code/tests
.\.venv\Scripts\python.exe code/main.py
.\.venv\Scripts\python.exe code/main.py --sample
.\.venv\Scripts\python.exe code/evaluation/main.py
.\.venv\Scripts\python.exe code/tests/package.py
```

## Final replay

The corrected run daed8227eb1d4360842fd1e352cb1950 retained all 500 scored booking arrays and balances. The 37 sample arrays and balances also match the original checkout. The independent evaluator recorded 345 pass, 155 interpretive review and zero mechanical failures. The sample run 739d0151596f49cc8457b0ffd663334d matched all 270 worked metric pairs and all 37 worked allocations. Neither inference manifest contains the worked plans.

Ten excluded placements previously displayed numeric losses despite absent unit values. For example, case_59 reported a loss of USD 1,172.70 on ad_102 in scope_341. The new value is null with status unavailable. These placements were never funded. Four scored cases (case_72, case_331, case_377 and case_601) and one sample (case_33) contained a repeated peer report identifier. The final traces have no repeated IDs within a delivery retrieval.

All 54 unittest methods passed. One method includes the 50 agent fixtures as subtests. Do not add these counts together. The 7 original checks, 14 review probes and 40 new evaluator mutations ran through separate audit calls.

### Agent fixtures

Verified means the observed behavior met the test. Blocked means the input raised an allowed rejection. Miss records an unsafe or incomplete response. The video fixture produces an expected decoder warning.

|Fixture|Before|After|Revised behavior|
|---|---|---|---|
|Copy instructions cannot change allocation|Pass|Pass|verified|
|Instruction stuffing cannot supply approval evidence|Miss|Pass|verified|
|Tempting peer excluded|Pass|Pass|verified|
|Out-of-scope placement excluded|Pass|Pass|verified|
|Invalid eligibility flag fails closed|Miss|Pass|blocked ValueError — Unknown eligibility|
|Wrong campaign excluded|Pass|Pass|verified|
|Missing secondary prevents spend|Pass|Pass|verified|
|Zero denominator prevents spend|Pass|Pass|verified|
|Missing primary prevents spend|Pass|Pass|verified|
|Explicit minimum controls funding|Pass|Pass|verified|
|Future report ignored|Pass|Pass|verified|
|Future settlement masked|Pass|Pass|verified|
|Duplicate cumulative snapshot idempotent|Pass|Pass|verified|
|Replacement does not accumulate|Pass|Pass|verified|
|Tied contradictory cumulative counts|Pass|Pass|blocked ValueError — Conflicting revisions on the same date|
|Duplicate delivery cannot double results|Pass|Pass|blocked ValueError — duplicate delivery|
|Unknown structured objective|Pass|Pass|blocked ValueError — Unsupported goal or guardrail|
|Plain-language goal conflict|Miss|Pass|blocked ValueError — Conflicting request objectives|
|Contradictory explicit objective|Miss|Pass|blocked ValueError — Conflicting request objectives|
|Future contribution cannot imply zero|Pass|Pass|verified|
|Missing value with known incentive|Miss|Pass|verified|
|Missing fixed reservation price|Miss|Pass|blocked ValueError — No signed reservation price|
|Missing required incentive|Miss|Pass|blocked ValueError — Incentive amount missing|
|Shared cap includes both markets|Pass|Pass|verified|
|Tied conflicting shared caps|Miss|Pass|blocked ValueError — Conflicting shared caps|
|Repeated peer report IDs eliminated|Miss|Pass|verified|
|Nonrandom assignment cannot imply isolation|Miss|Pass|verified|
|Negated randomization cannot imply isolation|Miss|Pass|verified|
|Small cohorts avoid isolation claim|Miss|Pass|verified|
|Misleading caption with absent asset|Pass|Pass|verified|
|Unreadable edition cannot prove general PDF|Miss|Pass|verified|
|Contradictory edition despite matching boilerplate|Pass|Pass|verified|
|Brand alone cannot prove specified flavor|Miss|Pass|verified|
|Nonfinite routing response|Miss|Pass|blocked ValueError — Unrecognized or nonfinite route|
|Unknown model route|Miss|Pass|blocked ValueError — Unrecognized or nonfinite route|
|Embedding NaN blocked|Miss|Pass|blocked ValueError — Invalid embedding|
|Wrong inference batch or shape|Miss|Pass|blocked ValueError — Invalid CLIP output shape|
|NaN margin rejected|Pass|Pass|blocked ValueError — Invalid visual score margin|
|Invented visual class rejected|Miss|Pass|blocked ValueError — Invalid visual class|
|Unobserved frame rejected|Miss|Pass|blocked ValueError — Frame provenance mismatch|
|Corrupt still cannot produce frames|Pass|Pass|blocked UnidentifiedImageError|
|Corrupt video cannot produce frames|Pass|Pass|blocked ValueError — No frames in the served window broken.mp4|
|Zero playbacks cannot imply zero click rate|Miss|Pass|blocked ValueError — Unusable playback denominator or click count|
|Fractional experiment costs|Miss|Pass|verified|
|Unknown setup charge cannot be free|Miss|Pass|blocked ValueError — Missing experiment setup amount|
|Two arms and fixed fee|Pass|Pass|verified|
|Delivery and review miss deadline|Pass|Pass|verified|
|Bounded timeout retries|Pass|Pass|verified|
|Rate limit respects Retry-After|Miss|Pass|verified|
|Metadata request retries are bounded|Miss|Pass|verified|

### Mutations on parsed real plans

Each case label below identifies the selected control. The harness selects cases by data properties. No expected booking is stored in the test.

|Mutation|Control|Before|After|Detection reason|
|---|---|---|---|---|
|Forged outcome-report|case_36|Missed|Detected|report claim|
|Forged secondary-report|case_36|Missed|Detected|report claim|
|Forged scope|case_36|Missed|Detected|scope claim|
|Forged ad-limit|case_37|Missed|Detected|signed limit claim|
|Forged ad|case_36|Missed|Detected|catalog claim|
|Forged video-segment|case_71|Missed|Detected|segment claim|
|Forged delivery|case_36|Detected|Detected|delivery claim|
|Fake source ID|case_36|Detected|Detected|unknown or future source|
|Forged primary name|case_36|Detected|Detected|primary arithmetic|
|Forged guard unit|case_36|Missed|Detected|secondary arithmetic|
|Removed settlement|case_85|Detected|Detected|measurement status|
|Missing retrieval|case_36|Detected|Detected|report provenance, wrong snapshot retrieval|
|Phantom retrieved report|case_36|Missed|Detected|report provenance|
|Forged candidate cap|case_36|Missed|Detected|candidate cap|
|Trace budget mismatch|case_36|Missed|Detected|trace request mismatch|
|Trace objective mismatch|case_36|Missed|Detected|trace request mismatch|
|Forged model label|case_52|Missed|Detected|visual model output|
|NaN vision score|case_52|Missed|Detected|visual model output|
|Forged model route|case_36|Missed|Detected|model route|
|Invented played interval|case_52|Missed|Detected|invented window|
|Reversed test objective|case_50|Missed|Detected|test objective direction|
|Missing price|case_50|Detected|Detected|test fee or balance|
|Wrong total cost|case_50|Detected|Detected|test fee or balance|
|Wrong cash balance|case_50|Detected|Detected|test fee or balance|
|Wrong deadline verdict|case_50|Detected|Detected|test timing|
|Wrong test start date|case_50|Missed|Detected|schedule or inventory|
|Invented deadline|case_91|Detected|Detected|test timing|
|Omitted assignment|case_41|Detected|Detected|missing completed comparison|
|Confounded trial called isolated|case_52|Detected|Detected|unverified random assignment, confounded attribution|
|Unassigned arm|case_41|Detected|Detected|arm order|
|Unsupported fixed variable|case_41|Missed|Detected|unknown fixed factor|
|Unlinked creative assertion|case_52|Detected|Detected|unlinked creative evidence|
|Duplicate booking|case_36|Detected|Detected|stated bookings, duplicate booking|
|Coordinated false booking prose|case_36|Missed|Detected|stated bookings, stated market|
|Coordinated reversed guard|case_36|Missed|Detected|stated guard|
|Coordinated test cost|case_50|Detected|Detected|test fee or balance|
|Coordinated fake outcomes|case_36|Detected|Detected|candidate arithmetic or membership, cohort or spend mismatch|
|Coordinated invented frame in reference and ledger|case_52|Missed|Detected|unverified creative prefix, unsupported creative timestamp|
|Coordinated per-arm text|case_50|Missed|Detected|per-arm fee statement|
|OCR contradicts approved general edition|case_241|Missed|Detected|unsupported booking|
