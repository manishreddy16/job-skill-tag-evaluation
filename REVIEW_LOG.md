# Review Log

**Purpose:** Maintain a transparent record of decisions and checks performed during the job-skill tag evaluation. Entries are marked as owner-confirmed only when the project owner personally confirmed them. This log does not claim that the owner manually reviewed all 50 job descriptions.

## A. Decisions Personally Made by the Project Owner

**Confirmation date: 2026-11-29**

| # | Item | JD | Decision | Effect on metrics |
|---|---|---|---|---|
| D1 | Model tag `API` → approved skill `REST APIs` | JD023 | **Keep** mapping | None |
| D2 | Model tag `Social Media` → `Social Media Marketing` | JD045 | **Keep** mapping | None |
| D3 | `Customer Support` annotated as optional, although it is also the job title | JD029 | **Keep** as optional because the description explicitly lists it under "Nice to have" | None |

**Owner's methodology rule (M1):** Synonym mappings are context-dependent, not universal. A shortened or broader model tag can map to an approved skill only when that specific job description provides clear evidence for the corresponding skill. Mappings must not be applied automatically to unrelated descriptions.

**Owner's instruction (M2):** Do not change decisions merely to improve evaluation scores. Keep existing metrics unless genuine annotation errors are identified.

## B. Corrections Requested by the Owner

- M1 was added to the methodology. Existing results remain unchanged because all 18 synonym-mapped tags are already supported by their respective job descriptions' ground truth.
- The `annotation_source` field was corrected to `automated_rule_extraction+ai_review` so that it does not imply complete manual review. A separate `owner_review` column distinguishes owner-confirmed records from pending records.
- The audit check that reuses the extraction logic was relabelled as a consistency check rather than an independent validation.
- The notebook's local sandbox path was removed.
- The README, notebook, Excel workbook and PDF were updated to reflect the context-dependent synonym rule, AI-tool disclosure and company-name hypothesis.
- No evaluation labels or metrics were changed as part of these documentation corrections.
- An earlier draft of this log incorrectly stated that there were 22 synonym-mapped tags. The corrected count is **18**.

## C. Annotations and Errors Still Awaiting Owner Review

- Ground-truth annotations not explicitly confirmed in Sections A and D remain pending manual review.
- Wrong and Missing predictions not included in the confirmed examples in Section D have not been personally reviewed by the owner.
- The `owner_review` column in the result files identifies confirmed records (`confirmed (D#)`) and records awaiting review (`pending`).
- The project owner has not manually reviewed all 50 job descriptions or all 255 tag-level records.

AI-assisted review and automated checks must not be interpreted as equivalent to complete human verification.

## D. Representative Error Cases Reviewed by the Owner

### Batch 1 — Confirmed 2026-11-29

| # | JD | Item | Owner decision | Effect on metrics |
|---|---|---|---|---|
| D4 | JD008, JD028 | Machine Learning is a required ground-truth skill, explicitly named in the requirements sentence even though it also appears in the job title. The model missed it (FN). | **Keep** | None |
| D5 | JD049 | Customer Support is a required ground-truth skill, explicitly named in the requirements sentence even though it also appears in the job title. The model missed it (FN). | **Keep** | None |
| D6 | JD001 | Model tag `Teamwork` is a wrong prediction (FP). | **Agree** | None |
| D7 | JD031 | Model tag `Communication` is a wrong prediction (FP). Generic boilerplate does not establish the approved skill `Written English` without supporting evidence. | **Agree** | None |

### Batch 2 — Confirmed 2026-11-29

| # | JD | Item | Owner decision | Effect on metrics |
|---|---|---|---|---|
| D8 | JD017, JD033, JD042 | GST, REST APIs and CSS are genuine optional-skill misses (FN). Optional skills remain included in overall recall and are also reported separately. | **Keep** | None |
| D9 | JD007 | Model tag `Kubernetes` is a wrong prediction (FP). | **Agree** | None |
| D10 | JD040 | Model tags `Leadership` and `SAP` are wrong predictions (FP). | **Agree** | None |
| D11 | JD041 | Model tag `Machine Learning` is a wrong prediction (FP), while Power BI remains a missed required skill (FN). | **Agree** | None |
| D12 | P2 failure analysis | Add the company-name association as an untested hypothesis. The small synthetic dataset does not establish causation, and this is not a separate failure category. | **Add** | None; documentation only |

### Batch 3 — Confirmed 2026-11-29

| # | JD | Item | Owner decision | Effect on metrics |
|---|---|---|---|---|
| D13 | JD010 | Interviewing and HR Operations are required skills, and Microsoft Excel is an optional skill. All three are explicitly supported by the description but were omitted by the model (FN). | **Keep** | None |

**Consistent annotation principle:** A skill explicitly named in a requirement or optional statement in the job description counts as ground truth even when the same skill also appears in the job title.

## E. Automated Checks Performed by the Code

The evaluation script performs 13 automated reconciliation checks, including:

- Job ID coverage and uniqueness.
- Approved vocabulary membership.
- Duplicate and double-counting checks.
- Reconciliation of TP + FN with ground-truth totals.
- Reconciliation of TP + FP with predicted-tag totals.
- Agreement between JD-level and tag-level evaluation totals.
- Independent set-based recomputation of TP, FP, FN, precision, recall and F1.

Additional checks:

- Excel Executive Summary formulas were compared against script-generated values; all checks returned OK.
- The notebook independently recomputes the main metrics and compares them with the saved results.
- The consistency check that verifies whether ground-truth skills appear in descriptions reuses the same extraction logic. It is therefore not a fully independent validation.

## F. Reviews Performed by AI (Claude)

- Rule-based extraction was used to identify ground-truth skills, followed by AI-assisted review of the extracted annotations against the description text. This was not a complete manual review by the project owner.
- On 2026-11-29, an AI-assisted project audit re-ran the evaluation script and checked metric reproducibility, CSV output consistency, input-file hashes, notebook execution, Excel/PDF agreement and personal information in project files and metadata.
- AI analysis of the flagged synonym decisions and representative error cases was presented to the project owner. The owner made the decisions recorded in Sections A and D.

## G. Review Status and Limitations

- Owner-confirmed decisions are documented in D1–D13.
- The corresponding records in `ground_truth_annotations.csv` and `tag_level_results.csv` should be marked `confirmed (D#)` in the `owner_review` column.
- All other records remain `pending` until personally reviewed by the project owner.
- The dataset contains 50 synthetic, templated job descriptions. The findings may not generalise to real-world job descriptions or production tagging systems.
- The company-name association described in D12 remains an untested hypothesis.

The evaluation metrics are reproducible from the supplied inputs and code, but complete human verification of all ground-truth annotations remains outstanding.