# Inference usage

Run `ae8e47efb59a401a89e0d5784a607782` on 500 scored requests. Output SHA-256 `ba9b87f88acb07190d41d91f8a5b22967f6f50a7877fc14e7a013243fc77e06e`.
Started 2026-12-12T17:27:18.004956+00:00, ended 2026-12-12T17:28:58.882780+00:00. Active time 101.1 seconds.

|Local model and operation|Calls|Input text tokens|Generated tokens|Input images|USD|
|---|---:|---:|---:|---:|---:|
|sentence-transformers/all-MiniLM-L6-v2 via PyTorch cuda|90|38664|0|0|0|
|Xenova/clip-vit-base-patch32 ONNX text|45|1017|0|0|0|
|Same CLIP ONNX vision|141|0|0|475|0|
|RapidOCR ONNX 1.4.4, pipeline invocations|10|0|N/A|10|0|
|Total|286|39681|0|485|0|

Total text tokens 39681, 79.362 per request. Estimated inference charges USD 0 total, USD 0 per request.
Basis as of 2026-12-12 is local execution on participant hardware with downloaded weights and no metered provider or billable preprocessing. Electricity, hardware and connectivity excluded. OCR produces character strings without an LLM token meter. Embeddings produce no generated tokens. Images are counted separately, without assigning a fictitious token equivalent.

Input counts sum non-padding tokenizer attention masks, including special tokens. Each batch counts once. Prompt batches can cover several cases. Usage belongs to the first case that computed each batch or asset. Resumed checkpoints preserve their original counts.
Cache hits for MiniLM, CLIP text, CLIP vision and OCR were 594, 525, 477 and 16. Case retries 0. No paid preprocessing. MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. CLIP revision `6b7c523703ae26e39be4b03774966f8571c7f523`. The run manifest records individual file digests.

The evaluator uses no inference. Development, sample checks and Codex assistance are excluded. Development-session token costs are unavailable here.
