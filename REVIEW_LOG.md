# Review Log

Purpose: a clear record of who decided and checked what. Entries are only marked "owner" if the project owner personally confirmed them in conversation. No claim is made that the owner manually reviewed all 50 descriptions.

## A. Decisions personally made by the project owner (confirmed 2026-11-29)

| # | Item | JD | Decision | Effect on metrics |
|---|---|---|---|---|
| D1 | Model tag `API` -> approved skill `REST APIs` | JD023 | **Keep** mapping | none (baseline kept) |
| D2 | Model tag `Social Media` -> `Social Media Marketing` | JD045 | **Keep** mapping | none (baseline kept) |
| D3 | `Customer Support` annotated **optional** (it is also the job title) | JD029 | **Keep** as optional: the description explicitly lists it under "Nice to have", regardless of the title | none (baseline kept) |

**Owner's methodology rule (M1), applies to D1 and D2:** synonym mappings are context-dependent, not universal. A shortened or broader model tag can map to an approved skill only when that specific job description gives clear evidence for that specific skill. Mappings must not be applied automatically to unrelated descriptions.

**Owner's instruction (M2):** do not change decisions to improve scores; keep existing metrics unless genuine annotation errors are found.

## B. Corrections requested by the owner
- M1 added to the methodology (see above). Existing results unchanged: all 18 synonym-mapped tags are already supported by their own JD's ground truth.

- Corrections to wording and labelling (requested by the owner, 2026-11-29): `annotation_source` no longer claims manual review (now `automated_rule_extraction+ai_review`, with a separate `owner_review` column); the audit check that reuses the extractor is labelled a consistency check, not an independent check; the notebook no longer prints a local path; README, notebook, Excel and PDF carry the updated AI-tool disclosure, the context-dependent synonym rule and the company-name hypothesis. No label or metric changed.
- Note: an earlier draft of this log said "22" synonym-mapped tags; the correct number is 18.

## C. Annotations still awaiting owner review
- All 227 ground-truth annotations other than those in section A and section D (the owner has not yet reviewed them).
- Step 2 review (representative Wrong / Missing cases): batch 1 confirmed (section D); batches 2 confirmed (section D). Remaining: the other Wrong/Missing errors and all other annotations have NOT been personally reviewed by the owner.

## D. Representative error cases reviewed by owner

**Batch 1 (confirmed by owner 2026-11-29):**

| # | JD | Item | Owner decision | Effect on metrics |
|---|---|---|---|---|
| D4 | JD008, JD028 | Machine Learning is a required ground-truth skill (named in the requirements sentence, although also in the job title); model missed it (FN) | **Keep** | none |
| D5 | JD049 | Customer Support is a required ground-truth skill (named in the requirements sentence, although also the title); model missed it (FN) | **Keep** | none |
| D6 | JD001 | Model tag `Teamwork` is a wrong tag (FP) | **Agree** | none |
| D7 | JD031 | Model tag `Communication` is a wrong tag (FP); generic boilerplate is not mapped to Written English without supporting evidence | **Agree** | none |

**Batch 2 (confirmed by owner 2026-11-29):**

| # | JD | Item | Owner decision | Effect on metrics |
|---|---|---|---|---|
| D8 | JD017, JD033, JD042 | Optional skills GST, REST APIs, CSS are genuine optional-skill misses (FN). Optional skills stay counted in overall recall; optional-skill recall is also reported separately | **Keep** | none |
| D9 | JD007 | Model tag `Kubernetes` is a wrong tag (FP) | **Agree** | none |
| D10 | JD040 | Model tags `Leadership` and `SAP` are wrong tags (FP) | **Agree** | none |
| D11 | JD041 | Model tag `Machine Learning` is a wrong tag (FP); Power BI stays a missed required skill (FN) | **Agree** | none |
| D12 | P2 write-up | Add the company-name association as an **untested hypothesis** (small synthetic dataset; association is not causation). Not a new failure category | **Add** | none (documentation only) |

Consistent principle with D3: a skill named in a requirement/optional sentence of the description counts even if it also appears in the job title.

## E. Automated checks performed by the code
- 13 reconciliation checks in `src/evaluate_skill_tags.py` (ID coverage, vocabulary membership, no duplicates, TP+FN = ground truth, TP+FP = predictions, JD-level vs tag-level sums, independent set-based recomputation of TP/FP/FN and P/R/F1).
- Excel Executive Summary formulas compared to script values (all "OK").
- Notebook independently recomputes metrics and compares with `results/`.
- Limitation: the check "ground-truth skill is named in its description" reuses the same extractor, so it is not fully independent.

## F. Reviews performed by AI (Claude)
- Rule-based extraction of ground truth, followed by an AI review of the extractions against the text (no human review of this step is recorded).
- Audit of the project on 2026-11-29: re-ran the script (metrics reproduced exactly, CSVs byte-identical), checked input-file hashes, notebook for errors, Excel/PDF agreement, and personal information in files and metadata.
- AI analysis of the three flagged decisions (alternatives and metric effects) was presented to the owner, who made the decisions in section A.
