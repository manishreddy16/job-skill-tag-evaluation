# Job-Skill Tag Evaluation

An evaluation project that audits an existing AI model's skill predictions across 50 synthetic job descriptions. The model's predicted skills are compared against a ground-truth set derived from the job description text and an approved skill vocabulary.

The evaluation measures precision, recall and F1-score, with separate recall metrics for required and optional skills. It also investigates recurring prediction errors and proposes an improvement to the tagging process.

> **Scope:** This project evaluates an existing model. No model was built, trained, fine-tuned or deployed.

## Problem Statement

A job board uses an AI model to identify skills from job descriptions. These predictions influence student-to-job matching.

- **Wrong predictions** may match students with jobs for which they do not have the required skills.
- **Missing predictions** may prevent qualified students from discovering relevant opportunities.

The objective is to assess the quality of the predicted skill tags and identify opportunities to improve the system.

## Evaluation Objectives

1. Establish ground truth from the job description text using an approved skill vocabulary.
2. Classify predicted tags as Correct (TP), Wrong (FP) or Missing (FN).
3. Calculate precision, recall and F1-score.
4. Report required-skill recall and optional-skill recall separately.
5. Identify recurring model failure patterns using specific job description examples.
6. Recommend an improvement and define a measurable validation approach.

## Dataset

| File | Description |
|---|---|
| `data/job-descriptions-tagged.csv` | 50 job descriptions with titles, companies, descriptions and model-predicted tags |
| `data/skill-list.csv` | Approved vocabulary containing 54 skills |

Both input files are preserved unchanged.

The dataset contains 50 unique job IDs (`JD001`–`JD050`). The model predictions include both non-canonical skill names and tags outside the approved vocabulary.

**Dataset limitation:** The job descriptions are synthetic and templated. Results should therefore be interpreted within the scope of this dataset rather than as a measure of real-world model performance.

## Methodology

The evaluation follows four main stages.

### 1. Ground-Truth Annotation

Ground truth was derived from the job description text rather than from the model's predictions.

A rule-based extraction process identifies approved skills using whole-word matching, sentence-level requirement cues and longest-match-first handling. An AI assistant reviewed the extracted annotations against the description text.

This was an AI-assisted annotation process, not a complete manual review of all 50 descriptions. The project owner's confirmed decisions are documented in `REVIEW_LOG.md` and marked in the result files.

### 2. Tag Normalisation

Model predictions were mapped to approved skill names using a documented synonym table.

Mappings are context-dependent: a model tag is accepted only when the specific job description supports the corresponding approved skill.

### 3. Evaluation

Each prediction is classified as:

- **True Positive (TP):** A predicted tag supported by the job description.
- **False Positive (FP):** A predicted tag that is unsupported or invalid.
- **False Negative (FN):** An approved skill supported by the description but not predicted.

Metrics are calculated using micro-averaged counts across all 50 job descriptions.

### 4. Validation and Auditing

The evaluation script performs 13 automated reconciliation checks, including:

- Unique job ID validation.
- Vocabulary and annotation consistency.
- Duplicate and double-counting checks.
- Reconciliation of TP, FP and FN totals.
- Independent set-based recomputation of the main metrics.

One ground-truth consistency check reuses the extraction logic and is not treated as an independent validation. The notebook also independently recomputes the main metrics using set-based logic.

## Ground-Truth Policy

- A skill is included when the description explicitly names an approved skill in a sentence expressing a requirement or preference.
- Job titles alone are not evidence. However, a skill appearing in the title is counted when the description independently names it in a requirement or optional statement.
- Generic phrases such as "Good communication matters in this team" do not establish a specific approved skill.
- Related skills are not automatically treated as equivalent. For example, HTML, CSS and JavaScript are separate skills.
- Optional skills are included in the overall evaluation. Predicting an optional skill counts as a TP; omitting it counts as an FN. Optional recall is also reported separately.

### Synonym Normalisation

| Model tag | Approved skill |
|---|---|
| Node | Node.js |
| Excel | Microsoft Excel |
| Postgres | PostgreSQL |
| JS | JavaScript |
| ML | Machine Learning |
| Financial Modeling | Financial Modelling |
| API | REST APIs |
| Social Media | Social Media Marketing |

The final two mappings are context-dependent judgement calls confirmed by the project owner for JD023 and JD045 respectively. They are not universal equivalences.

Soft-skill tags are not automatically mapped to other approved skills. For example, `Communication` is not treated as equivalent to `Written English`.

The ground truth contains **227 skills: 177 required and 50 optional**.

## Results

The evaluation covers 200 predicted tags across 50 job descriptions.

| Metric | Result |
|---|---:|
| True Positives (TP) | 172 |
| False Positives (FP) | 28 |
| False Negatives (FN) | 55 |
| Precision | **86.0%** |
| Recall | **75.8%** |
| F1-score | **80.6%** |
| Required-skill recall | **85.9% (152/177)** |
| Optional-skill recall | **40.0% (20/50)** |
| Exact-match job descriptions | 4/50 |

Precision measures how many predicted tags are correct. Recall measures how many supported skills are successfully identified. F1-score balances precision and recall.

## Failure Analysis

The 83 identified errors consist of 28 false positives and 55 false negatives. Three recurring patterns were identified.

### P1. Generic Soft-Skill Predictions Outside the Approved Vocabulary

**16 false positives across 16 job descriptions.**

The model predicts generic tags such as Leadership, Teamwork, Problem Solving, Communication and Time Management, even when those skills are not supported by the description or are not in the approved vocabulary.

Examples:

- **JD026:** Leadership was predicted, although the description focuses on Wireframing, Design Systems and Figma.
- **JD001:** Teamwork was predicted without supporting evidence in the description.
- **JD023:** Communication was predicted based on generic boilerplate rather than an explicit approved skill.

### P2. Unsupported Technical Tags and Domain Drift

**12 false positives across 12 job descriptions.**

The model sometimes predicts approved technical skills that are not supported by the corresponding job description. Because these skills exist in the approved vocabulary, they can create misleading matches.

Examples:

- **JD007:** Kubernetes was predicted for a Finance Intern position.
- **JD040:** SAP was predicted for an HR Intern position.
- **JD041:** Machine Learning was predicted for a Data Analyst Intern position, while Power BI was missed.

**Untested observation:** Some unsupported technical tags appear repeatedly alongside particular company names in this synthetic dataset. This may indicate a company-name association, but the small dataset does not establish causation. This remains a hypothesis, not a confirmed failure category.

### P3. Systematic Omission of Optional Skills

**30 false negatives across 30 job descriptions.**

Only 20 of the 50 optional skills were identified, resulting in 40.0% optional-skill recall compared with 85.9% required-skill recall.

Examples:

- **JD017:** GST was mentioned as a bonus skill but was not predicted.
- **JD033:** REST APIs was listed as a nice-to-have skill but was omitted.
- **JD042:** CSS was described as a plus, but the model did not predict it.

Another 25 required skills were missed across 20 job descriptions. These misses were spread across different skills without one consistent trigger and are therefore treated as other errors.

## Proposed Improvement

### Evidence-Grounded, Vocabulary-Constrained Tagging

A verification layer should be added after the existing tagging model.

A predicted tag should be accepted only when:

1. It maps to a skill in the approved vocabulary, either by exact name or a documented synonym.
2. The job description contains supporting text evidence for that skill.
3. The output uses the canonical approved skill name.

Unsupported tags should be rejected before they are used for student-to-job matching.

This improvement targets the 28 false positives identified in the evaluation. It is a proposal and has not been implemented or tested in this project.

### Proposed Validation Plan

Evaluate the existing tagging model with and without the verification layer using the same 50 job descriptions and ground truth.

Success criteria:

- Precision improves beyond the baseline of 86.0%.
- False positives decrease.
- True positives do not decrease.
- Required-skill and optional-skill recall do not fall below their baseline values.
- No new false positives are introduced.

Additional testing should include separate ablation experiments for vocabulary validation and evidence verification, followed by evaluation on a fresh, independently annotated dataset.

## Repository Structure

```text
job-skill-tag-evaluation/
├── README.md
├── REVIEW_LOG.md
├── requirements.txt
├── .gitignore
├── data/
│   ├── job-descriptions-tagged.csv
│   └── skill-list.csv
├── notebooks/
│   └── skill_tag_evaluation.ipynb
├── src/
│   ├── evaluate_skill_tags.py
│   └── report_writers.py
└── results/
    ├── evaluation_results.xlsx
    ├── jd_level_results.csv
    ├── tag_level_results.csv
    ├── ground_truth_annotations.csv
    ├── error_analysis.csv
    └── analysis_report.pdf
```

## Installation

**Requirements:** Python 3.10 or later.

Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Running the Project

### Run the Evaluation Script

```bash
python src/evaluate_skill_tags.py
```

To specify input and output directories:

```bash
python src/evaluate_skill_tags.py --data-dir data --results-dir results
```

The script calculates evaluation metrics, performs automated checks and generates the result files.

### Run the Notebook

```bash
jupyter nbconvert --to notebook --execute --inplace notebooks/skill_tag_evaluation.ipynb
```

Alternatively, open the notebook in Jupyter or VS Code and execute all cells.

The notebook presents the analysis and independently recomputes the main evaluation metrics.

## Output Files

| File | Description |
|---|---|
| `evaluation_results.xlsx` | Executive summary, JD-level evaluation, tag-level evaluation, ground truth, error analysis and methodology |
| `jd_level_results.csv` | Evaluation results for each job description |
| `tag_level_results.csv` | Individual Correct, Wrong and Missing tag classifications |
| `ground_truth_annotations.csv` | Extracted skills, requirement types, evidence and review status |
| `error_analysis.csv` | False-positive and false-negative analysis with failure-pattern assignments |
| `analysis_report.pdf` | One-page summary of the evaluation |

## Review and Quality Assurance

The project includes `REVIEW_LOG.md`, which records the project owner's confirmed decisions, AI-assisted review and automated validation.

- 10 of 227 ground-truth annotations are marked as owner-confirmed.
- 16 of 255 tag-level records are marked as owner-confirmed.
- Other records remain marked as pending manual review.
- The evaluation script passed all 13 automated audit checks.
- The notebook was executed successfully using Jupyter.

The results are reproducible from the supplied input files and evaluation script. Pending annotations should be manually reviewed before treating the ground truth as fully human-validated.

## AI Tool Usage Disclosure

This project was directed by me, with AI tools used as productivity and development assistants.

**My Contributions**
- Defined the evaluation approach and criteria for Correct, Wrong and Missing skill tags.
- Made decisions on synonym handling and the treatment of optional skills.
- Reviewed selected examples of incorrect and missing predictions and confirmed the decisions documented in `REVIEW_LOG.md`.
- Directed the analysis of evaluation results and failure patterns.
- Reviewed the generated deliverables and directed documentation and methodology corrections.

**AI Assistance**
- **ChatGPT:** Used to discuss evaluation methodology, clarify requirements, plan the project structure and support analytical decision-making.
- **Claude:** Used for Python implementation assistance, data processing, annotation suggestions, metric calculations, report generation and technical documentation.

**Verification Limitations**

The implementation, ground-truth annotations and generated reports involved AI assistance. I have not independently annotated all 50 job descriptions or manually verified every result. Records not listed as owner-confirmed in `REVIEW_LOG.md` remain pending manual review.

The final evaluation decisions and project direction were guided by me.