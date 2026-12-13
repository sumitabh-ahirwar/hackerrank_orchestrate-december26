# Campaign decisions with local evidence

Use Python 3.12. The agent runs locally without a hosted inference account or a HackerRank connection. Extract the **contents** of the solution archive into `code/` beside the original `dataset/` directory. Run all commands from that parent directory. The generated `output.csv` belongs there. The template in `dataset/` is read only.

## Install and run

The development machine used Windows, Python 3.12.6, PyTorch 2.6.0 with CUDA 12.4, and CPU ONNX Runtime. A CPU is sufficient. PyAV wheels include the decoder libraries. Installation and public model downloads need network access. The scored run uses local files only. Allow space for the Python packages, about 245 MB of model files, and a temporary copy of the release during archive testing.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --timeout 180 -r code\requirements.txt
.\.venv\Scripts\python.exe code\fetch_models.py
.\.venv\Scripts\python.exe code\tests\inventory.py
.\.venv\Scripts\python.exe -m unittest discover -s code\tests
.\.venv\Scripts\python.exe code\main.py --sample
.\.venv\Scripts\python.exe code\main.py
.\.venv\Scripts\python.exe code\evaluation\main.py
.\.venv\Scripts\python.exe code\tests\package.py
```

### Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python3 -m pip install --timeout 180 -r code/requirements.txt
python3 code/fetch_models.py
python3 code/tests/inventory.py
python3 -m unittest discover -s code/tests
python3 code/main.py --sample
python3 code/main.py
python3 code/evaluation/main.py
python3 code/tests/package.py
```

On a headless Linux installation OpenCV may need the system libraries for OpenGL and GLib. The Windows development environment reused installed Python libraries through `--system-site-packages`. The requirements describe the dependencies for a fresh environment. Separate installation on Linux was not exercised.

### Operating the agent

The full CSV command after setup is `python3 code/main.py`. On Windows use `.\.venv\Scripts\python.exe` as the interpreter in the following examples.

|Task|Command|Result|
|---|---|---|
|One scored request|`python3 code/main.py --case case_36`|`.work/case_36.csv`|
|One sample|`python3 code/main.py --sample --case case_01`|`.work/case_01.csv`|
|Sample suite|`python3 code/main.py --sample`|`.work/sample.csv` and sample traces|
|Continue interrupted scored run|`python3 code/main.py --resume`|Uses matching run checkpoints and original call counters|
|Resume samples|`python3 code/main.py --sample --resume`|Separate sample cache|
|Review both suites|`python3 code/evaluation/main.py`|`evaluation/evaluation.md` and `evaluation/usage_report.md` inside `code/`|
|Build and inspect|`python3 code/tests/package.py`|Fresh `code.zip` after a verified independent audit|

The Python API is `run(sample=False, case=None, resume=False)` in `main.py`. Add `code/` to the Python module search path for embedded use. `agent.solve` accepts one request, a read-only Tools instance and local Models. The controller returns a plan and a trace. A single-case run never replaces the scored CSV. Run samples before the evaluator. Only evaluation reads `sample_output.csv`. To run a new experiment omit `--resume`. Preserve the existing baseline elsewhere before experimenting if you need to retain both results.

`config.example` lists optional environment variables. Set `CAMPAIGN_MODELS` to a shared local model directory before setup and inference, or `CAMPAIGN_CPU=1` to keep MiniLM on CPU. By default MiniLM uses CUDA when available. `fetch_models.py` pins both Hugging Face revisions and permits retry of interrupted weight transfers. It verifies linked SHA-256 digests for ranged downloads. Rerun it after network interruptions. No raw input, source, or transcript is sent to any model service.

## How the agent works

1. `evidence.py` resolves a campaign brief by the ID inside the Markdown file and parses the question into a typed specification. The structured request determines the current buy, cutoff, primary outcome, limit and budget. A total campaign budget in the brief does not replace the remaining amount. Evidence comes from read-only SQLite attachments with bound parameters. The unit of ownership is the request scope and then the delivery. A peer scope can have a null case. A named historic reference can be another client delivery within the same case.
2. `models.py` encodes requests in batches of up to 16 with sentence-transformers/all-MiniLM-L6-v2. Cosine similarity to the six descriptions in `ROUTES` selects optional evidence tools. Explicit obligations also force inspection. MiniLM scores copy against approval text and ranks a limited vocabulary of edit hypotheses. `creative.py` combines that output with literal language, caption, CTA, gallery, and crop checks. Ad text cannot issue tool calls. Model outputs are embeddings, class scores or OCR text. Final numeric claims and sentences use typed records and templates.
3. For a served clip, PyAV samples presentation times, change points, the start and segment interiors within the original playback interval. OpenCV is the fallback. Without a served interval the visual scan prioritizes the first eight seconds. The inventory separately decodes every video to the end. CLIP ViT-B/32 quantized ONNX scores raw images and sampled frames against competing visual descriptions in `PAIRS`. OCR checks selected captions, guide editions and storefront addresses. The same master can have different served windows. Cache entries separate file hashes, intervals, segment boundaries and model versions. Observations stay separate from case-specific clearance. No audio claims are made.
4. `policy.py` resolves the latest visible qualifying event and underlying secondary counts separately. Reports are cumulative replacements within a delivery and measure. Operational submissions cannot supersede a signed seven-day reconciliation. The cutoff includes the specified calendar day. A signed limit must already be reported and effective. A future settlement remains pending. A zero denominator is unavailable. Projected block metrics use the quoted price and floor the projected count before multiplying by net unit contribution. The historical inputs remain in citations and traces.
5. `comparisons.py` reconstructs the actual assigned delivery lists. It presents both arms, underlying spend, counts, secondary rates and direction of change. Overlapping, replenished or unlinked assignments only support descriptive ledger totals. It withholds causal credit for bundled differences. Proposals use a fresh random split and compare both metrics after settlement. Priced trials use both media amounts and one setup fee, or a total signed quote. Parallel assignments take the ceiling of required subjects divided by daily throughput, followed by the reporting delay. A result cannot settle with an insufficient total roster. A proposed trial never subtracts dollars from today's balance.
6. `main.py` serializes compact arrays to UTF-8 CSV with LF line endings. It performs a parser round trip, validates row hashes and publishes atomically after full coverage. `traces/run.json` holds source, dataset and model hashes, duration and usage. `traces/cases.jsonl` holds one record per request in input order. A deterministic trace includes each candidate, report IDs, skipped visible revisions, model tool choices and placement scores. Model weights, development logs and the supplied data are excluded from the solution ZIP.

## Decision policy and checks

|Obligation|Inputs and calculation|Output and verification|
|---|---|---|
|Maturity and quality|Latest correct report by delivery and window, sum compatible counts, compare numerator × 100 against limit × denominator before rounding|Decision metrics and evidence. Independent indexed scan, temporal and threshold tests|
|Ordinary rollout|Additional cents per ad and scope. Sort viable placements by qualifying yield per dollar or net contribution per dollar. Apply group, scope, variant and remaining capacity limits|Allocations and balance. Audit tests for unused feasible capacity or a better exchange|
|Fixed reservations|Enumerate whole blocks, choose highest eligible projected units or positive net contribution|Projected primary, underlying observed rate, quote and forecast in rationale. Check whole price and objective|
|Overlapping bundles|Enumerate both singletons, their joint buy and the exclusive bundle. Sum installs and uninstalls before testing. Enforce a market ceiling only when stated|Projected metrics and alternatives. Independent combined volume and limit checks|
|Open audits|Use the worst possible completed count for a fixed denominator when explicitly requested|Partial-window status and bounds in rationale. Ordinary pending rates never authorize spend|
|Creative, peer and A/B|Read the served creative, test assignment records, compatible windows and peer definitions|Creative references, findings and future designs. Check source ownership, timing, trial membership, fee and audience capacity|
|Reliability|Mutation copies, regression fixtures, sample comparison, scored reconciliation|`tests/test_agent.py` and `evaluation/audit.py` with one verdict per request|

Ordinary spending has a linear marginal-yield assumption and nested ceilings in this release. Given those constraints, swapping a cent from a weaker eligible alternative to a better one increases the objective without increasing total spend. The shared-group questions have a single group covering the relevant placements. Whole-booking and overlapping offers need the separate searches above. No general solution for arbitrary overlapping groups is claimed. Small samples, unobserved future changes and nonrandom selection can all reverse a ranking. The comparisons report observed differences without statistical significance claims.

## Audit and limits

### Reliability checks

Run `python code/tests/reliability.py` in the inference environment for the adversarial agent fixtures. Unittest discovery runs them together as subtests. They include synthetic records, read-only peer retrieval, corrupt files in a temporary directory and mocked provider responses. No test contacts a model provider. A rejected unsafe input counts as a pass where the fixture explicitly permits rejection. A rejection can halt generation, so inspect the reported error before resuming. Inference uses local weights, and model download retries apply only to setup.

After a scored run, `python code/tests/mutate.py` tests the independent audit on in-memory edits and verifies each original control passed. `python code/evaluation/main.py` includes these checks alongside the existing mutation suites. Supply a checkout directory as a positional argument to either standalone reliability script to run against a saved version with its own code, data, output and traces. Use separate processes when comparing versions. A high mutation score only covers those faults. In particular it cannot authenticate a source database, establish causal lift or guarantee recognition of a visual cue.

Structured request fields specify the current buy. The campaign-level primary metric is logged separately. An explicit incompatible objective in supported request wording, ambiguous dated price, missing required fee, malformed model response or failed checksum stops the run. Missing evidence that can be represented safely stays unavailable or pending. Numeric zero is distinct from either state. The raw data, media and model artifacts are part of the trust boundary.

After the sample run, use `python code/evaluation/semantic.py` for a sample-only comparison. It reads the finished plans and traces, checks their hashes, indexes the supplied examples by request, and independently checks visible records. It writes `.work/semantic-current.json`. The full evaluator includes these checks and reports each sample separately from the scored verdicts. A flagged difference needs inspection against the original evidence. No rule looks up a sample ID to choose a plan. The packaging replay deliberately omits the sample CSV files.

The current implementation solves the shared ceiling with integer-cent minimum-cost flow. Reverse edges can reassign a binding market allowance to a different ad. Signed portfolio prices are indivisible. Historical counts stay in the trace while funded forecasts use the applicable local threshold and the rationale reports the account check. With an account-only rule the local verdict is null.

For a placement with two visual hypotheses, the margin reported beside the timestamp belongs to that frame. The peak over the clip is recorded separately. A losing visual hypothesis needs independent support such as legible OCR. A tentative green control alone cannot verify setup fields. Where assignment reconciliation fails, each batch retains its own denominator and no pooled causal claim is made.

The evaluation runs seven original mutations and fourteen additional controls on copies in memory. Run `python code/tests/review_checks.py` for the latter in isolation. They check for detectable inconsistencies. They cannot rule out coordinated changes to both the rationale and its trace.

The evaluator builds its own indexes from the release. It does not call the controller or allocation policy. It checks actual CSV and trace content, signed terms, budget conservation, cohort membership, statuses, projected totals, evidence ownership, study arms and priced proposals. It reports mechanically consistent cases that still call for visual, benchmark, multi-delivery or projection review separately. Review rows are priorities for human inspection. Semantic checks cannot establish perfect correspondence between pixels, copy, and the client's intent. The vision system is a finite classifier with OCR. Short cuts, tiny type, unfamiliar briefs, negation and unusual language can fool it. The edit vocabulary and pricing grammar cover this release and require extensions for new offer structures.

Downloads use bounded concurrency and timeouts. Inference is local and serial by request with batched embeddings, finite frame samples and one retry after a recoverable error. An unresolved exception stops publication. Caches are isolated by input, code and weight fingerprint. A resumed job may recompute neutral embeddings after restart. Its original checkpoints still contribute usage. CPU, GPU and decoder differences can alter close similarity rankings. Seeds and stable ordering reduce variation. The run ID and timestamps always change.

Correct the implementation and rerun when checks fail. Do not edit generated CSV cells. Packaging stages an allowlist of source and report files, verifies ZIP integrity, checks for common secret patterns and reruns one case from a clean extraction. It leaves older local archives under `.work/`. No submission or interview operation is implemented.
