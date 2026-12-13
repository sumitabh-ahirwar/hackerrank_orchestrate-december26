# December Orchestrate local readiness

Checked 13 December 2026 via the connected HackerRank Orchestrate MCP for [Are the Campaigns Working?](https://www.hackerrank.com/contests/hackerrank-orchestrate-december26/challenges/are-the-campaigns-working). The submission was open with zero saved files. All three uploads are required and each is limited to 52,428,800 bytes. Submission closes at 18:00 IST on 13 December. The required AI interview closes at 19:00 IST that day. No upload, remote validation or finalization was attempted.

| File | Bytes | SHA-256 | Local status |
|---|---:|---|---|
| `code.zip` | 463100 | `71c3f63a0cc7545e2a00f449a3bccf342be5d928eaeba14e350ba67f9a103332` | Passed integrity and clean extraction |
| `output.csv` | 2755445 | `ba9b87f88acb07190d41d91f8a5b22967f6f50a7877fc14e7a013243fc77e06e` | Passed independent checks |
| `chat_transcript.zip` | Pending | Pending | Requires the closed session |

## Agreement with the repository

A clean extraction ran the documented scored entry point on all 500 requests without sample CSVs, using the local environment and pinned models. The resulting CSV matched the repository output byte for byte. The original scored traces and reports were preserved.

- `SUBMISSION.md` matches the live ZIP, CSV and transcript slots. The fresh code ZIP has 26 files directly under the expected paths. These include the executable `main.py`, agent, tools, inline model prompts in `models.py`, evaluator, tests, `config.example`, `requirements.txt` and `README.md`. Dependencies and model weights require setup. No dataset files, local media, environments, build products, nested archives or caches were included. Credential scans raised no unresolved flags.
- `AGENTS.md` requires per-case verdicts, usage and scored traces. `evaluation/evaluation.md` and `evaluation/usage_report.md` match `traces/run.json`, `traces/cases.jsonl` and the CSV digest for run `ae8e47efb59a401a89e0d5784a607782`. All 26 members are byte-identical to the production archive contents. Fresh staging changed the ZIP timestamps and archive hash. Use the hash above for this package.
- The CSV matches the release header, 500 unique request IDs, 2,500 compact JSON arrays and 500 runtime traces. The audit checked spending, eligibility, caps, evidence timing, secondary limits and 10,353 references. The 345 PASS and 155 REVIEW decisions include no FAIL verdicts. Review flags identify judgment calls such as visual interpretation, benchmarks, projections and multiple deliveries. These local checks cannot establish the official score.
- `agent_trace_instructions.md` and the live guidance require the contributing conversation to finish before export. The append-only UTF-8 LF log contains a session start and nine labeled turns. A matching Codex rollout exists. No partial export was packaged. The active conversation cannot include its own completed closing trace.

## After closing this chat

Open a fresh PowerShell terminal in this repository. Stage the genuine closed session for inspection.

```powershell
py -3.12 .\prepare_transcript.py --session-closed --review-only
```

Review `agent-trace/codex/` and `log.txt` for sensitive information, completeness and unrelated activity. If more redaction is needed, stop before packaging. The helper protects differing staged copies from overwrite. If the review passes, run

```powershell
py -3.12 .\prepare_transcript.py --session-closed
```

The local helper checks both archive levels, exact root names `log.txt` and `agent-trace.zip`, the JSONL records, equality with the staged files and the size limit. It prints the three file sizes and hashes and writes `.work/submission-hashes.json`. Compare the first two hashes to this report before upload. No command here uploads files.
