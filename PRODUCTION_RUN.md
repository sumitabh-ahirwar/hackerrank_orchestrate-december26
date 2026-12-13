# Final local production run

**Run `ae8e47efb59a401a89e0d5784a607782` completed on December 12, 2026.** The fresh, non-resumed run produced 500 plans in source order for 30 campaigns. It had zero inference retries, zero failed cases and no runtime warnings in the scored process. The independent evaluation marked 345 plans PASS and 155 REVIEW. None failed. These are local checks. No files were uploaded or submitted.

## Preflight and execution

- Verified the existing configuration against all 152 entries of the previous manifest, including 15 local model files. The three weight files passed pinned SHA-256 checks. The scoring manifest excludes sample requests and worked plans.
- Python 3.12.6, PyTorch 2.6.0+cu124 on an NVIDIA GeForce RTX 3050 Laptop GPU, Transformers 4.57.3, ONNX Runtime 1.29.0 on CPU, PyAV 17.1.0 and RapidOCR 1.4.4. Inference ran locally. No hosted model credentials, downloads or paid calls were needed.
- Verified eight read-only SQLite connections, SQLite integrity, 30 briefs and 88 media assets. The inventory decoded 60 still images and 15,457 frames from 28 videos. This inventory pass is separate from model frame sampling.
- All 54 unit tests passed, including the suite of 50 adversarial subtests. A corrupt MP4 fixture produced its expected decoder warning. An unused import in the initial preflight helper was corrected before the successful live check. Neither issue occurred during scored inference.
- A live multimodal smoke test exercised MiniLM, both CLIP encoders and OCR. Resuming its checkpoint reproduced the exact plan, trace and usage counters. The prior evaluator controls passed and detected 7 original, 14 earlier review and 40 reliability mutations.
- Ran `code/main.py` without resume, then `code/evaluation/main.py` against the completed CSV, runtime traces and original evidence. The scored process ran from approximately 22:57:18 to 22:58:59 IST. Active inference time was 101.125 seconds. Process wall time was 103.078 seconds, and the evaluator took 1.172 seconds. Packaging with an extracted-case replay took another 13.063 seconds. Preflight and the additional verification pass are excluded from these durations.

## Results

|Primary objective|Requests|Pass|Review|Fail|
|---|---:|---:|---:|---:|
|Cost per qualifying outcome|418|297|121|0|
|Maximize confirmed outcomes|30|14|16|0|
|Net value|52|34|18|0|
|Total|500|345|155|0|

|Budget and decision checks|Verified result|
|---|---|
|Available across independent requests|USD 70,136|
|Recommended spend|USD 62,924|
|Unallocated|USD 7,212, including USD 690 from the five full holds|
|Funding|350 fully funded, 145 partially funded, 5 fully held|
|Placements|583 bookings. All belonged to eligible client scopes and campaign ads|
|Caps|259 bookings with active ad-specific limits and 18 requests with shared ceilings. Scope totals also checked|
|Decision records|1,532 metric pairs, 212 creative recommendations, 224 comparisons and 10,353 cited records across cases|
|Comparisons|96 completed comparisons and 128 proposals|
|Priced proposals|20. Eight lacked funding and two others could not meet the signed timing or inventory requirements. Proposed costs were excluded from rollout spending|

### Warnings and exceptional rules

The 155 review verdicts passed mechanical checks. Reasons overlap across 66 visual or copy clearances, 57 benchmark interpretations, 22 projection assumptions and 14 multi-delivery interpretations. Full case-level reasons and trace line numbers are in `code/evaluation/evaluation.md`.

- **Secondary checks** covered 578 funded placements with confirmed guard evidence, four funded placements with projected rates and one with an explicitly permitted partial window. No purchase relied on a pending or unavailable secondary result.
- **Account-wide constraints** were recomputed from projected counts. In `case_293` only the 10% aggregate limit applies. Seattle 3/20 and Boston 1/20 together reach 4/40, exactly 10%. The two local verdicts are intentionally null. In `case_442`, 2/30 passes overall and 1/12 and 1/18 each pass the separate 12% market cap.
- **Partial audit** in `case_642` has zero known misroutes and two unresolved out of 100. Even the worst case reaches just 2%, permitted by the inclusive limit. The analogous Spanish option in `case_643` could reach 3% and received no funds.
- **Test feasibility** in `case_426` fails because settlement is due December 14 against December 13. In `case_459` the standard slot settles late, and the accelerated slot offers only 13 of the required 16 eligible subjects per arm.

|Full hold|USD retained|Reason|
|---|---:|---|
|case_268|130|The required setup fields could not be verified in the available render. The other cut lacked approval.|
|case_429|140|Both placements missed the 94% assigned-link floor at 93% and 92%.|
|case_470|135|Both fixed reservations projected negative net contribution after incentives.|
|case_513|135|One creative was outside clearance and the other exceeded the 8% cancellation limit.|
|case_639|150|The full image showed a different address and the artwork was locked.|

## Model usage and cost

|Local operation|Calls|Input text tokens|Image inputs|
|---|---:|---:|---:|
|all-MiniLM-L6-v2 text embeddings|90|38,664|0|
|CLIP ViT-B/32 text encoder|45|1,017|0|
|CLIP ViT-B/32 vision encoder|141|0|475|
|RapidOCR pipelines|10|No text-token meter|10|
|Total|286|39,681|485|

Scored usage was 79.362 text tokens per request, zero generated language-model tokens, and USD 0 estimated metered inference cost in total and per request. The image count includes OCR inputs and is not a count of unique media files. OCR character strings are not converted into fictitious tokens. Batching and caches account for the difference between 500 plans and 286 invocations. Cache hits totaled 594 MiniLM, 525 CLIP text, 477 CLIP vision and 16 OCR lookups. No charges for electricity, hardware, development or verification are included.

## Independent checks and artifact identity

- The eight-column header matched the supplied template exactly. All 500 IDs were unique and in the original order. UTF-8 and LF checks passed. All 2,500 JSON cells parsed as arrays of objects, with duplicate keys and nonfinite JSON values rejected.
- Verified each row digest and run ID against its trace and saved checkpoint. Re-summed trace usage and matched the run manifest and usage report. Checked every verdict against the original case ID and line number. All 500 budgets reconciled to cents.
- The additional read-only verifier checked allocations, ad and scope ownership, dated limits, aggregate caps, evidence ownership, publication dates, secondary numerators and denominators, and test balances. The evaluator independently reconstructed available snapshots, settlements, projections and experiment schedules. All 61 mutation probes were detected. The separate sample control matched 37/37 allocations, 270/270 worked metric pairs and 752/752 worked citation IDs.
- The new CSV is byte-identical to the previous verified output. The new execution has a distinct run ID, checkpoints, traces and timing. No general implementation errors were found in this run. No CSV cells or agent code were changed by hand.
- `code.zip` passed CRC and byte comparisons for all 26 members. One scored case was reproduced from a fresh extraction without the sample CSVs. The full checksum list and process logs are in `.work/production-logs/`.

|File|SHA-256|
|---|---|
|`output.csv`|`ba9b87f88acb07190d41d91f8a5b22967f6f50a7877fc14e7a013243fc77e06e`|
|`code/traces/run.json`|`96bd973fc0ee965f0fe1c8de4c02c118ccfbc9845883deffc64820af5e2b406b`|
|`code/traces/cases.jsonl`|`46da362add1463189781083c3674a5911ac048fdbfe0a0140c1e2be5a6548ec9`|
|`code/evaluation/evaluation.md`|`e94b9259527b334ea1d76f3d45ff222d11a46c8e240c3ee8e91b78f51e8da93e`|
|`code/evaluation/usage_report.md`|`f7e089ec27ab550ba488e87aa1ab00587380bdf9e5b3e825ce769ba4a8bbf91a`|
|`code.zip`|`de678858887339b000c850501caad6bf54458413b6c6aac8b4dff1f0d02f02db`|

## Remaining limitations

The evaluator checks recorded model observations and does not independently reinterpret every pixel. Creative classification and OCR can be wrong. Peer comparability and multi-delivery assignment quality warrant judgment. Forecasts assume historical response remains informative for the next buy. Neither the internal tests nor sample agreement establishes an official score or guarantees future campaign performance.
