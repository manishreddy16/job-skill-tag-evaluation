#!/usr/bin/env python3
"""Evaluate an existing job-description skill tagger against ground truth annotated from the description text.

This script does NOT train or build any model. It:
  1. loads and validates the job descriptions and the approved skill vocabulary;
  2. builds ground-truth skill annotations (automated rule-based extraction from the
     description text, reviewed by an AI assistant; decisions personally confirmed by the
     project owner are tracked separately in OWNER_CONFIRMED_* and REVIEW_LOG.md);
  3. normalises the model's predicted tags (synonym table);
  4. classifies every tag as Correct (TP), Wrong (FP) or Missing (FN);
  5. computes micro-averaged precision / recall / F1, plus required- and
     optional-skill recall;
  6. writes result files (CSV, Excel, PDF) to the results directory.

Usage (from the repository root):
    python src/evaluate_skill_tags.py
    python src/evaluate_skill_tags.py --data-dir data --results-dir results
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

# --------------------------------------------------------------------------- #
# Annotation policy (kept in code so notebook, script and docs stay consistent)
# --------------------------------------------------------------------------- #

# Model-tag synonym table: raw model tag (case-insensitive) -> canonical skill.
# Only semantically justified mappings. `flagged=True` marks judgement calls that
# are re-tested in the sensitivity analysis.
# Owner rule (REVIEW_LOG.md, M1): mappings are CONTEXT-DEPENDENT, not universal. A shortened or
# broader model tag counts as the approved skill only when that job description gives clear
# evidence for that specific skill. This is enforced by evaluate(): a mapped tag is Correct only
# if the mapped skill is in that JD's ground truth; otherwise it is Wrong.
SYNONYMS = {
    "node":               ("Node.js",          "Common short name for the same runtime", False),
    "excel":              ("Microsoft Excel",  "Common short name for the same product", False),
    "postgres":           ("PostgreSQL",       "Common short name for the same database", False),
    "js":                 ("JavaScript",       "Standard abbreviation", False),
    "ml":                 ("Machine Learning", "Standard abbreviation", False),
    "financial modeling": ("Financial Modelling", "US/UK spelling variant of the approved term", False),
    "api":                ("REST APIs",        "Truncated form; accepted only because REST APIs is the sole API skill "
                                               "in the vocabulary and the JD names it explicitly (JUDGEMENT CALL)", True),
    "social media":       ("Social Media Marketing", "Truncated form; the JD lists Social Media Marketing "
                                                     "(JUDGEMENT CALL)", True),
}

# Sentences containing one of these cues mark their skills as OPTIONAL.
OPTIONAL_CUES = re.compile(r"(nice to have:|bonus if you have used|is a plus, not a must)", re.I)
# Sentences containing one of these cues mark their skills as REQUIRED.
REQUIRED_CUES = re.compile(
    r"(we need someone who knows|every day|you must be comfortable with|must be comfortable with|required:)", re.I)

# Documented review notes about specific (jd_id, skill) annotations.
# These do not change labels; they record judgement calls for the audit trail.
REVIEW_NOTES = {
    ("JD029", "Customer Support"): "Title says Customer Support, but the description lists it as 'Nice to have'. "
                                   "Annotated OPTIONAL because the description text is the evidence; title alone is not.",
    ("JD023", "REST APIs"): "Model tag 'API' mapped to REST APIs (flagged judgement call; see sensitivity analysis).",
    ("JD045", "Social Media Marketing"): "Model tag 'Social Media' mapped to Social Media Marketing "
                                         "(flagged judgement call; see sensitivity analysis).",
}

# Manual overrides applied after automatic extraction: (jd_id, skill, action, reason).
# action in {"add_required", "add_optional", "remove"}. Empty: the AI review of the extractions
# proposed no changes, and none of the decisions confirmed by the project owner changed a label.
MANUAL_OVERRIDES: list[tuple[str, str, str, str]] = []

# Items personally confirmed by the project owner (decision ids refer to REVIEW_LOG.md).
# Everything not listed here has been reviewed by the AI assistant only ("pending" owner review).
OWNER_CONFIRMED_GT = {            # (jd_id, approved skill) in the ground truth (Correct or Missing)
    ("JD023", "REST APIs"): "D1", ("JD045", "Social Media Marketing"): "D2", ("JD029", "Customer Support"): "D3",
    ("JD008", "Machine Learning"): "D4", ("JD028", "Machine Learning"): "D4", ("JD049", "Customer Support"): "D5",
    ("JD017", "GST"): "D8", ("JD033", "REST APIs"): "D8", ("JD042", "CSS"): "D8", ("JD041", "Power BI"): "D11",
}
OWNER_CONFIRMED_WRONG = {         # (jd_id, raw model tag) confirmed as a wrong prediction
    ("JD001", "Teamwork"): "D6", ("JD031", "Communication"): "D7", ("JD007", "Kubernetes"): "D9",
    ("JD040", "Leadership"): "D10", ("JD040", "SAP"): "D10", ("JD041", "Machine Learning"): "D11",
}


def _owner_label(decision: str | None) -> str:
    return f"confirmed ({decision})" if decision else "pending"


GENERIC_BOILERPLATE = "Good communication matters in this team."

JD_COLUMNS = ["jd_id", "title", "company", "description", "model_tags"]


# --------------------------------------------------------------------------- #
# Loading and validation
# --------------------------------------------------------------------------- #

def load_inputs(data_dir: Path) -> tuple[pd.DataFrame, list[str]]:
    jd_path = data_dir / "job-descriptions-tagged.csv"
    sk_path = data_dir / "skill-list.csv"
    for p in (jd_path, sk_path):
        if not p.exists():
            raise FileNotFoundError(f"Input file not found: {p}")
    jd = pd.read_csv(jd_path, dtype=str, keep_default_na=False)
    sk = pd.read_csv(sk_path, dtype=str, keep_default_na=False)
    missing_cols = [c for c in JD_COLUMNS if c not in jd.columns]
    if missing_cols:
        raise ValueError(f"Job-description file is missing columns: {missing_cols}")
    if "skill" not in sk.columns:
        raise ValueError("Skill file must contain a 'skill' column")
    return jd, sk["skill"].tolist()


def quality_checks(jd: pd.DataFrame, vocab: list[str]) -> dict:
    """Return a dictionary of data-quality findings (does not modify the data)."""
    tags_split = jd["model_tags"].apply(lambda s: [t for t in s.split(";")])
    return {
        "n_jds": len(jd),
        "columns": list(jd.columns),
        "n_vocab": len(vocab),
        "duplicate_jd_ids": int(jd["jd_id"].duplicated().sum()),
        "empty_cells": int((jd[JD_COLUMNS].apply(lambda c: c.str.strip() == "")).sum().sum()),
        "duplicate_vocab_entries": len(vocab) - len(set(vocab)),
        "vocab_whitespace_issues": sum(v != v.strip() for v in vocab),
        "tags_with_comma_or_pipe_delimiters": int(jd["model_tags"].str.contains(r"[,|]").sum()),
        "tags_with_whitespace_issues": int(sum(t != t.strip() and not t.startswith(" ")
                                               for ts in tags_split for t in ts)),
        "empty_tags": int(sum(t.strip() == "" for ts in tags_split for t in ts)),
        "jds_with_duplicate_raw_tags": int(sum(len(ts) != len({t.strip().lower() for t in ts}) for ts in tags_split)),
        "tag_count_min": int(tags_split.apply(len).min()),
        "tag_count_max": int(tags_split.apply(len).max()),
        "boilerplate_communication_sentence_in_n_jds": int(jd["description"].str.contains(GENERIC_BOILERPLATE, regex=False).sum()),
    }


# --------------------------------------------------------------------------- #
# Ground truth
# --------------------------------------------------------------------------- #

def _skill_pattern(skill: str) -> re.Pattern:
    # Case-sensitive, boundary-aware: "Java" must not match inside "JavaScript",
    # "R" must not match inside "React", "Git" must not match inside other words.
    return re.compile(r"(?<![A-Za-z0-9.+#])" + re.escape(skill) + r"(?![A-Za-z0-9+#])")


def find_mentions(text: str, vocab: list[str]) -> list[str]:
    """Approved skills mentioned in `text`, longest names first.

    Matched spans are masked so a shorter skill nested inside a longer approved skill
    ("Research" inside "User Research") is NOT counted as a separate mention.
    """
    found, masked = [], text
    for skill in sorted(vocab, key=len, reverse=True):
        pat = _skill_pattern(skill)
        if pat.search(masked):
            found.append(skill)
            masked = pat.sub("\x00", masked)
    return found


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text) if s.strip()]


def extract_ground_truth(jd: pd.DataFrame, vocab: list[str]) -> pd.DataFrame:
    """Rule-assisted extraction of approved skills mentioned in each description.

    Only the description text is used as evidence (job titles are not); the job title phrase
    echoed in the opening sentence is masked so that e.g. "Machine Learning Intern" is not
    mistaken for a stated skill requirement.
    Each skill is recorded once per JD with a requirement type derived from the
    sentence that mentions it.
    """
    rows = []
    for r in jd.itertuples(index=False):
        seen: dict[str, dict] = {}
        for sent_raw in split_sentences(r.description):
            # Safeguard: the intro sentence echoes the job title ("as a Machine Learning Intern").
            # A skill name inside the role title is not evidence of a requirement, so blank it out.
            sent = sent_raw.replace(r.title, " ")
            for skill in find_mentions(sent, vocab):
                if OPTIONAL_CUES.search(sent):
                    req, cue = "optional", OPTIONAL_CUES.search(sent).group(0)
                elif REQUIRED_CUES.search(sent):
                    req, cue = "required", REQUIRED_CUES.search(sent).group(0)
                else:
                    raise ValueError(f"{r.jd_id}: skill '{skill}' in sentence with no requirement cue: {sent!r}")
                if skill in seen:
                    # keep the strongest requirement level if a skill is mentioned twice
                    if seen[skill]["requirement"] == "optional" and req == "required":
                        seen[skill].update(requirement=req, evidence=sent_raw, cue=cue)
                    continue
                seen[skill] = {"jd_id": r.jd_id, "title": r.title, "skill": skill,
                               "requirement": req, "evidence": sent_raw, "cue": cue.lower()}
        rows.extend(seen.values())
    gt = pd.DataFrame(rows, columns=["jd_id", "title", "skill", "requirement", "evidence", "cue"])
    gt["annotation_source"] = "automated_rule_extraction+ai_review"
    return apply_manual_overrides(gt, jd)


def apply_manual_overrides(gt: pd.DataFrame, jd: pd.DataFrame) -> pd.DataFrame:
    for jd_id, skill, action, reason in MANUAL_OVERRIDES:
        if action == "remove":
            gt = gt[~((gt.jd_id == jd_id) & (gt.skill == skill))]
        else:
            req = "required" if action == "add_required" else "optional"
            title = jd.loc[jd.jd_id == jd_id, "title"].iloc[0]
            gt = pd.concat([gt, pd.DataFrame([{"jd_id": jd_id, "title": title, "skill": skill,
                                               "requirement": req, "evidence": reason, "cue": "manual",
                                               "annotation_source": "manual_override"}])])
    gt["review_note"] = [REVIEW_NOTES.get((a, b), "") for a, b in zip(gt.jd_id, gt.skill)]
    gt["owner_review"] = [_owner_label(OWNER_CONFIRMED_GT.get((a, b))) for a, b in zip(gt.jd_id, gt.skill)]
    order = {j: i for i, j in enumerate(jd.jd_id)}
    gt = gt.assign(_o=gt.jd_id.map(order)).sort_values(["_o", "requirement", "skill"],
                                                      ascending=[True, False, True]).drop(columns="_o")
    return gt.reset_index(drop=True)


def audit_description_near_misses(jd: pd.DataFrame, vocab: list[str]) -> pd.DataFrame:
    """Independent check for things the case-sensitive extractor could miss:
    case-insensitive vocabulary hits, and synonym / abbreviation forms in the text."""
    rows = []
    for r in jd.itertuples(index=False):
        for skill in vocab:
            ci = re.compile(r"(?<![A-Za-z0-9.+#])" + re.escape(skill) + r"(?![A-Za-z0-9+#])", re.I)
            for m in ci.finditer(r.description):
                if m.group(0) != skill:
                    rows.append((r.jd_id, "case_variant", m.group(0), skill))
        for raw in SYNONYMS:
            if raw in {"excel", "node", "api", "social media", "financial modeling"}:
                pat = re.compile(r"(?<![A-Za-z0-9.+#])" + re.escape(raw) + r"(?![A-Za-z0-9+#])", re.I)
                for m in pat.finditer(r.description):
                    ctx = r.description[max(0, m.start() - 10): m.end() + 12]
                    # skip the approved full forms (Microsoft Excel / Node.js / Social Media Marketing)
                    if re.search(r"Microsoft Excel|Node\.js|Social Media Marketing", ctx):
                        continue
                    rows.append((r.jd_id, "synonym_form_in_text", m.group(0), SYNONYMS[raw][0]))
            else:
                pat = re.compile(r"(?<![A-Za-z0-9.+#])" + re.escape(raw) + r"(?![A-Za-z0-9+#])", re.I)
                for m in pat.finditer(r.description):
                    rows.append((r.jd_id, "synonym_form_in_text", m.group(0), SYNONYMS[raw][0]))
        for m in re.finditer(r"(?<!REST )\bAPIs?\b", r.description):
            rows.append((r.jd_id, "generic_api_phrase", m.group(0), "descriptive phrase, not a named skill"))
    return pd.DataFrame(rows, columns=["jd_id", "finding_type", "text_found", "relates_to"])


def title_echo_audit(jd: pd.DataFrame, vocab: list[str]) -> pd.DataFrame:
    """List approved skills that occur ONLY inside the echoed job-title phrase of a sentence
    (these are masked during extraction). Informational audit table."""
    rows = []
    for r in jd.itertuples(index=False):
        for sent in split_sentences(r.description):
            if r.title in sent:
                masked = sent.replace(r.title, " ")
                for s in set(find_mentions(sent, vocab)) - set(find_mentions(masked, vocab)):
                    rows.append((r.jd_id, r.title, s, sent))
    return pd.DataFrame(rows, columns=["jd_id", "title", "skill_masked", "sentence"])


def title_only_skills(jd: pd.DataFrame, gt: pd.DataFrame, vocab: list[str]) -> pd.DataFrame:
    """Approved skills named in the TITLE but absent from ground truth (informational)."""
    rows = []
    for r in jd.itertuples(index=False):
        have = set(gt.loc[gt.jd_id == r.jd_id, "skill"])
        for s in vocab:
            if _skill_pattern(s).search(r.title) and s not in have:
                rows.append((r.jd_id, r.title, s))
    return pd.DataFrame(rows, columns=["jd_id", "title", "skill_in_title_not_in_ground_truth"])


# --------------------------------------------------------------------------- #
# Model-tag normalisation and evaluation
# --------------------------------------------------------------------------- #

def parse_model_tags(raw: str) -> list[str]:
    """Split on ';' (the only delimiter present), trim whitespace, drop empties."""
    return [t.strip() for t in raw.split(";") if t.strip()]


def normalise_tag(tag: str, vocab_set: set[str], synonyms: dict = SYNONYMS) -> tuple[str | None, str, str]:
    """Return (canonical_skill_or_None, normalisation_type, justification)."""
    if tag in vocab_set:
        return tag, "exact", ""
    key = tag.lower()
    if key in synonyms:
        canon, why, _flag = synonyms[key]
        if canon not in vocab_set:
            raise ValueError(f"Synonym target {canon!r} is not in the approved vocabulary")
        return canon, "synonym", why
    return None, "out_of_vocabulary", "Tag is not an approved skill and has no justified synonym mapping"


def evaluate(jd: pd.DataFrame, gt: pd.DataFrame, vocab: list[str],
             synonyms: dict = SYNONYMS) -> pd.DataFrame:
    """Classify every predicted tag (Correct / Wrong) and every unpredicted ground-truth skill (Missing)."""
    vocab_set = set(vocab)
    gt_idx = {(r.jd_id, r.skill): r for r in gt.itertuples(index=False)}
    rows = []
    for r in jd.itertuples(index=False):
        desc_l = r.description.lower()
        predicted_canon: set[str] = set()
        for raw in parse_model_tags(r.model_tags):
            canon, ntype, why = normalise_tag(raw, vocab_set, synonyms)
            if canon is not None and canon in predicted_canon:
                rows.append(dict(jd_id=r.jd_id, title=r.title, skill=canon, raw_model_tag=raw,
                                 normalisation=ntype, in_ground_truth=canon in {k[1] for k in gt_idx if k[0] == r.jd_id},
                                 in_model_prediction=True, label="Duplicate",
                                 requirement_type="", error_reason="duplicate_after_normalisation",
                                 evidence="", note="Same canonical skill predicted twice; not double-counted"))
                continue
            if canon is not None:
                predicted_canon.add(canon)
            key = (r.jd_id, canon)
            if canon is not None and key in gt_idx:
                g = gt_idx[key]
                note = why if ntype == "synonym" else ""
                rn = REVIEW_NOTES.get(key, "")
                rows.append(dict(jd_id=r.jd_id, title=r.title, skill=canon, raw_model_tag=raw, normalisation=ntype,
                                 in_ground_truth=True, in_model_prediction=True, label="Correct",
                                 requirement_type=g.requirement, error_reason="", evidence=g.evidence,
                                 note=" | ".join(x for x in [f"Synonym '{raw}' -> '{canon}': {note}" if note else "", rn] if x)))
            else:
                if canon is None:
                    reason = "out_of_vocabulary"
                    if raw == "Communication":
                        ev = ("Only boilerplate 'Good communication matters in this team.' appears; "
                              "'Communication' is not an approved skill and is not equivalent to 'Written English'.")
                    else:
                        ev = f"'{raw}' is not in the approved vocabulary and is not mentioned in the description."
                        if raw.lower() in desc_l:
                            # only reachable in the strict-synonym sensitivity run (e.g. 'API' vs 'REST APIs')
                            ev = (f"'{raw}' is not an approved skill (no synonym mapping applied in this run); "
                                  "the text only partially overlaps with an approved skill name.")
                else:
                    reason = "in_vocabulary_unsupported"
                    if canon.lower() in desc_l:
                        raise AssertionError(f"{r.jd_id}: tag {canon!r} appears in description but not in ground truth")
                    ev = f"'{canon}' is approved vocabulary but the description never mentions it or its synonyms."
                rows.append(dict(jd_id=r.jd_id, title=r.title, skill=canon if canon else raw, raw_model_tag=raw,
                                 normalisation=ntype, in_ground_truth=False, in_model_prediction=True,
                                 label="Wrong", requirement_type="", error_reason=reason, evidence=ev, note=""))
        for (jid, skill), g in gt_idx.items():
            if jid == r.jd_id and skill not in predicted_canon:
                rows.append(dict(jd_id=r.jd_id, title=r.title, skill=skill, raw_model_tag="",
                                 normalisation="", in_ground_truth=True, in_model_prediction=False, label="Missing",
                                 requirement_type=g.requirement, error_reason=f"missed_{g.requirement}",
                                 evidence=g.evidence, note=REVIEW_NOTES.get((jid, skill), "")))
    tag = pd.DataFrame(rows)
    tag["owner_review"] = [
        _owner_label((OWNER_CONFIRMED_WRONG if lab == "Wrong" else OWNER_CONFIRMED_GT).get(
            (j, raw if lab == "Wrong" else sk)))
        for j, sk, raw, lab in zip(tag.jd_id, tag.skill, tag.raw_model_tag, tag.label)]
    order = {j: i for i, j in enumerate(jd.jd_id)}
    lab = {"Correct": 0, "Wrong": 1, "Missing": 2, "Duplicate": 3}
    tag = (tag.assign(_o=tag.jd_id.map(order), _l=tag.label.map(lab))
              .sort_values(["_o", "_l", "skill"]).drop(columns=["_o", "_l"]).reset_index(drop=True))
    return tag


# --------------------------------------------------------------------------- #
# Metrics
# --------------------------------------------------------------------------- #

def safe_div(num: float, den: float):
    """Division that returns None (not 0, not NaN) when the denominator is zero."""
    return None if den == 0 else num / den


def prf(tp: int, fp: int, fn: int) -> dict:
    p, r = safe_div(tp, tp + fp), safe_div(tp, tp + fn)
    f1 = None if (p is None or r is None or (p + r) == 0) else 2 * p * r / (p + r)
    return {"TP": tp, "FP": fp, "FN": fn, "precision": p, "recall": r, "f1": f1}


def overall_metrics(tag: pd.DataFrame, jd_level: pd.DataFrame) -> dict:
    tp = int((tag.label == "Correct").sum())
    fp = int((tag.label == "Wrong").sum())
    fn = int((tag.label == "Missing").sum())
    m = prf(tp, fp, fn)
    req_tp = int(((tag.label == "Correct") & (tag.requirement_type == "required")).sum())
    req_fn = int(((tag.label == "Missing") & (tag.requirement_type == "required")).sum())
    opt_tp = int(((tag.label == "Correct") & (tag.requirement_type == "optional")).sum())
    opt_fn = int(((tag.label == "Missing") & (tag.requirement_type == "optional")).sum())
    m.update({
        "required_TP": req_tp, "required_FN": req_fn, "required_recall": safe_div(req_tp, req_tp + req_fn),
        "optional_TP": opt_tp, "optional_FN": opt_fn, "optional_recall": safe_div(opt_tp, opt_tp + opt_fn),
        "n_jds": len(jd_level),
        "exact_match_jds": int(jd_level.exact_match.sum()),
        "jds_with_any_error": int((~jd_level.exact_match).sum()),
        "jds_with_wrong_tag": int((jd_level.FP > 0).sum()),
        "jds_with_missing_tag": int((jd_level.FN > 0).sum()),
        "predicted_tags_evaluated": tp + fp,
        "ground_truth_skills": tp + fn,
    })
    return m


def build_jd_level(jd: pd.DataFrame, tag: pd.DataFrame, gt: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for r in jd.itertuples(index=False):
        t = tag[tag.jd_id == r.jd_id]
        g = gt[gt.jd_id == r.jd_id]
        correct, wrong, missing = (t[t.label == k] for k in ("Correct", "Wrong", "Missing"))

        def fmt(df, with_req=False):
            if with_req:
                return "; ".join(f"{s} ({q})" for s, q in zip(df.skill, df.requirement_type))
            return "; ".join(df.skill)
        tp, fp, fn = len(correct), len(wrong), len(missing)
        m = prf(tp, fp, fn)
        rows.append({
            "jd_id": r.jd_id, "title": r.title, "company": r.company,
            "ground_truth_required": "; ".join(g[g.requirement == "required"].skill),
            "ground_truth_optional": "; ".join(g[g.requirement == "optional"].skill),
            "model_tags_raw": "; ".join(parse_model_tags(r.model_tags)),
            "correct_tags": fmt(correct, True), "wrong_tags": "; ".join(wrong.raw_model_tag),
            "missing_tags": fmt(missing, True),
            "n_ground_truth": len(g), "n_ground_truth_required": int((g.requirement == "required").sum()),
            "n_ground_truth_optional": int((g.requirement == "optional").sum()),
            "n_model_tags": len(parse_model_tags(r.model_tags)),
            "TP": tp, "FP": fp, "FN": fn,
            "TP_required": int((correct.requirement_type == "required").sum()),
            "TP_optional": int((correct.requirement_type == "optional").sum()),
            "FN_required": int((missing.requirement_type == "required").sum()),
            "FN_optional": int((missing.requirement_type == "optional").sum()),
            "precision": m["precision"], "recall": m["recall"], "f1": m["f1"],
            "exact_match": fp == 0 and fn == 0,
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Audit / reconciliation
# --------------------------------------------------------------------------- #

def audit(jd, vocab, gt, tag, jd_level, metrics) -> list[tuple[str, bool, str]]:
    """Return a list of (check name, passed, detail). Raises nothing; caller decides."""
    vocab_set = set(vocab)
    checks = []

    def add(name, ok, detail=""):
        checks.append((name, bool(ok), detail))
    add("All JD ids present in JD-level results", set(jd.jd_id) == set(jd_level.jd_id) and len(jd_level) == len(jd),
        f"{len(jd_level)} of {len(jd)}")
    add("No duplicate JD ids", jd.jd_id.is_unique)
    add("Every ground-truth skill is in the approved vocabulary", gt.skill.isin(vocab_set).all())
    add("No duplicate (jd_id, skill) in ground truth", not gt.duplicated(["jd_id", "skill"]).any())
    add("Consistency: every ground-truth skill is re-found in its description by the same extractor (not an independent check)",
        all(s in find_mentions(jd.set_index("jd_id").loc[j, "description"].replace(jd.set_index("jd_id").loc[j, "title"], " "), vocab)
            for j, s in zip(gt.jd_id, gt.skill)))
    n_raw = sum(len(parse_model_tags(t)) for t in jd.model_tags)
    add("Every raw predicted tag is classified (Correct/Wrong/Duplicate)",
        (tag.label.isin(["Correct", "Wrong", "Duplicate"])).sum() == n_raw, f"{n_raw} raw tags")
    add("No duplicate-after-normalisation tags", (tag.label == "Duplicate").sum() == 0)
    add("TP + FN equals number of ground-truth skills", metrics["TP"] + metrics["FN"] == len(gt),
        f"{metrics['TP']}+{metrics['FN']} vs {len(gt)}")
    add("TP + FP equals number of predicted tags", metrics["TP"] + metrics["FP"] == n_raw,
        f"{metrics['TP']}+{metrics['FP']} vs {n_raw}")
    add("JD-level TP/FP/FN sums reconcile with tag-level counts",
        (jd_level.TP.sum(), jd_level.FP.sum(), jd_level.FN.sum()) == (metrics["TP"], metrics["FP"], metrics["FN"]))
    add("Required + optional ground truth equals total ground truth",
        metrics["required_TP"] + metrics["required_FN"] + metrics["optional_TP"] + metrics["optional_FN"] == len(gt))
    # independent recomputation with plain set logic
    tp = fp = fn = 0
    for r in jd.itertuples(index=False):
        pred = set()
        for t in parse_model_tags(r.model_tags):
            c, _, _ = normalise_tag(t, vocab_set)
            pred.add(c if c else f"OOV::{t}")
        truth = set(gt.loc[gt.jd_id == r.jd_id, "skill"])
        tp += len(pred & truth); fp += len(pred - truth); fn += len(truth - pred)
    add("Independent set-based recomputation matches TP/FP/FN", (tp, fp, fn) == (metrics["TP"], metrics["FP"], metrics["FN"]),
        f"independent={tp},{fp},{fn}")
    p, r = tp / (tp + fp), tp / (tp + fn)
    add("Precision/recall/F1 match independent formulas",
        abs(p - metrics["precision"]) < 1e-12 and abs(r - metrics["recall"]) < 1e-12
        and abs(2 * p * r / (p + r) - metrics["f1"]) < 1e-12)
    return checks


# --------------------------------------------------------------------------- #
# Sensitivity analysis for flagged synonym decisions
# --------------------------------------------------------------------------- #

def sensitivity_strict_synonyms(jd, gt, vocab) -> dict:
    """Re-run the evaluation without the two flagged (judgement-call) synonym mappings."""
    strict = {k: v for k, v in SYNONYMS.items() if not v[2]}
    tag = evaluate(jd, gt, vocab, synonyms=strict)
    tp, fp, fn = (int((tag.label == l).sum()) for l in ("Correct", "Wrong", "Missing"))
    return prf(tp, fp, fn)


# --------------------------------------------------------------------------- #
# Error analysis (three recurring failure patterns)
# --------------------------------------------------------------------------- #

PATTERNS = [
    {
        "id": "P1", "name": "Generic soft-skill tags outside the approved vocabulary",
        "error_type": "False positive (FP)",
        "what": "The model emits generic soft-skill labels (Leadership, Teamwork, Problem Solving, "
                "Communication, Time Management) that are not approved skills and are not stated in the JD.",
        "why": "These tags can never match a student's approved-skill profile, so they add noise, inflate tag lists "
               "and can distort match scores. 'Communication' also shows the model reacting to boilerplate "
               "('Good communication matters in this team') that appears in all 50 JDs.",
        "examples": ["JD026", "JD001", "JD023"],
    },
    {
        "id": "P2", "name": "Unsupported in-vocabulary technical tags (domain drift)",
        "error_type": "False positive (FP)",
        "what": "The model adds approved technical skills (SAP, Kubernetes, Blockchain, Machine Learning) that the "
                "JD never mentions and that do not fit the role (e.g. Kubernetes for a Finance intern, SAP for HR).",
        "why": "Because these are valid vocabulary items they WILL match students holding them, producing false "
               "matches and showing candidates irrelevant roles; unlike P1 they pass vocabulary validation. "
               "Observation (untested hypothesis, not a separate failure category): each of the four tags appears under "
               "a single company - Kubernetes at Lumen Cloud Systems (3 of its 4 JDs), Blockchain at Kosha Fintech (3 of 5), "
               "Machine Learning at Nimbus AI Labs (2 of 2), SAP at Orbit Logistics (4 of 5) - which may suggest the model is "
               "influenced by company names rather than the JD text. With 50 small, synthetic JDs this association does not "
               "establish causation.",
        "examples": ["JD007", "JD040", "JD041"],
    },
    {
        "id": "P3", "name": "Systematic omission of optional (bonus / nice-to-have) skills",
        "error_type": "False negative (FN)",
        "what": "Skills the JD explicitly names as 'Bonus if you have used', 'Nice to have' or 'a plus, not a must' "
                "are mostly not tagged, even when every required skill in the same JD is tagged correctly.",
        "why": "Students who hold these skills are not surfaced for the role (hidden opportunities) and "
               "candidates cannot be ranked by optional-skill fit.",
        "examples": ["JD017", "JD033", "JD042"],
    },
]
OTHER_PATTERN = {"id": "O", "name": "Other: missed required skill (no recurring pattern identified)"}


def _pattern_of(row) -> tuple[str, str]:
    if row.label == "Wrong" and row.error_reason == "out_of_vocabulary":
        return "P1", PATTERNS[0]["name"]
    if row.label == "Wrong" and row.error_reason == "in_vocabulary_unsupported":
        return "P2", PATTERNS[1]["name"]
    if row.label == "Missing" and row.requirement_type == "optional":
        return "P3", PATTERNS[2]["name"]
    return OTHER_PATTERN["id"], OTHER_PATTERN["name"]


def build_error_analysis(ctx: dict) -> dict:
    tag, jd, gt = ctx["tag"], ctx["jd"].set_index("jd_id"), ctx["gt"]
    err = tag[tag.label.isin(["Wrong", "Missing"])].copy()
    pats = err.apply(_pattern_of, axis=1, result_type="expand")
    err["pattern_id"], err["pattern_name"] = pats[0], pats[1]
    err["model_tags_full"] = err.jd_id.map(lambda j: "; ".join(parse_model_tags(jd.loc[j, "model_tags"])))
    err["ground_truth_full"] = err.jd_id.map(
        lambda j: "; ".join(f"{s} ({q})" for s, q in zip(gt[gt.jd_id == j].skill, gt[gt.jd_id == j].requirement)))
    instances = err[["pattern_id", "pattern_name", "jd_id", "title", "label", "skill", "raw_model_tag",
                     "requirement_type", "error_reason", "evidence", "model_tags_full", "ground_truth_full"]]
    instances = instances.rename(columns={"skill": "skill_or_tag"}).sort_values(["pattern_id", "jd_id"]).reset_index(drop=True)

    summary, examples = [], []
    for p in PATTERNS:
        sub = instances[instances.pattern_id == p["id"]]
        summary.append({"pattern_id": p["id"], "pattern_name": p["name"], "error_type": p["error_type"],
                        "n_errors": len(sub), "n_jds_affected": sub.jd_id.nunique(),
                        "jd_ids": ", ".join(sorted(sub.jd_id.unique())),
                        "tags_or_skills": "; ".join(f"{k} x{v}" for k, v in Counter(sub.skill_or_tag).most_common()),
                        "what_model_does": p["what"], "why_it_matters": p["why"],
                        "example_jd_ids": ", ".join(p["examples"])})
        for jid in p["examples"]:
            row = sub[sub.jd_id == jid]
            if row.empty:
                raise ValueError(f"Example {jid} has no {p['id']} error")
            row = row.iloc[0]
            skill_sents = " ".join(dict.fromkeys(gt[gt.jd_id == jid].evidence))
            if p["id"] == "P3":
                why = (f"'{row.skill_or_tag}' is explicitly stated as {row.requirement_type} in the JD but was not tagged; "
                       "all other skills in this JD were tagged correctly.")
                ev = row.evidence
            else:
                why = (f"'{row.raw_model_tag}' is {'not an approved skill' if p['id']=='P1' else 'an approved skill'} "
                       "and is not mentioned anywhere in the description, which lists its skills explicitly.")
                ev = skill_sents
            examples.append({"pattern_id": p["id"], "jd_id": jid, "title": row.title, "label": row.label,
                             "tag_or_skill": row.skill_or_tag, "description_evidence": ev,
                             "model_prediction": row.model_tags_full, "ground_truth": row.ground_truth_full,
                             "why_it_belongs": why})
    other = instances[instances.pattern_id == "O"]
    summary.append({"pattern_id": "O", "pattern_name": OTHER_PATTERN["name"], "error_type": "False negative (FN)",
                    "n_errors": len(other), "n_jds_affected": other.jd_id.nunique(),
                    "jd_ids": ", ".join(sorted(other.jd_id.unique())),
                    "tags_or_skills": "; ".join(f"{k} x{v}" for k, v in Counter(other.skill_or_tag).most_common()),
                    "what_model_does": "Required skills listed in the JD are omitted. Spread across many JDs and skills with "
                                       "no consistent trigger found; reported for completeness, not as a pattern.",
                    "why_it_matters": "Hides relevant opportunities from students who hold the missing required skill.",
                    "example_jd_ids": ""})
    n_err = len(instances)
    assert n_err == ctx["metrics"]["FP"] + ctx["metrics"]["FN"], "error instances must equal FP+FN"
    return {"instances": instances, "summary": pd.DataFrame(summary), "examples": pd.DataFrame(examples)}


# --------------------------------------------------------------------------- #
# Recommended improvement (text shared by Excel, PDF; not implemented or tested here)
# --------------------------------------------------------------------------- #

IMPROVEMENT = {
    "title": "Evidence-grounded, vocabulary-constrained tagging",
    "change": ("Add a verification layer after the tagger: a tag is emitted only if (a) it maps to an approved skill "
               "(exact name or a documented synonym such as Node -> Node.js) and (b) the tagger returns a verbatim "
               "span of the JD that supports it, which is checked by string/semantic match. Tags failing either "
               "test are dropped."),
    "addresses": "Patterns P1 and P2 (all FPs). It does not address P3, the next priority.",
    "why_first": ("FPs are never valid, hit 25 of 50 JDs, and cause wrong matches. The fix is deterministic, cheap, "
                  "needs no retraining and is easy to measure. Optional-skill omissions (P3) are lower-severity and "
                  "fixing them risks adding new FPs, so they should follow once precision is controlled."),
    "validation": ("Re-run the tagger with the layer on the same 50 JDs and score against the same ground truth. "
                   "Pre-registered targets: precision rises from the baseline; FP falls sharply; TP does not fall "
                   "(recall and required/optional recall no worse than baseline); no new FPs introduced. Also test "
                   "ablations (vocabulary-only vs evidence-only) and a fresh annotated JD set, because these 50 "
                   "synthetic JDs are highly templated. NOT yet implemented or tested."),
}


# --------------------------------------------------------------------------- #
# Orchestration
# --------------------------------------------------------------------------- #

def run(data_dir: Path, results_dir: Path, write_reports: bool = True) -> dict:
    results_dir.mkdir(parents=True, exist_ok=True)
    jd, vocab = load_inputs(data_dir)
    qc = quality_checks(jd, vocab)
    gt = extract_ground_truth(jd, vocab)
    tag = evaluate(jd, gt, vocab)
    jd_level = build_jd_level(jd, tag, gt)
    metrics = overall_metrics(tag, jd_level)
    checks = audit(jd, vocab, gt, tag, jd_level, metrics)
    failed = [c for c in checks if not c[1]]
    if failed:
        raise RuntimeError(f"Audit checks failed: {failed}")
    ctx = dict(jd=jd, vocab=vocab, qc=qc, gt=gt, tag=tag, jd_level=jd_level, metrics=metrics, checks=checks,
               sensitivity=sensitivity_strict_synonyms(jd, gt, vocab))
    ctx["error_analysis"] = build_error_analysis(ctx)
    ctx["policy"] = dict(synonyms=SYNONYMS, optional_cues=OPTIONAL_CUES.pattern, required_cues=REQUIRED_CUES.pattern,
                         review_notes=REVIEW_NOTES, improvement=IMPROVEMENT, patterns=PATTERNS,
                         manual_overrides=MANUAL_OVERRIDES,
                         near_misses=audit_description_near_misses(jd, vocab),
                         title_echo=title_echo_audit(jd, vocab))
    if write_reports:
        write_outputs(ctx, results_dir)
    return ctx


def write_outputs(ctx: dict, results_dir: Path) -> None:
    ctx["jd_level"].to_csv(results_dir / "jd_level_results.csv", index=False)
    ctx["tag"].to_csv(results_dir / "tag_level_results.csv", index=False)
    ctx["gt"].drop(columns=["cue"]).to_csv(results_dir / "ground_truth_annotations.csv", index=False)
    ctx["error_analysis"]["instances"].to_csv(results_dir / "error_analysis.csv", index=False)
    from report_writers import write_excel, write_pdf  # local import keeps core importable without openpyxl/reportlab
    write_excel(ctx, results_dir / "evaluation_results.xlsx")
    write_pdf(ctx, results_dir / "analysis_report.pdf")


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", type=Path, default=root / "data")
    ap.add_argument("--results-dir", type=Path, default=root / "results")
    args = ap.parse_args(argv)
    try:
        ctx = run(args.data_dir, args.results_dir)
    except (FileNotFoundError, ValueError, RuntimeError, AssertionError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    m = ctx["metrics"]
    fmt = lambda v: "n/a" if v is None else f"{v:.4f}"
    print(f"JDs: {m['n_jds']}  GT skills: {m['ground_truth_skills']}  predicted tags: {m['predicted_tags_evaluated']}")
    print(f"TP={m['TP']} FP={m['FP']} FN={m['FN']}")
    print(f"Precision={fmt(m['precision'])} Recall={fmt(m['recall'])} F1={fmt(m['f1'])}")
    print(f"Required recall={fmt(m['required_recall'])} ({m['required_TP']}/{m['required_TP']+m['required_FN']})  "
          f"Optional recall={fmt(m['optional_recall'])} ({m['optional_TP']}/{m['optional_TP']+m['optional_FN']})")
    print(f"Audit checks passed: {sum(c[1] for c in ctx['checks'])}/{len(ctx['checks'])}")
    print(f"Results written to {args.results_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
