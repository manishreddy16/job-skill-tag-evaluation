# Job-Skill Tag Evaluation

An evaluation (not a model-building) project that audits an existing AI model which predicts the skills required by job descriptions. The model's tags are scored against ground truth annotated from the description text (independently of the model's predictions; AI-assisted, see the disclosure below) for 50 synthetic job descriptions, using precision, recall and F1, with separate recall for required and optional skills.

> **No model was built, trained, fine-tuned or deployed.** This is an evaluation and analysis only.

## Problem statement

A job board uses an AI model to read job descriptions (JDs) and predict required skills. Those predictions drive student-to-job matching:

* a **wrong** tag can match a student to an unsuitable job;
* a **missing** tag can hide a relevant job from a student who is qualified.

## Evaluation objectives

1. Establish ground truth from the description text, independently of the model's predictions.
2. Classify every tag as **Correct (TP)**, **Wrong (FP)** or **Missing (FN)**.
3. Report micro-averaged **precision, recall, F1**, plus **required-skill recall** and **optional-skill recall**, every figure traceable to TP/FP/FN counts.
4. Identify three recurring failure patterns with real examples (original `jd_id` values).
5. Recommend one highest-priority improvement and a measurable validation experiment.

## Dataset

| File | Content |
|---|---|
| `data/job-descriptions-tagged.csv` | 50 JDs; columns `jd_id, title, company, description, model_tags` (tags separated by `;`) |
| `data/skill-list.csv` | 54 approved skills (single column `skill`) |

Both files are byte-identical copies of the inputs (SHA-256 verified). Quality checks found: 50 unique IDs (`JD001`–`JD050`), no missing values, one consistent delimiter, no duplicate tags. Observations that matter: the model emits **non-canonical spellings** of real skills (18 tags, e.g. `Node`, `Excel`, `Postgres`) and **16 tags that are not in the approved vocabulary** (`Leadership`, `Teamwork`, `Problem Solving`, `Communication`, `Time Management`). Every description also contains the boilerplate sentence "Good communication matters in this team."

## Methodology

1. **Annotate** each JD from its description text only (titles are not evidence). Extraction was automated and rule-based (whole-word, case-sensitive, longest-match-first, sentence-level requirement cues); an AI assistant then reviewed the extractions against the description text. This is **not** a human review of all 50 descriptions; the decisions the project owner personally confirmed are recorded in [`REVIEW_LOG.md`](REVIEW_LOG.md).
2. **Normalise** model tags with a documented synonym table, then classify each tag as Correct / Wrong / Missing.
3. **Score** with micro-averaged counts pooled over all JDs.
4. **Audit**: 13 automated reconciliation checks (IDs, vocabulary membership, no double counting, totals reconcile, independent set-based recomputation of TP/FP/FN/P/R/F1). One check (ground-truth skills re-found in their descriptions) reuses the extractor and is labelled a consistency check, not an independent one. The notebook repeats the independent recomputation.

Two extraction bugs were found and fixed during development, and are worth knowing about because they are the traps this task contains:

* a skill name inside the **job title** ("as a Machine Learning Intern") must not count as a requirement;
* "Research" must not be extracted from inside the approved skill "User Research".

## Ground-truth policy

* A skill is in the ground truth if the description explicitly names an approved skill in a sentence that expects or desires it. Names are kept exactly as in `skill-list.csv`. A skill that is also the job title still counts when the description names it in a requirement or optional sentence (owner-confirmed for JD029, JD008, JD028, JD049).
* Generic phrases ("Good communication matters") and the generic word "APIs" are **not** skill mentions. Related skills are never merged (HTML ≠ CSS ≠ JavaScript; SQL ≠ PostgreSQL).
* A tag is **Wrong** if it is outside the vocabulary (and has no justified synonym) or the description does not support it. In-vocabulary wrong tags are verified to be absent from the description.
* **Optional skills** ("Bonus if you have used…", "Nice to have:", "…is a plus, not a must") are still valid skill mentions: predicting one is a TP, omitting one is an FN. They are marked separately and reported in their own recall figure; they are never treated as mandatory.
* Result: **227 ground-truth skills (177 required, 50 optional)**. Overrides of the rule extraction: **0** (the AI review proposed no changes and none of the owner-confirmed decisions changed a label).

### Synonym normalisation (model tag → approved skill)

| Model tag | Approved skill | Note |
|---|---|---|
| `Node` | Node.js | same runtime |
| `Excel` | Microsoft Excel | same product |
| `Postgres` | PostgreSQL | same database |
| `JS` | JavaScript | standard abbreviation |
| `ML` | Machine Learning | standard abbreviation |
| `Financial Modeling` | Financial Modelling | spelling variant |
| `API` | REST APIs | **judgement call** (flagged) |
| `Social Media` | Social Media Marketing | **judgement call** (flagged) |

**Mappings are context-dependent, not universal (owner rule).** A shortened or broader model tag maps to an approved skill only when that job description gives clear evidence for that specific skill; mappings are never applied automatically to unrelated descriptions. In the code a mapped tag is Correct only if the mapped skill is in that JD's ground truth, otherwise it is Wrong. All 18 synonym-mapped tags in this data are supported by their own JD. The two flagged mappings were confirmed by the owner (`API` in JD023, `Social Media` in JD045).

Soft skills are deliberately **not** mapped (e.g. `Communication` is not `Written English`). Re-running without the two flagged mappings gives TP 170, FP 30, FN 57 (precision 85.0%, recall 74.9%, F1 79.6%), so conclusions do not depend on them.

## Results

Evaluated over **200 predicted tags** and **227 ground-truth skills** in **50 JDs**.

| Metric | Value | Derivation |
|---|---|---|
| True positives (TP) | **172** | correct tags |
| False positives (FP) | **28** | wrong tags |
| False negatives (FN) | **55** | missing skills |
| **Precision** | **86.0%** | 172 / (172 + 28) |
| **Recall** | **75.8%** | 172 / (172 + 55) |
| **F1** | **80.6%** | 2PR / (P + R) |
| Required-skill recall | 85.9% | 152 / 177 |
| Optional-skill recall | 40.0% | 20 / 50 |
| Exact-match JDs (no wrong, no missing) | 4 / 50 | |
| JDs with ≥1 wrong or missing tag | 46 / 50 | 25 with a wrong tag; 38 with a missing skill |

Precision measures how many predicted tags are correct (false matches); recall measures how many supported skills were found (hidden opportunities). Zero denominators are reported as `n/a` rather than 0.

## Failure analysis

Every one of the 83 errors (28 FP + 55 FN) is assigned to a bucket in `results/error_analysis.csv`.

**P1: Generic soft-skill tags outside the approved vocabulary (16 FPs, 16 JDs).** `Leadership` ×7, `Teamwork` ×3, `Problem Solving` ×3, `Communication` ×2, `Time Management` ×1. They can never match a student's approved-skill profile, add noise, and `Communication` shows the model reacting to boilerplate present in all 50 JDs.
* **JD026** (UI/UX Design Intern): predicted `Leadership`; the JD lists Wireframing, Design Systems, Figma (+ Prototyping as optional) and never mentions leadership.
* **JD001** (Data Analyst Intern): predicted `Teamwork`; the JD names Python, Statistics, Microsoft Excel (+ Data Cleaning optional).
* **JD023** (Backend Developer Intern): predicted `Communication`; only the generic sentence "Good communication matters in this team" exists, and it is not equivalent to the approved skill `Written English`.

**P2: Unsupported in-vocabulary technical tags / domain drift (12 FPs, 12 JDs).** `SAP` ×4, `Kubernetes` ×3, `Blockchain` ×3, `Machine Learning` ×2. Because these are approved skills, they *will* match students who hold them, producing false matches that pass vocabulary validation.

*Observation (untested hypothesis, not a separate failure category):* each of these tags appears under a single company: `Kubernetes` at Lumen Cloud Systems (3 of its 4 JDs), `Blockchain` at Kosha Fintech (3 of 5), `Machine Learning` at Nimbus AI Labs (2 of 2) and `SAP` at Orbit Logistics (4 of 5). This may suggest the model is influenced by company names rather than the JD text, but with only 50 small, synthetic JDs the association does not establish causation and was not tested.
* **JD007** (Finance Intern): predicted `Kubernetes`; the JD lists Financial Modelling, Microsoft Excel, Accounting, GST.
* **JD040** (HR Intern): predicted `SAP`; the JD lists Recruiting, Interviewing, Microsoft Excel.
* **JD041** (Data Analyst Intern): predicted `Machine Learning`; the JD lists Power BI, Data Cleaning, Microsoft Excel (+ SQL optional).

**P3: Systematic omission of optional skills (30 FNs, 30 JDs).** 30 of 50 optional skills are missed (optional recall 40.0% vs required recall 85.9%), across all three phrasings ("Bonus if you have used" 11/20 missed, "is a plus, not a must" 11/15, "Nice to have" 8/15). Students who hold these skills are not surfaced for the role.
* **JD017** (Finance Intern): "Bonus if you have used GST"; model tagged Tally, Accounting, Financial Modeling and omitted GST.
* **JD033** (Backend Developer Intern): "Nice to have: REST APIs"; all four required skills tagged, REST APIs omitted.
* **JD042** (Frontend Developer Intern): "CSS is a plus, not a must"; JavaScript, React, Git tagged, CSS omitted.

A further 25 **required** skills (20 JDs) are also missed (e.g. JD010 has only 1 of its 3 required skills tagged); these are spread over many skills with no consistent trigger, so they are reported as "other", not as a fourth pattern.

## Proposed improvement (not implemented)

**Evidence-grounded, vocabulary-constrained tagging** (addresses P1 and P2, i.e. all 28 FPs). Add a verification layer after the tagger: a tag is emitted only if it (a) maps to an approved skill, by exact name or a documented synonym such as `Node` → `Node.js`, and (b) comes with a verbatim JD span that supports it. Tags failing either test are dropped, and canonical names are emitted.

*Why first:* unsupported tags are never valid, occur in half the JDs and cause wrong matches; the fix is deterministic, needs no retraining and is easy to measure. P3 omissions are lower-severity and fixing them risks adding new FPs, so they are the next priority.

*Validation (proposed, not run):* run the tagger with the layer on the same 50 JDs and score against this ground truth. Pre-registered success criteria: precision rises above 86.0%; FP falls sharply; **TP does not fall** (recall, required recall and optional recall not below baseline); **no new FPs**. Add ablations (vocabulary constraint only vs evidence check only) and a fresh independently annotated JD set, because these 50 synthetic JDs are highly templated.

## Repository structure

```
job-skill-tag-evaluation/
├── README.md
├── REVIEW_LOG.md                 # who decided / reviewed what (owner vs AI vs code)
├── HANDOFF.md                    # project state + continuation prompt
├── requirements.txt
├── .gitignore
├── data/
│   ├── job-descriptions-tagged.csv   # input (unchanged)
│   └── skill-list.csv                # input (unchanged)
├── notebooks/
│   └── skill_tag_evaluation.ipynb    # executed notebook, 14 sections
├── src/
│   ├── evaluate_skill_tags.py        # annotation, evaluation, metrics, audits, CLI
│   └── report_writers.py             # Excel + one-page PDF writers (added helper module)
└── results/
    ├── evaluation_results.xlsx       # 6-sheet workbook
    ├── jd_level_results.csv
    ├── tag_level_results.csv
    ├── ground_truth_annotations.csv
    ├── error_analysis.csv
    └── analysis_report.pdf           # one page
```

`src/report_writers.py` is the only deviation from the requested layout; it keeps report formatting separate from evaluation logic.

## Installation

Python 3.10+ (tested on 3.12).

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run the notebook

```bash
jupyter nbconvert --to notebook --execute --inplace notebooks/skill_tag_evaluation.ipynb
```

or open `notebooks/skill_tag_evaluation.ipynb` in Jupyter/VS Code and run all cells (any working directory works). It re-derives all metrics, independently recomputes TP/FP/FN/P/R/F1 with plain set logic, and checks consistency with the saved result files. It does not overwrite `results/`.

## Run the script

```bash
python src/evaluate_skill_tags.py                       # defaults: data/ -> results/
python src/evaluate_skill_tags.py --data-dir data --results-dir results
```

It prints the headline metrics, runs the audit checks (non-zero exit on failure) and regenerates all six files in `results/`. The workbook's formulas are recalculated when opened in Excel/LibreOffice; the copy in this repository was already recalculated.

## Output descriptions

| File | Content |
|---|---|
| `evaluation_results.xlsx` | *Executive Summary* (formula-driven counts and metrics checked against the script), *JD-Level Evaluation*, *Tag-Level Evaluation*, *Ground Truth*, *Error Analysis*, *Methodology* (all filterable) |
| `jd_level_results.csv` | One row per JD: ground truth, model tags, correct/wrong/missing, TP/FP/FN, required/optional split, P/R/F1 |
| `tag_level_results.csv` | One row per evaluated tag: label, requirement type, error reason, evidence/note, owner-review status (255 rows = 172 Correct + 28 Wrong + 55 Missing) |
| `ground_truth_annotations.csv` | 227 annotations: canonical skill, required/optional, evidence sentence, review note, annotation source (`automated_rule_extraction+ai_review`), owner-review status (`confirmed (D#)` or `pending`) |
| `error_analysis.csv` | All 83 errors with pattern assignment and evidence |
| `analysis_report.pdf` | One-page summary |

## Review record

The full record is in [`REVIEW_LOG.md`](REVIEW_LOG.md). In short:

* **Decisions personally confirmed by the project owner (D1-D12):** the two flagged synonym mappings and JD029; the rule that synonym mappings are context-dependent; that a skill also appearing in the job title still counts when the description names it (JD008, JD028, JD049); that optional skills stay counted (JD017, JD033, JD042); that specific tags are wrong predictions (Teamwork JD001, Communication JD031, Kubernetes JD007, Leadership and SAP JD040, Machine Learning JD041); and the wording of the company-name hypothesis. None of these changed a label or a metric.
* **Items marked in the result files:** 10 of 227 ground-truth annotations and 16 of 255 tag-level rows are marked `confirmed (D#)` in the `owner_review` column; every other row is `pending`.
* **Automated checks (code):** 13 reconciliation checks, an independent set-based recomputation, workbook formulas compared with script values.
* **AI review (Claude):** rule-based extraction plus an AI review of the annotations against the text.

## AI Tool Usage Disclosure

This project was led and directed by me, with AI tools used selectively as productivity and development assistants.

**My Contributions**
* Understood the problem statement and established the objectives of the evaluation.
* Defined and directed the evaluation approach, including the criteria for correct (TP), wrong (FP) and missing (FN) skill tags.
* Made the decisions on synonyms and optional skills: confirmed the three flagged items (`API` to REST APIs, `Social Media` to Social Media Marketing, JD029 Customer Support as optional), set the rule that synonym mappings are context-dependent, and confirmed that optional skills remain counted in recall.
* Directed the data-analysis workflow and the development of the evaluation pipeline.
* Examined the evaluation results and investigated model failure patterns, personally reviewing and confirming a set of representative wrong and missing tags (see `REVIEW_LOG.md`) and approving the wording of the company-name hypothesis as untested.
* Reviewed the generated outputs and directed corrections (for example, labelling AI-assisted annotations accurately and clarifying an audit check).
* Organised the project deliverables and prepared the repository for submission.

**AI Assistance**
* **ChatGPT:** used to clarify the assignment requirements, discuss evaluation methodology, plan the project structure and support analytical decision-making.
* **Claude:** used selectively for Python implementation, data processing, annotation suggestions (rule-based extraction and AI review), metric calculations, report generation and technical documentation.

**What was AI-assisted and what was not verified by me**
* The code, the ground-truth annotations and the generated reports were produced with AI assistance.
* I have **not** independently annotated all 50 descriptions, manually verified every result or written every line of code. Annotations outside the items listed in `REVIEW_LOG.md` were reviewed by the AI and automated checks only, and are marked `pending` in `owner_review`.
* The evaluation approach, analytical direction and final project decisions were guided by me.

### Manual verification checklist (remaining)

- [x] Confirm the two flagged synonym mappings and the JD029 treatment (done; D1-D3).
- [x] Review representative Wrong and Missing cases: soft-skill FPs, in-vocabulary FPs, title-skill FNs, optional-skill FNs (done for the cases in `REVIEW_LOG.md`; D4-D11).
- [ ] Read the remaining descriptions (ideally all 50) against `results/ground_truth_annotations.csv`; rows marked `pending` have not been personally reviewed.
- [ ] Spot-check further rows of `tag_level_results.csv` (filter `owner_review = pending`).
- [ ] Re-run the script and notebook on your machine (see instructions above) and confirm the same metrics.
