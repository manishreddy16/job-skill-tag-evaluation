# HANDOFF: Job-Skill Tag Evaluation

**Status: FINAL (review, documentation and QA complete).** Remaining work is optional human verification only (see "Remaining limitations").
Every number below is final for the annotation policy documented here and is identical across the script, notebook, CSVs, workbook, PDF and README.

## Final metrics (verified by re-running `src/evaluate_skill_tags.py`)
- 50 JDs; 54 approved skills; 200 predicted tags; 227 ground-truth skills (177 required, 50 optional).
- **TP 172, FP 28, FN 55**; precision 0.8600 (86.0%), recall 0.7577 (75.8%), F1 0.8056 (80.6%).
- Required recall 152/177 = 85.9%; optional recall 20/50 = 40.0%.
- Exact-match JDs 4; JDs with >=1 error 46 (25 with a wrong tag, 38 with a missing skill).
- Sensitivity (flagged synonyms not mapped): TP 170, FP 30, FN 57; P 85.0%, R 74.9%, F1 79.6%.
- 13/13 automated audit checks pass.

## Corrections made in this continuation (no label or metric changed)
- `annotation_source` previously read `rule_extraction+manual_review` for all 227 rows, which overclaimed human review. It is now `automated_rule_extraction+ai_review`; a new `owner_review` column (`confirmed (D#)` / `pending`) marks the items the project owner personally confirmed (10 of 227 ground-truth rows; 16 of 255 tag-level rows). Also added to the workbook.
- The audit check "ground-truth skill is named in its description" reuses the extractor; it is now labelled a consistency check, not an independent check.
- The notebook printed a local sandbox path; it now prints only the folder name. Notebook, README and workbook wording on "independent"/"manual review" corrected.
- Added the owner's context-dependent synonym rule (see below) and the company-name observation to the P2 write-up (untested hypothesis, not a new failure category).
- Replaced the AI-tool disclosure (README, short version in PDF, notebook footer).

## Final annotation decisions (owner-confirmed; details in `REVIEW_LOG.md`)
- D1 `API` -> REST APIs kept (JD023). D2 `Social Media` -> Social Media Marketing kept (JD045). D3 JD029 Customer Support kept as optional ("Nice to have").
- M1 synonym mappings are **context-dependent**: a shortened/broader tag maps to an approved skill only when that JD gives clear evidence for that specific skill. Code: a mapped tag is Correct only if the mapped skill is in that JD's ground truth.
- D4/D5 skills named in a requirements sentence count even when they are also the title (Machine Learning JD008, JD028; Customer Support JD049).
- D6-D11 confirmed wrong tags: Teamwork (JD001), Communication (JD031), Kubernetes (JD007), Leadership and SAP (JD040), Machine Learning (JD041); Power BI (JD041) is a missed required skill.
- D8 optional skills stay counted in recall (GST JD017, REST APIs JD033, CSS JD042 are genuine misses); optional recall also reported separately.
- D12 company-name association added to P2 as an untested hypothesis.
- Other policy (unchanged): evidence = description text only; whole-word, case-sensitive, longest-match-first matching; generic "APIs" and boilerplate communication are not skills; soft skills not mapped to approved skills.

## Failure patterns
- P1 soft skills outside vocabulary: 16 FP. P2 unsupported in-vocabulary tags: 12 FP (clustered by company: Kubernetes/Lumen Cloud Systems, Blockchain/Kosha Fintech, Machine Learning/Nimbus AI Labs, SAP/Orbit Logistics; untested hypothesis). P3 omitted optional skills: 30 FN. Other: 25 missed required skills.
- Proposed improvement (not implemented): evidence-grounded, vocabulary-constrained tagging.

## Remaining limitations
- Ground truth is AI-assisted. Only the items in `REVIEW_LOG.md` (D1-D12) are owner-confirmed; 217 of 227 annotations are `pending` owner review. The owner has not manually reviewed all 50 descriptions.
- The 50 JDs are synthetic and templated (each has exactly one optional skill), so scores may not generalise. The company-name association is untested and not causal evidence.
- The notebook was executed in the build environment with a small custom runner because Jupyter/nbconvert were not installed there. Re-run it with Jupyter locally (command below) to refresh outputs natively.
- The two flagged synonym mappings are judgement calls, but the sensitivity run shows the conclusions do not depend on them.

## Final file structure
```
job-skill-tag-evaluation/
  README.md  REVIEW_LOG.md  HANDOFF.md  requirements.txt  .gitignore
  data/       job-descriptions-tagged.csv  skill-list.csv        (unchanged inputs)
  notebooks/  skill_tag_evaluation.ipynb
  src/        evaluate_skill_tags.py  report_writers.py
  results/    evaluation_results.xlsx  jd_level_results.csv  tag_level_results.csv
              ground_truth_annotations.csv  error_analysis.csv  analysis_report.pdf (1 page)
```

## How to run
```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python src/evaluate_skill_tags.py                      # expect TP 172 / FP 28 / FN 55, 13/13 audit checks
jupyter nbconvert --to notebook --execute --inplace notebooks/skill_tag_evaluation.ipynb
```

## Continuation prompt (paste into a new Claude conversation with the ZIP uploaded)
```
I am continuing a finished AI/ML evaluation project (job-skill tag evaluation). I have uploaded the project ZIP. Read HANDOFF.md, REVIEW_LOG.md and README.md first. Do not start over and do not build any model. Then:
1. Install requirements.txt, run src/evaluate_skill_tags.py and confirm TP 172, FP 28, FN 55 (P 0.8600, R 0.7577, F1 0.8056).
2. Help me review more of the annotations marked "pending" in the owner_review column of results/ground_truth_annotations.csv, in small batches: show the description, model tags, ground truth and the effect on TP/FP/FN, and wait for my confirmation.
3. Record each decision I make in REVIEW_LOG.md. If I change a label or rule, update src/evaluate_skill_tags.py, regenerate all result files, re-run the notebook, keep the PDF on one page, and update README.md and HANDOFF.md so all numbers agree.
Never claim that I reviewed something unless I said so, and never change labels merely to improve the metrics.
```
