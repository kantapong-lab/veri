# Phase 2 Thai person-name pilot

**Status: closed (2026-12-18).** The blind accuracy target was met, and the project user accepted the CPU Docker latency exception.

## Span rules

- Use `PERSON_NAME` for a Thai-script name that identifies a person in context. Include given name plus surname when both appear, and include a standalone given name or nickname when the context establishes it as a name. Include surname particles and internal whitespace that belong to the name.
- Exclude titles, honorifics and roles, even when attached directly to the name. In `น.ส.ลลิตา จันทร์พงศ์`, mark `ลลิตา จันทร์พงศ์`. Exclude field labels, leading and trailing whitespace, punctuation surrounding the name, and adjacent prose.
- Give each person and each repeated mention its own span. Treat a separately introduced nickname as a separate mention. For `คุณณิชาพร ใบทอง, คุณภาคิน เมฆงาม`, mark two spans.
- Exclude organizations, brands, locations, role-only references, placeholders, handles, and ordinary words, unless the context clearly uses the word as a person's name. For ambiguous text with insufficient evidence, leave it unlabeled. Latin-only and mixed-script names are outside this pilot.
- Store zero-based, half-open Unicode code-point offsets into the unchanged source string. Preserve its spacing and line endings. Evaluate using exact span equality. A boundary error counts as one false positive and one false negative.

## Evaluation

The [synthetic pilot set](../../data/thai_person_name_pilot.jsonl) contains 48 manually authored rows across HR, chat, finance, medical, contracts, and support. It contains 24 positive rows with 25 spans and 24 hard negatives, including honorific-like words, organizations, places, account labels, placeholders, and roles. The project user [approved all 48 rows](../../.team/thai-person-name-pilot/approval.json) before the comparison.

The dependency-free CPU baseline scans for two Thai words following a common title or an explicit name field and filters a short list of organizational prefixes. The benchmark exercises the real in-process ASGI endpoint and includes the cost of the extra name scan. The endpoint still returns its existing response. This run measures scan cost with the current guard, API serialization and audit path. Integration costs such as merging and masking new spans and Docker network overhead are outside this measurement.

Run from the repository root with the development environment installed. PyThaiNLP 5.4.0 supplies the Thai NER 1.5.1 weights. Install its CPU runtime and part-of-speech resource in the local virtual environment before running the comparison offline.

```powershell
uv pip install --python .venv/Scripts/python.exe --target .venv/thai-ner-pilot 'pythainlp==5.4.0' 'python-crfsuite==0.9.12'
$env:PYTHONPATH = (Resolve-Path .venv/thai-ner-pilot).Path
$env:PYTHAINLP_DATA = Join-Path (Get-Location) '.venv/thai-ner-data'
.venv/Scripts/python.exe -c "from pythainlp.corpus import download; download('blackboard_pt_tagger', version='1.0')"
$env:PYTHAINLP_OFFLINE = '1'
$env:PYTHONIOENCODING = "utf-8"
.venv/Scripts/python.exe scripts/eval_thai_person_name.py
```

| Measure | Regex baseline | Thai NER 1.5.1 |
| --- | ---: | ---: |
| Exact spans (TP / FP / FN) | 12 / 5 / 13 | 9 / 12 / 16 |
| Precision / recall / F1 | 70.6% / 48.0% / 57.1% | 42.9% / 36.0% / 39.1% |
| Hard-negative rows flagged | 4/24 (16.7%) | 2/24 (8.3%) |
| API plus name scan p95 | 8.09 ms, pass | 34.04 ms, fail |

Measured on Windows AMD64 with Python 3.11.18 at 2,000 characters per request, with 600 measured requests per detector after warmup. The two measurement rounds used opposite run orders. The model groups BIO person tokens, preserves original offsets, and removes outer whitespace and a leading honorific. It often included field labels and adjacent prose in its predicted spans. It produced fewer hard-negative alarms but had lower exact-span F1 and exceeded the 25 ms target. [Run output](../../.team/thai-person-name-pilot/comparison.txt) · [Thai NER model card](https://pythainlp.org/Model-Cards/NER/)

## Regex pilot follow-up

The regex now recognizes more explicit person fields and address cues, preserves surname particles and internal spaces, and treats tabs and line breaks as field boundaries. Single names require a nickname or contact field or an explicit form of direct address. The rules also filter title-only values, organization cues, role words, and common placeholders.

| Measure | Original regex | Revised regex |
| --- | ---: | ---: |
| Exact spans (TP / FP / FN) | 12 / 5 / 13 | 23 / 0 / 2 |
| Exact-span F1 | 57.1% | 95.8% |
| Hard-negative rows flagged | 4/24 | 0/24 |
| API plus name scan p95 | 8.09 ms | 7.54 ms |

The revised regex was tuned on this pilot. The new scores describe the development set. The two remaining misses are an untitled name in conversational prose and a nickname embedded in unsegmented chat. Run the same script with `--regex-only` to reproduce without the model dependencies. [Revised regex run output](../../.team/thai-person-name-pilot/regex-improvement.txt)

## Blind error analysis and context prototype

The frozen regex found 11 of 64 names on the independently written, user-approved 96-row set. It missed 53 exact spans. The table groups misses by whether a prediction overlapped the name and, for misses with no overlap, by the number of whitespace-delimited name tokens.

| Domain | Multiword, no overlap | Single token, no overlap | Overlap with wrong boundary |
| --- | ---: | ---: | ---: |
| Workplace | 7 | 7 | 1 |
| Customer chat | 7 | 7 | 0 |
| Finance | 5 | 4 | 2 |
| Health and legal | 8 | 5 | 0 |
| Total | 27 | 23 | 3 |

Missing cues included administrative fields, self-introductions, and titles attached to a preceding Thai word. Single-token names often appeared as nicknames or direct address. All three boundary errors included adjacent prose, including verbs or politeness particles attached without a space.

The CPU-only context prototype adds those cue families, uses local phrase boundaries and paired quotation marks, and favors its bounded spans when they overlap a frozen-regex prediction. It retained all 11 original exact matches and recovered 37 of the 53 misses. On the same 96 rows, it had 48 exact matches, 16 misses, zero extra spans, and zero detections on the 48 hard negatives. Recall rose from 17.2% to 75.0% and exact-span F1 from 28.2% to 85.7%. In-process API p95 was 5.58 ms for 600 CPU requests at 2,000 characters, under 25 ms. The two p95 readings came from separate runs. The test measures scanning with the existing API and excludes Docker networking and name masking.

The prototype was developed on the previously blind rows after scoring. Its scores on those rows are development results. The original blind results still apply to the frozen regex. [Original blind run](../../.team/thai-name-blind/score.txt) · [Context prototype run](../../.team/thai-name-blind/context-development-score.txt)

```powershell
$env:PYTHONIOENCODING = 'utf-8'
.venv/Scripts/python.exe scripts/eval_thai_name_context.py
```

## Context holdout analysis and character CRF

On the 96-row context holdout, the frozen context detector found 16 of 66 exact spans. The 50 misses break down as follows.

| Domain | Multiword, no overlap | Single token, no overlap | Overlap with wrong boundary |
| --- | ---: | ---: | ---: |
| Customer services | 9 | 5 | 3 |
| Education and healthcare | 7 | 10 | 2 |
| Public services | 7 | 5 | 2 |
| Total | 23 | 20 | 7 |

Multiword names often appeared outside recognized fields or address patterns. Many one-token names were nicknames in chat. Boundary errors included attached Thai prose and particles. The two flagged hard-negative rows were `th-context-blind-063`, where kinship terms for mother and grandmother led to two overlapping matches including following prose, and `th-context-blind-064`, where a contact field cue captured a placeholder meaning “example” and the instruction that followed it. [Frozen context score](../../.team/thai-name-context-blind/score.txt)

The CPU-only character BIO CRF learns character context and name boundaries from the 144 approved rows in the older pilot and first blind round. The training input contains no passage from the 96-row context holdout. The model is about 136 KiB. The hybrid keeps context predictions and adds non-overlapping CRF spans whose mean predicted BIO-label marginal probability is at least 0.90. That threshold was selected on the context holdout after error analysis, so the hybrid scores here are development results.

| Measure | Frozen context | Character CRF | Confidence-gated hybrid |
| --- | ---: | ---: | ---: |
| Exact spans (TP / FP / FN) | 16 / 11 / 50 | 20 / 18 / 46 | 26 / 12 / 40 |
| Recall | 24.2% | 30.3% | 39.4% |
| Exact-span F1 | 34.4% | 38.5% | 50.0% |
| Hard-negative rows flagged | 2/48 | 6/48 | 2/48 |
| In-process API p95 | 8.45 ms | 7.42 ms | 7.65 ms |

Each latency result uses 600 requests at 2,000 characters. The frozen reading came from the original run. Latency covers name scanning through the existing API on CPU and excludes Docker networking and name masking. The hybrid keeps both original hard-negative alarms and adds one false-positive span on a positive row. [CRF run output](../../.team/thai-name-context-blind/crf-development-score.txt)

With the existing development environment, install the pinned CPU CRF runtime and run the experiment from the repository root.

```powershell
uv pip install --python .venv/Scripts/python.exe --target .venv/thai-ner-pilot 'python-crfsuite==0.9.12'
$env:PYTHONPATH = (Resolve-Path .venv/thai-ner-pilot).Path
$env:PYTHONIOENCODING = 'utf-8'
.venv/Scripts/python.exe scripts/eval_thai_name_crf.py
```

## Development gate for 90% exact-span F1

The development runner uses only the three previously approved sets, totaling 240 rows. Each evaluation fold holds out a complete set and fits on the other two. Both versions of the original hybrid are compared on the same fold weights. The revised hybrid increases the CRF confidence floor from 0.90 to 0.92 and suppresses candidate spans beginning with common kinship phrases, placeholders, or form instructions.

| Development measure | Matched previous hybrid | Revised hybrid |
| --- | ---: | ---: |
| Out-of-fold exact-span F1 | 72.4% | 73.3% |
| Out-of-fold recall | 62.6% | 61.9% |
| Out-of-fold hard-negative alarms | 5/120 | 2/120 |
| Fit check on all seen rows | — | 85.7% F1 |
| CPU API p95 | — | 12.78 ms |

The revised version passes 25 ms p95 across 600 in-process requests of 2,000 characters. Its out-of-fold F1 falls short of 90%. The augmented CRF with name-lexicon features reached 100% against its own training rows but only 65.2% out-of-fold F1 and 18.69 ms p95. The development comparisons use data that already informed candidate design, so they are unsuitable as a blind acceptance result. The pending blind holdout and frozen candidate remain separate. [Revised run](../../.team/thai-name-crf-development/selected-score.txt) · [Lexicon run](../../.team/thai-name-crf-development/lexicon-score.txt)

```powershell
$env:PYTHONPATH = (Resolve-Path .venv/thai-ner-pilot).Path
$env:PYTHONIOENCODING = 'utf-8'
.venv/Scripts/python.exe scripts/eval_thai_name_crf_dev.py
```

## External training corpus experiment

Two CPU variants used OpenThai-NER-Corpus revision `bdf8f6c58170df95166e75af4a59569cc7904655`. The converter rejected malformed and non-Thai person annotations, reconstructed text from tokens, excluded known standalone honorifics from name spans, and dropped normalized text collisions with the 240 development rows. It retained 548 person rows and sampled 548 negatives. Exact text deduplication cannot establish that the sources are semantically unrelated. Each fit used the public sample and only the two local training folds. The corroborated ensemble kept the previous candidate's local predictions and added new exact spans only when both models predicted the same boundaries. Inference received passage text alone. [OpenThai-NER-Corpus, CC BY 3.0](https://huggingface.co/datasets/JonusNattapong/OpenThai-NER-Corpus)

| Measure | Local hybrid | Public-augmented hybrid | Corroborated ensemble |
| --- | ---: | ---: | ---: |
| Out-of-fold exact-span F1 | 73.3% | 72.0% | 73.1% |
| Out-of-fold recall | 61.9% | 63.9% | 63.2% |
| Out-of-fold hard-negative alarms | 2/120 | 6/120 | 6/120 |
| CPU API p95 | 12.78 ms | 11.28 ms | 11.20 ms |

Both public-data variants improved recall but lost precision. The ensemble's 94.5% F1 on its training rows gives no evidence that it meets the 90% held-out gate. The local hybrid remains the best exact-span candidate among these runs. All three passed the same 600-request in-process CPU latency check at 2,000 characters. The pending blind holdout was outside this experiment. [Public corpus and ensemble run](../../.team/thai-name-crf-development/public-corpus-score.txt)

```powershell
$corpusUrl = 'https://huggingface.co/datasets/JonusNattapong/OpenThai-NER-Corpus/resolve/bdf8f6c58170df95166e75af4a59569cc7904655/ThaiNER.jsonl'
curl.exe --fail --location $corpusUrl --output .venv/open-thai-ner-training.jsonl
$env:PYTHONPATH = (Resolve-Path .venv/thai-ner-pilot).Path
$env:PYTHONIOENCODING = 'utf-8'
.venv/Scripts/python.exe scripts/eval_thai_name_crf_corpus.py
```

## INT8 transformer experiment

The CPU-only ONNX trial used the Xenova conversion of PyThaiNLP ThaiNER v2 at revision `2e9a6fe0da38f8812de0844f61f4e99284ec6352`. The INT8 weights stayed fixed. Each of the three local CRF fits excluded its entire evaluation fold. The best merge kept local spans on overlap and added non-overlapping transformer predictions. Long prompts used overlapping tokenizer windows, with no tail truncation. [Model repository](https://huggingface.co/Xenova/thainer-corpus-v2-base-model) · [Run output](../../.team/thai-name-crf-development/int8-score.txt)

| Candidate | Out-of-fold F1 | Recall | Hard-negative alarms |
| --- | ---: | ---: | ---: |
| Local hybrid | 73.3% | 61.9% | 2/120 |
| INT8 alone | 62.9% | 61.3% | 2/120 |
| INT8 preferred on overlap | 66.5% | 67.7% | 3/120 |
| Local preferred on overlap | 74.1% | 74.8% | 3/120 |

The development fold results select the merge order. The selected INT8 hybrid measured 300.64 ms CPU p95 across 600 in-process API requests of 2,000 characters. It fell short of both the 90% exact-span F1 and 25 ms p95 targets. The pending blind set was excluded.

### Prose-boundary correction

A shorter INT8 span can replace a local span when they begin at the same offset and the removed suffix starts with a recognized phrase such as a conversational question or a pickup action. This leaves an ordinary surname in place. Other INT8 spans can be added if the shorter replacement no longer overlaps them.

On the same development folds, the correction recovered five exact spans and removed four false positives. Exact-span F1 rose from 74.1% to 77.1%, recall from 74.8% to 78.1%, and hard-negative alarms stayed at 3/120. CPU p95 was 275.55 ms across 600 in-process requests at 2,000 characters. Both acceptance targets remain unmet. Four regression cases cover the boundary rule. [Overlap correction run](../../.team/thai-name-crf-development/int8-prose-boundary-score.txt)

### Single-token CPU specialist

A character CRF trained with distinct labels for single- and multiword names. At inference the local hybrid adds only the specialist's standalone-name spans and applies the same prose-boundary rule on overlap. Both fits exclude the entire evaluation fold, and all 240 rows and 155 gold spans are scored. Testing confidence floors of 0.85, 0.70, and 0.55 produced the same fold predictions at the aggregate level.

| Candidate | Out-of-fold F1 | Exact single-token matches | Hard-negative alarms | CPU p95 |
| --- | ---: | ---: | ---: | ---: |
| Local hybrid | 73.3% | 17/54 | 2/120 | 12.78 ms |
| Local plus single-token specialist | 73.0% | 17/54 | 3/120 | 13.89 ms |
| Local plus specialist with public training | 72.5% | 17/54 | 3/120 | 15.22 ms |

The public variant adds 124 single-name examples and 124 negatives from the pinned OpenThai corpus. Both specialists met the 25 ms p95 target on the same 600-request in-process CPU workload but recovered no additional exact single-token names. Even if the local hybrid found all 37 remaining single-token names with no new false positives, its F1 would be 89.0% with its current multiword misses and false positives. The new blind set was outside this experiment. [Local specialist run](../../.team/thai-name-crf-development/single-token-threshold-score.txt) · [Public specialist run](../../.team/thai-name-crf-development/single-token-public-score.txt)

### Multiword and false-positive repair

The previous local hybrid missed 22 multiword spans. Twenty-one had no overlapping prediction, and one had a wrong boundary. Five of the 22 were already present in the raw CRF output before confidence filtering and overlap resolution. Of its 11 false positives, seven overlapped a gold name and four were disjoint. Missing person-field cues and forms such as child honorifics or multi-part surnames accounted for several misses. Adjacent prose, company names, and role-only values accounted for false positives.

The revised local hybrid parses bounded person fields, corrections, and contextual name mentions, and trims adjacent prose and filters role and organization values. A trial that accepted a two-word phrase based on a trailing particle alone raised hard-negative alarms to 17/120. Requiring evidence about who the text refers to removed that source of false alarms.

| Measure | Previous local hybrid | Revised local hybrid |
| --- | ---: | ---: |
| Out-of-fold F1 | 73.3% | 94.2% |
| Exact spans (TP / FP / FN) | 96 / 11 / 59 | 138 / 0 / 17 |
| Recall | 61.9% | 89.0% |
| Exact multiword matches | 79/101 | 99/101 |
| Hard-negative rows flagged | 2/120 | 0/120 |
| CPU API p95 | 12.78 ms | 13.21 ms |

All 240 approved development rows and 155 gold spans were scored. Each CRF fit excluded its evaluation fold. The shared rules were developed after inspecting misses across all three sets, so the numbers are development results and do not establish blind performance. Latency used the same 600 in-process API requests of 2,000 characters. The pending blind holdout was excluded. [Revised run](../../.team/thai-name-crf-development/multiword-refined-score.txt)

### Recall and entity exclusions after blind error analysis

The coverage candidate adds role fields, explicit alias introductions, and name corrections. It keeps prior spans unless an explicit correction splits a merged span, or a recognized prose suffix can be removed. The candidate rejects spans inside social handles and names introduced as studios. Synthetic regression cases verify both exclusions while retaining nearby people.

On the same 240 development rows and 155 gold spans, exact-span F1 rose from 94.2% to 96.3%, recall from 89.0% to 92.9%, and hard-negative alarms stayed at 0/120. All six additional exact matches were single-token names. Each CRF fit excluded its evaluation fold. The new rules were developed using prior error analysis and have no fresh blind score. CPU p95 was 14.50 ms over 600 in-process requests of 2,000 characters. [Coverage run](../../.team/thai-name-crf-development/coverage-score.txt)

## Frozen selective feed-forward OpenVINO INT8 teacher

Frozen on 2026-12-18 from the Pilot 4 teacher. OpenVINO verified 16 of 24 feed-forward projections running in INT8. The first two and last two encoder blocks retained their feed-forward projections in FP32, as did both output-head projections. The 120 verified validation rows yielded **90.41% exact-span F1**, meeting the 90% target, with 66 exact matches, 2 false positives, and 12 misses. There were zero hard-negative false alarms.

| In-process CPU API benchmark | p95 | Over the 25 ms target |
| --- | ---: | ---: |
| Run 1 | 34.42 ms | 37.7% |
| Run 2 | 28.50 ms | 14.0% |

Each run used 600 requests after 20 warmups on six performance cores of the Intel Core i5-13500. The project user accepted latency less than 100% over the 25 ms target for this benchmark, so both runs qualify under the **<50 ms exception**. The recorded result for the original **<25 ms target** is a fail. Training is on hold. [Freeze manifest](../../.team/thai-name-training/teacher-pilot-04-openvino-selective-ffn/freeze.json) · [Benchmark results](../../.team/thai-name-training/teacher-pilot-04-openvino-selective-ffn/results.json)

### Accepted blind holdout results

The project user approved all 96 independently authored blind rows before scoring the frozen OpenVINO INT8 model. It achieved **91.03% exact-span F1**, meeting the 90% target, and **91.67% recall** (66/72 gold spans). There were 7 false-positive spans and 6 missed spans. Hard-negative false alarms occurred on **3/48 rows (6.25%)**.

On the Intel Core i5-13500, the two in-process API runs measured **26.25 ms** and **26.14 ms** p95. Each used 600 requests after 20 warmups, with the blind passages as written. Both runs exceeded the original **<25 ms** target. The project user accepted those readings as a latency exception for this blind benchmark. The model remains frozen and training is on hold. [Blind score report](../../.team/thai-name-int8-blind/score.json) · [Label approval](../../.team/thai-name-int8-blind/approval.json)

## Phase 2 closure

The frozen selective feed-forward OpenVINO INT8 detector is integrated into the guard API in the `person-name` Docker target. Live HTTP checks passed for `strict_pdpa` name masking, `monitor` reporting with `LOG_ONLY`, and original-text span offsets in a long request. The detector also met the blind exact-span F1 target with **91.03%** on 96 approved rows. [Guard API](../api/guard-input.md#thai-person-names-in-cpu-docker) · [Blind score report](../../.team/thai-name-int8-blind/score.json)

CPU Docker exposed 2 CPUs on the Intel Core i5-13500. The measurements used fresh synthetic passages through the HTTP endpoint.

| Workload | Timed requests | Warmups | API p95 |
| --- | ---: | ---: | ---: |
| Short passages (47–80 characters), run 1 | 600 | 20 | 52.28 ms |
| Short passages (47–80 characters), run 2 | 600 | 20 | 54.56 ms |
| Long passage (1,948 characters) | 30 | 3 | 433.05 ms |

All three measurements exceeded the original **<25 ms** target. The project user accepted these specific CPU Docker results as a latency exception and authorized Phase 2 closure. The model stays frozen and training is on hold. [Docker benchmark report](../../.team/thai-name-training/person-name-api-docker-results.json) · [Freeze manifest](../../.team/thai-name-training/teacher-pilot-04-openvino-selective-ffn/freeze.json)
