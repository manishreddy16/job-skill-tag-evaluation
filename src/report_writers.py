"""Excel and one-page PDF writers for the skill-tag evaluation (no evaluation logic here)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

FONT = "Arial"
HDR_FILL = PatternFill("solid", fgColor="1F3864")
SEC_FILL = PatternFill("solid", fgColor="D9E2F3")
LABEL_FILLS = {"Correct": "E2EFDA", "Wrong": "F8CBAD", "Missing": "FFE699"}
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

TAG_SHEET, JD_SHEET, GT_SHEET = "Tag-Level Evaluation", "JD-Level Evaluation", "Ground Truth"


def _pct(v):
    return "n/a" if v is None else f"{v * 100:.1f}%"


def _hdr(ws, row, headers, widths=None):
    for c, h in enumerate(headers, 1):
        cell = ws.cell(row=row, column=c, value=h)
        cell.font = Font(name=FONT, bold=True, color="FFFFFF", size=10)
        cell.fill = HDR_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = BORDER
    if widths:
        for c, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(c)].width = w


def _body(ws, r1, r2, ncols, wrap_cols=()):
    for row in ws.iter_rows(min_row=r1, max_row=r2, max_col=ncols):
        for cell in row:
            cell.font = Font(name=FONT, size=10)
            cell.border = BORDER
            cell.alignment = Alignment(wrap_text=cell.column in wrap_cols, vertical="top")


def _section(ws, row, text, ncols=6):
    ws.cell(row=row, column=1, value=text)
    for c in range(1, ncols + 1):
        ws.cell(row=row, column=c).fill = SEC_FILL
        ws.cell(row=row, column=c).font = Font(name=FONT, bold=True, size=11)


def _df_rows(ws, df, start_row=2):
    for i, row in enumerate(df.itertuples(index=False), start_row):
        for c, v in enumerate(row, 1):
            ws.cell(row=i, column=c, value=v)
    return start_row + len(df) - 1


# --------------------------------------------------------------------------- #
def write_excel(ctx: dict, path: Path) -> None:
    jd_level, tag, gt, m = ctx["jd_level"], ctx["tag"], ctx["gt"], ctx["metrics"]
    ea, pol = ctx["error_analysis"], ctx["policy"]
    wb = Workbook()

    # ---- Tag-level sheet (built first; other sheets reference it with formulas)
    ws_t = wb.active
    ws_t.title = "Executive Summary"          # renamed order fixed below
    ws_jd = wb.create_sheet(JD_SHEET)
    ws_tag = wb.create_sheet(TAG_SHEET)
    ws_gt = wb.create_sheet(GT_SHEET)
    ws_ea = wb.create_sheet("Error Analysis")
    ws_me = wb.create_sheet("Methodology")
    ws_ex = ws_t

    # Tag-level
    th = ["JD ID", "Job Title", "Skill (canonical, or raw tag if out-of-vocabulary)", "Raw Model Tag",
          "In Ground Truth?", "In Model Prediction?", "Label (Correct/Wrong/Missing)", "Requirement Type",
          "Error Reason", "Normalisation", "Evidence / Annotation Note", "Owner Review"]
    _hdr(ws_tag, 1, th, [9, 24, 26, 18, 12, 12, 16, 14, 24, 16, 90, 18])
    t2 = tag.copy()
    t2["notes"] = [(" | ".join(x for x in [e, n] if x)) for e, n in zip(t2.evidence, t2.note)]
    out = pd.DataFrame({"a": t2.jd_id, "b": t2.title, "c": t2.skill, "d": t2.raw_model_tag,
                        "e": t2.in_ground_truth.map({True: "Yes", False: "No"}),
                        "f": t2.in_model_prediction.map({True: "Yes", False: "No"}),
                        "g": t2.label, "h": t2.requirement_type, "i": t2.error_reason,
                        "j": t2.normalisation, "k": t2.notes, "l": t2.owner_review})
    last_t = _df_rows(ws_tag, out)
    _body(ws_tag, 2, last_t, 12, wrap_cols=(11,))
    for r in range(2, last_t + 1):
        ws_tag.cell(row=r, column=7).fill = PatternFill("solid", fgColor=LABEL_FILLS[ws_tag.cell(row=r, column=7).value])
    ws_tag.freeze_panes = "D2"
    ws_tag.auto_filter.ref = f"A1:L{last_t}"
    T = lambda col: f"'{TAG_SHEET}'!${col}$2:${col}${last_t}"

    # JD-level
    jh = ["JD ID", "Job Title", "Company", "Ground-Truth Skills: Required", "Ground-Truth Skills: Optional",
          "Model-Predicted Tags (raw)", "Correct Tags", "Wrong Tags", "Missing Tags",
          "TP", "FP", "FN", "TP Required", "TP Optional", "FN Required", "FN Optional",
          "Precision", "Recall", "F1", "Exact Match?"]
    _hdr(ws_jd, 1, jh, [9, 24, 20, 38, 24, 46, 46, 30, 40, 6, 6, 6, 9, 9, 9, 9, 10, 10, 10, 10])
    for i, r in enumerate(jd_level.itertuples(index=False), 2):
        vals = [r.jd_id, r.title, r.company, r.ground_truth_required, r.ground_truth_optional, r.model_tags_raw,
                r.correct_tags, r.wrong_tags, r.missing_tags]
        for c, v in enumerate(vals, 1):
            ws_jd.cell(row=i, column=c, value=v)
        a = f"$A{i}"
        ws_jd.cell(row=i, column=10, value=f'=COUNTIFS({T("A")},{a},{T("G")},"Correct")')
        ws_jd.cell(row=i, column=11, value=f'=COUNTIFS({T("A")},{a},{T("G")},"Wrong")')
        ws_jd.cell(row=i, column=12, value=f'=COUNTIFS({T("A")},{a},{T("G")},"Missing")')
        ws_jd.cell(row=i, column=13, value=f'=COUNTIFS({T("A")},{a},{T("G")},"Correct",{T("H")},"required")')
        ws_jd.cell(row=i, column=14, value=f'=COUNTIFS({T("A")},{a},{T("G")},"Correct",{T("H")},"optional")')
        ws_jd.cell(row=i, column=15, value=f'=COUNTIFS({T("A")},{a},{T("G")},"Missing",{T("H")},"required")')
        ws_jd.cell(row=i, column=16, value=f'=COUNTIFS({T("A")},{a},{T("G")},"Missing",{T("H")},"optional")')
        ws_jd.cell(row=i, column=17, value=f'=IF(J{i}+K{i}=0,"n/a",J{i}/(J{i}+K{i}))')
        ws_jd.cell(row=i, column=18, value=f'=IF(J{i}+L{i}=0,"n/a",J{i}/(J{i}+L{i}))')
        ws_jd.cell(row=i, column=19, value=f'=IF(OR(Q{i}="n/a",R{i}="n/a"),"n/a",IF(Q{i}+R{i}=0,"n/a",2*Q{i}*R{i}/(Q{i}+R{i})))')
        ws_jd.cell(row=i, column=20, value=f'=IF(AND(K{i}=0,L{i}=0),"Yes","No")')
    last_j = 1 + len(jd_level)
    _body(ws_jd, 2, last_j, 20, wrap_cols=(4, 5, 6, 7, 8, 9))
    for r in range(2, last_j + 1):
        for c in (17, 18, 19):
            ws_jd.cell(row=r, column=c).number_format = "0.00"
    ws_jd.freeze_panes = "C2"
    ws_jd.auto_filter.ref = f"A1:T{last_j}"
    J = lambda col: f"'{JD_SHEET}'!${col}$2:${col}${last_j}"

    # Ground truth
    gh = ["JD ID", "Job Title", "Canonical Approved Skill", "Required / Optional", "Evidence (sentence from description)",
          "Requirement Cue Matched", "Annotation Source", "Review Note", "Owner Review"]
    _hdr(ws_gt, 1, gh, [9, 24, 24, 14, 80, 26, 34, 60, 18])
    g2 = gt[["jd_id", "title", "skill", "requirement", "evidence", "cue", "annotation_source", "review_note", "owner_review"]]
    last_g = _df_rows(ws_gt, g2)
    _body(ws_gt, 2, last_g, 9, wrap_cols=(5, 8))
    ws_gt.freeze_panes = "D2"
    ws_gt.auto_filter.ref = f"A1:I{last_g}"

    # ---- Executive summary
    ws = ws_ex
    ws.column_dimensions["A"].width = 46
    for col, w in zip("BCDE", (16, 18, 16, 14)):
        ws.column_dimensions[col].width = w
    ws.column_dimensions["F"].width = 60
    ws["A1"] = "AI Skill-Tag Evaluation: Executive Summary"
    ws["A1"].font = Font(name=FONT, bold=True, size=15, color="1F3864")
    ws["A2"] = ("Evaluation of an existing skill-tagging model on 50 synthetic job descriptions against ground truth "
                "annotated from the description text (AI-assisted; see Methodology). No model was built or trained. Values in column B are live formulas over the "
                "'Tag-Level Evaluation' and 'JD-Level Evaluation' sheets.")
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells("A2:F2"); ws.row_dimensions[2].height = 42
    ws["A2"].font = Font(name=FONT, size=10, italic=True)

    r = 4
    _section(ws, r, "Dataset"); r += 1
    _hdr(ws, r, ["Metric", "Workbook value (formula)", "Script value", "Match?", "", "Definition / note"]); r += 1
    rows = [
        ("Job descriptions evaluated", f"=COUNTA({J('A')})", m["n_jds"], "0", "All 50 input JD IDs present"),
        ("Approved skills in vocabulary", None, len(ctx["vocab"]), "0", "From skill-list.csv (static input)"),
        ("Ground-truth skills (JD x skill pairs)", f'=COUNTIF({T("E")},"Yes")', m["ground_truth_skills"], "0", "Equals TP + FN"),
        ("Model-predicted tags evaluated", f'=COUNTIF({T("F")},"Yes")', m["predicted_tags_evaluated"], "0", "Equals TP + FP"),
    ]
    start = r
    for name, f, sv, nf, note in rows:
        ws.cell(row=r, column=1, value=name)
        ws.cell(row=r, column=2, value=f if f else sv)
        ws.cell(row=r, column=3, value=sv)
        ws.cell(row=r, column=4, value=f'=IF(ABS(B{r}-C{r})<0.000001,"OK","CHECK")')
        ws.cell(row=r, column=6, value=note)
        for c in (2, 3): ws.cell(row=r, column=c).number_format = nf
        r += 1
    r += 1
    _section(ws, r, "Counts (micro-averaged over all JDs)"); r += 1
    _hdr(ws, r, ["Metric", "Workbook value (formula)", "Script value", "Match?", "", "Definition / note"]); r += 1
    cell = {}
    def add(name, formula, script_val, nf, note):
        nonlocal r
        ws.cell(row=r, column=1, value=name)
        ws.cell(row=r, column=2, value=formula)
        ws.cell(row=r, column=3, value=script_val if script_val is not None else "n/a")
        ws.cell(row=r, column=4, value=f'=IF(ISNUMBER(B{r}),IF(ABS(B{r}-C{r})<0.000001,"OK","CHECK"),IF(B{r}=C{r},"OK","CHECK"))')
        ws.cell(row=r, column=6, value=note)
        for c in (2, 3): ws.cell(row=r, column=c).number_format = nf
        cell[name] = f"B{r}"; r += 1
    add("True Positives (TP)", f'=COUNTIF({T("G")},"Correct")', m["TP"], "0", "Predicted tag supported by the JD (after synonym normalisation)")
    add("False Positives (FP)", f'=COUNTIF({T("G")},"Wrong")', m["FP"], "0", "Predicted tag not supported / outside vocabulary")
    add("False Negatives (FN)", f'=COUNTIF({T("G")},"Missing")', m["FN"], "0", "Supported approved skill the model did not predict")
    tp, fp, fn = cell["True Positives (TP)"], cell["False Positives (FP)"], cell["False Negatives (FN)"]
    r += 1
    _section(ws, r, "Primary metrics"); r += 1
    _hdr(ws, r, ["Metric", "Workbook value (formula)", "Script value", "Match?", "", "Definition / note"]); r += 1
    add("Precision", f'=IF({tp}+{fp}=0,"n/a",{tp}/({tp}+{fp}))', m["precision"], "0.0%", "TP / (TP + FP): share of predicted tags that are correct")
    add("Recall", f'=IF({tp}+{fn}=0,"n/a",{tp}/({tp}+{fn}))', m["recall"], "0.0%", "TP / (TP + FN): share of ground-truth skills found")
    pc, rc = cell["Precision"], cell["Recall"]
    add("F1-score", f'=IF(OR({pc}="n/a",{rc}="n/a"),"n/a",IF({pc}+{rc}=0,"n/a",2*{pc}*{rc}/({pc}+{rc})))', m["f1"], "0.0%", "2PR / (P + R)")
    rq_tp = f'COUNTIFS({T("G")},"Correct",{T("H")},"required")'
    rq_fn = f'COUNTIFS({T("G")},"Missing",{T("H")},"required")'
    op_tp = f'COUNTIFS({T("G")},"Correct",{T("H")},"optional")'
    op_fn = f'COUNTIFS({T("G")},"Missing",{T("H")},"optional")'
    add("Required-skill recall", f'=IF({rq_tp}+{rq_fn}=0,"n/a",{rq_tp}/({rq_tp}+{rq_fn}))', m["required_recall"], "0.0%",
        f"{m['required_TP']} of {m['required_TP']+m['required_FN']} required ground-truth skills predicted")
    add("Optional-skill recall", f'=IF({op_tp}+{op_fn}=0,"n/a",{op_tp}/({op_tp}+{op_fn}))', m["optional_recall"], "0.0%",
        f"{m['optional_TP']} of {m['optional_TP']+m['optional_FN']} optional ground-truth skills predicted")
    r += 1
    _section(ws, r, "Job-description level"); r += 1
    _hdr(ws, r, ["Metric", "Workbook value (formula)", "Script value", "Match?", "", "Definition / note"]); r += 1
    add("Exact-match JDs (no wrong and no missing tag)", f'=COUNTIF({J("T")},"Yes")', m["exact_match_jds"], "0", "FP = 0 and FN = 0")
    add("JDs with at least one wrong or missing tag", f'=COUNTIF({J("T")},"No")', m["jds_with_any_error"], "0", "50 minus exact-match JDs")
    add("JDs with at least one wrong tag (FP > 0)", f'=COUNTIF({J("K")},">0")', m["jds_with_wrong_tag"], "0", "")
    add("JDs with at least one missing skill (FN > 0)", f'=COUNTIF({J("L")},">0")', m["jds_with_missing_tag"], "0", "")
    for rr in range(start - 1, r):
        for c in range(1, 7):
            ce = ws.cell(row=rr, column=c)
            if ce.fill.fgColor.rgb in ("00000000", None) or ce.fill != HDR_FILL and ce.fill != SEC_FILL:
                ce.font = Font(name=FONT, size=10)
                ce.border = BORDER
    r += 1
    _section(ws, r, "Sensitivity: flagged synonym decisions (static values from script)"); r += 1
    s = ctx["sensitivity"]
    ws.cell(row=r, column=1, value="If 'API' and 'Social Media' are NOT mapped to REST APIs / Social Media Marketing:")
    ws.cell(row=r, column=6, value=(f"TP={s['TP']}, FP={s['FP']}, FN={s['FN']}; precision {_pct(s['precision'])}, "
                                    f"recall {_pct(s['recall'])}, F1 {_pct(s['f1'])} (primary run: see above)"))
    for c in (1, 6): ws.cell(row=r, column=c).font = Font(name=FONT, size=10)
    r += 2
    _section(ws, r, "Key findings"); r += 1
    ea_s = ea["summary"].set_index("pattern_id")
    findings = [
        f"Precision {_pct(m['precision'])}: {m['FP']} of {m['predicted_tags_evaluated']} predicted tags are unsupported; "
        f"recall {_pct(m['recall'])}: {m['FN']} of {m['ground_truth_skills']} supported skills were missed; F1 {_pct(m['f1'])}.",
        f"Required recall {_pct(m['required_recall'])} vs optional recall {_pct(m['optional_recall'])}: optional skills are "
        f"missed far more often ({m['optional_FN']} of {m['optional_FN']+m['optional_TP']}).",
        f"Only {m['exact_match_jds']} of {m['n_jds']} JDs are tagged perfectly; {m['jds_with_any_error']} have at least one wrong or missing tag.",
        f"P1: {ea_s.loc['P1','n_errors']} soft-skill tags outside the vocabulary (e.g. Leadership) across {ea_s.loc['P1','n_jds_affected']} JDs.",
        f"P2: {ea_s.loc['P2','n_errors']} unsupported in-vocabulary technical tags (SAP, Kubernetes, Blockchain, Machine Learning) across {ea_s.loc['P2','n_jds_affected']} JDs.",
        f"P3: {ea_s.loc['P3','n_errors']} optional skills omitted across {ea_s.loc['P3','n_jds_affected']} JDs; a further "
        f"{ea_s.loc['O','n_errors']} required skills were missed without a consistent pattern.",
        f"Recommended first improvement: {pol['improvement']['title']} (addresses P1 and P2). Not implemented or tested in this project.",
    ]
    for f in findings:
        ws.cell(row=r, column=1, value="• " + f).alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(row=r, column=1).font = Font(name=FONT, size=10)
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
        ws.row_dimensions[r].height = 30
        r += 1
    ws.sheet_view.showGridLines = False

    # ---- Error analysis sheet
    ws = ws_ea
    for col, w in zip("ABCDEFGH", (10, 34, 16, 60, 50, 50, 50, 50)):
        ws.column_dimensions[col].width = w
    r = 1
    _section(ws, r, "1. Three recurring failure patterns (counts reconcile to FP + FN)", 8); r += 1
    _hdr(ws, r, ["Pattern", "Name", "Error type", "What the model does", "Why it matters for job matching",
                 "Tags / skills involved", "JDs affected", "Count (JDs)"]); r += 1
    for row in ea["summary"].itertuples(index=False):
        vals = [row.pattern_id, row.pattern_name, row.error_type, row.what_model_does, row.why_it_matters,
                row.tags_or_skills, row.jd_ids, f"{row.n_errors} errors ({row.n_jds_affected} JDs)"]
        for c, v in enumerate(vals, 1): ws.cell(row=r, column=c, value=v)
        _body(ws, r, r, 8, wrap_cols=(2, 4, 5, 6, 7)); r += 1
    r += 1
    _section(ws, r, "2. Worked examples (original jd_id values)", 8); r += 1
    _hdr(ws, r, ["Pattern", "JD ID / Title", "Label", "Description evidence", "Model prediction", "Ground truth",
                 "Tag / skill at issue", "Why it belongs to this pattern"]); r += 1
    for e in ea["examples"].itertuples(index=False):
        vals = [e.pattern_id, f"{e.jd_id}: {e.title}", e.label, e.description_evidence, e.model_prediction,
                e.ground_truth, e.tag_or_skill, e.why_it_belongs]
        for c, v in enumerate(vals, 1): ws.cell(row=r, column=c, value=v)
        _body(ws, r, r, 8, wrap_cols=(2, 4, 5, 6, 8)); r += 1
    r += 1
    _section(ws, r, "3. Recommended improvement (proposal only; NOT implemented or tested)", 8); r += 1
    imp = pol["improvement"]
    for k, lab in (("title", "Improvement"), ("change", "What to change"), ("addresses", "Pattern addressed"),
                   ("why_first", "Why first"), ("validation", "Validation experiment")):
        ws.cell(row=r, column=1, value=lab).font = Font(name=FONT, bold=True, size=10)
        ws.cell(row=r, column=2, value=imp[k]).alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(row=r, column=2).font = Font(name=FONT, size=10)
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=8)
        ws.row_dimensions[r].height = 18 if k in ("title", "addresses") else 48
        r += 1
    r += 1
    _section(ws, r, "4. Every error instance (filterable)", 8); r += 1
    inst = ea["instances"]
    hdr_row = r
    _hdr(ws, r, ["Pattern", "Pattern name", "Label", "JD ID", "Skill / tag", "Requirement", "Evidence", "Model prediction (full)"]); r += 1
    first = r
    for e in inst.itertuples(index=False):
        vals = [e.pattern_id, e.pattern_name, e.label, e.jd_id, e.skill_or_tag, e.requirement_type, e.evidence, e.model_tags_full]
        for c, v in enumerate(vals, 1): ws.cell(row=r, column=c, value=v)
        _body(ws, r, r, 8, wrap_cols=(2, 7, 8)); r += 1
    ws.auto_filter.ref = f"A{hdr_row}:H{r-1}"
    ws.freeze_panes = "A2"

    # ---- Methodology
    ws = ws_me
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 34
    ws.column_dimensions["C"].width = 110
    r = 1
    def block(title, rows, headers=None):
        nonlocal r
        _section(ws, r, title, 3); r += 1
        if headers:
            _hdr(ws, r, headers); r += 1
        for row in rows:
            for c, v in enumerate(row, 1): ws.cell(row=r, column=c, value=v)
            _body(ws, r, r, 3, wrap_cols=(1, 2, 3)); r += 1
        r += 1
    block("Annotation rules", [
        ("Evidence source", "Description text only", "Job titles are not evidence. The opening sentence echoes the title (e.g. 'as a Machine Learning Intern'); that phrase is masked so a skill name inside the role title is not counted as a requirement."),
        ("Vocabulary", "54 approved skills", "Ground truth uses only approved skill names, preserved exactly as in skill-list.csv."),
        ("Matching", "Case-sensitive, whole-word, longest-match-first", "'Java' does not match inside 'JavaScript'; 'Research' is not counted inside 'User Research' (this nested-skill bug was found and fixed during audit)."),
        ("Generic words", "Not counted", "'Good communication matters in this team' appears in all 50 JDs. 'Communication' is not an approved skill and is not equivalent to 'Written English'."),
        ("Related != equivalent", "No merging of related skills", "e.g. HTML/CSS/JavaScript, SQL/PostgreSQL, Machine Learning/PyTorch remain separate skills."),
        ("Duplicates", "One entry per JD x skill", "A skill is counted once per JD; duplicate predictions after normalisation would be flagged (none occurred)."),
        ("Generic 'APIs'", "Not a skill mention", "Descriptions say 'build and test the APIs behind the app'. REST APIs is annotated only where the JD names it."),
    ], ["Rule", "Setting", "Detail"])
    block("Required vs optional policy", [
        ("Optional cues", pol["optional_cues"], "A skill in a sentence matching these cues is annotated OPTIONAL. It still counts as a valid skill mention, so predicting it is a TP and omitting it is an FN."),
        ("Required cues", pol["required_cues"], "Skills in these sentences are annotated REQUIRED."),
        ("Reporting", "Separate recall", "Required-skill recall and optional-skill recall are reported separately; optional skills are never treated as mandatory."),
        ("Unclassified", "Error", "Extraction raises an error if a skill appears in a sentence with no recognised cue (none occurred)."),
    ], ["Item", "Cue / setting", "Detail"])
    syn_rows = [(k, f"-> {v[0]}" + ("  [FLAGGED]" if v[2] else ""), v[1]) for k, v in pol["synonyms"].items()]
    block("Synonym normalisation of model tags (model tag -> approved skill)", syn_rows, ["Model tag", "Approved skill", "Justification"])
    block("Tags NOT mapped (counted as Wrong, outside vocabulary)", [
        ("Leadership, Teamwork, Problem Solving, Time Management, Communication", "No mapping", "Generic soft skills; not in the approved vocabulary and no approved equivalent. 'Communication' is not mapped to 'Written English'."),
    ], ["Model tags", "Decision", "Detail"])
    block("Metric definitions", [
        ("TP (Correct)", "Predicted tag supported by the JD", "After synonym normalisation, the tag equals an approved skill in that JD's ground truth (required or optional)."),
        ("FP (Wrong)", "Predicted tag unsupported", "Tag outside the vocabulary, or an approved skill not supported by the description."),
        ("FN (Missing)", "Supported skill not predicted", "Ground-truth skill with no matching normalised predicted tag."),
        ("Precision", "TP / (TP + FP)", "Share of predicted tags that are correct. Zero denominator -> reported as n/a."),
        ("Recall", "TP / (TP + FN)", "Share of ground-truth skills the model found. Zero denominator -> n/a."),
        ("F1", "2PR / (P + R)", "Harmonic mean; n/a if P or R is undefined or P + R = 0."),
        ("Required / optional recall", "TP_x / (TP_x + FN_x)", "Recall restricted to ground-truth skills of that requirement type."),
        ("Averaging", "Micro", "Counts are pooled across all JDs. Per-JD P/R/F1 are shown for diagnosis only."),
    ], ["Metric", "Formula / meaning", "Detail"])
    block("Judgement calls and review notes", [
        (f"{k[0]} / {k[1]}", "Review note", v) for k, v in pol["review_notes"].items()
    ] + [("Overrides applied to the rule extraction", str(len(pol["manual_overrides"])),
          "The AI review of the extractions proposed no label changes; the owner-confirmed decisions (REVIEW_LOG.md) changed none either."),
         ("Annotation provenance", "AI-assisted",
          "Ground truth = automated rule-based extraction + AI review. No human review of all 50 descriptions is claimed. "
          "The 'Owner Review' column marks the items the project owner personally confirmed; all others are pending owner review."),
         ("Synonym rule", "Context-dependent",
          "A shortened/broader model tag maps to an approved skill only when that JD gives clear evidence for that specific skill "
          "(owner rule); mappings are never applied automatically to unrelated descriptions.")],
        ["JD / skill", "Type", "Detail"])
    block("Audit checks (all must pass)", [(n, "PASS" if ok else "FAIL", d) for n, ok, d in ctx["checks"]],
          ["Check", "Result", "Detail"])
    ws.sheet_view.showGridLines = False

    wb._sheets = [ws_ex, ws_jd, ws_tag, ws_gt, ws_ea, ws_me]
    wb.active = 0
    wb.calculation.fullCalcOnLoad = True   # Excel recalculates the formulas when the file is opened
    wb.save(path)


# --------------------------------------------------------------------------- #
def write_pdf(ctx: dict, path: Path) -> None:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape

    m, ea, pol, gt = ctx["metrics"], ctx["error_analysis"], ctx["policy"], ctx["gt"]
    summ = ea["summary"].set_index("pattern_id")
    ex = ea["examples"]
    navy = colors.HexColor("#1F3864")

    def build(fs: float) -> int:
        body = ParagraphStyle("b", fontName="Helvetica", fontSize=fs, leading=fs * 1.28, alignment=TA_LEFT)
        small = ParagraphStyle("s", parent=body, fontSize=fs - 0.6, leading=(fs - 0.6) * 1.25)
        h = ParagraphStyle("h", parent=body, fontName="Helvetica-Bold", fontSize=fs + 1.6, textColor=navy,
                           spaceBefore=fs * 0.5, spaceAfter=1.5)
        title = ParagraphStyle("t", parent=body, fontName="Helvetica-Bold", fontSize=fs + 7, leading=fs + 9, textColor=navy)
        sub = ParagraphStyle("sub", parent=body, textColor=colors.HexColor("#595959"))
        E = escape
        story = [Paragraph("AI Skill-Tag Evaluation: Work Sample Report", title),
                 Paragraph(f"{m['n_jds']} synthetic job descriptions · {len(ctx['vocab'])} approved skills · evaluation only (no model built, trained or deployed)", sub)]
        story += [Paragraph("Objective", h), Paragraph(
            "Measure how accurately an existing model predicts the skills required by job descriptions, because wrong tags "
            "cause unsuitable student matches and missing tags hide relevant jobs.", body)]
        story += [Paragraph("Method", h), Paragraph(
            "Each description was annotated against the approved vocabulary from its text only (automated rule-based extraction, "
            "AI-reviewed). Skills are marked <b>required</b> or <b>optional</b> (bonus / nice-to-have / 'a plus'). Model tags are "
            "normalised with a documented synonym table (e.g. Node to Node.js, Excel to Microsoft Excel). Each tag is Correct (TP), "
            "Wrong (FP) or Missing (FN). Metrics are micro-averaged over all JDs.", body)]
        rows = [["TP", "FP", "FN", "Precision", "Recall", "F1", "Required recall", "Optional recall"],
                [m["TP"], m["FP"], m["FN"], _pct(m["precision"]), _pct(m["recall"]), _pct(m["f1"]),
                 f"{_pct(m['required_recall'])} ({m['required_TP']}/{m['required_TP']+m['required_FN']})",
                 f"{_pct(m['optional_recall'])} ({m['optional_TP']}/{m['optional_TP']+m['optional_FN']})"]]
        t = Table(rows, colWidths=[12 * mm, 12 * mm, 12 * mm, 20 * mm, 20 * mm, 18 * mm, 40 * mm, 40 * mm])
        t.setStyle(TableStyle([("FONT", (0, 0), (-1, 0), "Helvetica-Bold", fs), ("FONT", (0, 1), (-1, 1), "Helvetica", fs + 0.5),
                               ("BACKGROUND", (0, 0), (-1, 0), navy), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#BFBFBF")),
                               ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        story += [Paragraph("Results", h), t, Spacer(1, 2), Paragraph(
            f"Over {m['predicted_tags_evaluated']} predicted tags and {m['ground_truth_skills']} ground-truth skills. Only "
            f"{m['exact_match_jds']} of {m['n_jds']} JDs are tagged perfectly; {m['jds_with_any_error']} have at least one wrong or missing tag. "
            f"Precision = TP/(TP+FP); recall = TP/(TP+FN); F1 = 2PR/(P+R).", small)]
        story += [Paragraph("Three recurring failure patterns", h)]

        def exline(jid, pid):
            row = ex[(ex.jd_id == jid) & (ex.pattern_id == pid)].iloc[0]
            req = "; ".join(gt[(gt.jd_id == jid) & (gt.requirement == "required")].skill)
            if pid == "P3":
                return (f"<b>{jid}</b> ({E(row.title)}): JD says “{E(row.description_evidence.rstrip('.'))}”, but the model omitted "
                        f"{E(row.tag_or_skill)} (an optional skill the JD supports).")
            return (f"<b>{jid}</b> ({E(row.title)}): model predicted “{E(row.tag_or_skill)}”; JD requires {E(req)} and never mentions it "
                    f"(unsupported tag).")
        for pid, label in (("P1", "FP"), ("P2", "FP"), ("P3", "FN")):
            s = summ.loc[pid]
            story.append(Paragraph(f"<b>{pid}. {E(s.pattern_name)}</b> ({s.n_errors} {label}s in {s.n_jds_affected} JDs). "
                                   f"{E(PATTERN_SHORT[pid])}" + (f" A further {summ.loc['O','n_errors']} required skills were also missed, with no consistent pattern." if pid == "P3" else ""), body))
            for jid in ex[ex.pattern_id == pid].jd_id:
                story.append(Paragraph("&bull; " + exline(jid, pid), small))
            story.append(Spacer(1, 1.5))
        imp = pol["improvement"]
        story += [Paragraph("Recommended improvement (proposal, not implemented)", h), Paragraph(
            f"<b>{E(imp['title'])}.</b> {E(IMP_SHORT['what'])} It targets P1 and P2, i.e. all {m['FP']} false positives; "
            f"{E(IMP_SHORT['why'])}", body)]
        story += [Paragraph("Validation approach", h), Paragraph(E(IMP_SHORT["validate"]).replace("BASE", (
            f"TP {m['TP']}, FP {m['FP']}, FN {m['FN']}, precision {_pct(m['precision'])}, recall {_pct(m['recall'])}, F1 {_pct(m['f1'])}")), body)]
        story += [Spacer(1, 2), Paragraph(
            "<b>AI use:</b> project led and directed by the author; AI tools (ChatGPT, Claude) were used selectively for productivity. Annotations and code "
            "were AI-assisted; the author personally confirmed the key decisions (flagged synonyms, JD029, representative errors; see REVIEW_LOG.md) "
            "but has not manually reviewed all 50 descriptions. See README for the full disclosure; figures match results/evaluation_results.xlsx.", small)]
        doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=11 * mm,
                                bottomMargin=10 * mm, title="AI Skill-Tag Evaluation Report", author="")
        doc.build(story)
        from pypdf import PdfReader
        return len(PdfReader(str(path)).pages)

    for fs in (8.6, 8.4, 8.2, 8.0, 7.8, 7.6, 7.4, 7.2, 7.0):
        if build(fs) == 1:
            return
    raise RuntimeError("Could not fit the PDF report on one page")


PATTERN_SHORT = {
    "P1": "Generic soft skills (Leadership, Teamwork, Problem Solving, Communication, Time Management) are not approved skills and are "
          "not stated in the JDs; they add noise and can never match a student profile.",
    "P2": "Valid vocabulary skills (SAP, Kubernetes, Blockchain, Machine Learning) are added though the JD never mentions them; unlike P1 "
          "they can create false matches. Each tag clusters under one company (e.g. Kubernetes at Lumen Cloud Systems): an untested "
          "hypothesis that company names influence the model; small synthetic data, no causation shown.",
    "P3": "Skills explicitly flagged as bonus / nice-to-have / 'a plus' are mostly not tagged, hiding the job from students who hold them.",
}
IMP_SHORT = {
    "what": "Add a verification step: emit a tag only if it maps to an approved skill (exact name or documented synonym) AND is backed by a "
            "verbatim supporting span in the JD; drop everything else.",
    "why": "unsupported tags hit half the JDs, are never valid, and the fix is deterministic, needs no retraining and is easy to measure. "
           "Optional-skill omissions (P3) are lower severity and are the next priority.",
    "validate": "Re-run the tagger with the layer on the same 50 JDs and score against the same ground truth. Baseline: BASE. Targets set in advance: "
                "precision up, FP sharply down, TP and required/optional recall not below baseline, no new FPs; plus ablations "
                "(vocabulary-only vs evidence-only) and a fresh annotated JD set, since these 50 JDs are highly templated.",
}
