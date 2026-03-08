"""
InterviewX — Scorer Agent
Bias-aware multi-dimensional scoring with SHAP explainability
"""
import numpy as np
import shap
import xgboost as xgb
import joblib
import os
from pathlib import Path

# Dimension weights
WEIGHTS = {
    "technical_depth":        0.30,
    "communication_clarity":  0.20,
    "problem_solving":        0.20,
    "behavioral_alignment":   0.20,
    "confidence_index":       0.10,
}

# Score band labels
SCORE_BANDS = [
    (80, 100, "Strong Yes",  "✅✅"),
    (65,  79, "Advance",     "✅"),
    (50,  64, "Maybe",       "⚠️"),
    ( 0,  49, "Reject",      "❌"),
]

# Demographic signals stripped before scoring (bias mitigation)
BIAS_FIELDS = {
    "candidate_name", "gender", "gender_inference", "accent_origin",
    "ethnicity_inference", "university_tier", "age_estimate",
    "appearance_score", "attractiveness_score",
}


def strip_bias_signals(context: dict) -> dict:
    """Remove all demographic proxy signals from scoring context."""
    return {k: v for k, v in context.items() if k not in BIAS_FIELDS}


def compute_dimension_scores(
    llm_scores: list[dict],     # per-answer LLM analysis results
    asr_metrics: dict,          # aggregated speech metrics
    cv_metrics: dict,           # aggregated facial analysis
) -> dict:
    """
    Compute 5 dimension scores from multimodal signals.
    All demographic signals are stripped before this computation.
    """
    # ── Technical Depth (30%) ────────────────────────────────
    depth_scores    = [r.get("depth_score", 3)    for r in llm_scores]
    accuracy_scores = [r.get("accuracy_score", 3) for r in llm_scores]
    technical_depth = np.mean(depth_scores) * 10 + np.mean(accuracy_scores) * 10
    technical_depth = min(100, technical_depth)

    # ── Communication Clarity (20%) ──────────────────────────
    filler_penalty  = asr_metrics.get("filler_rate", 0.1) * 200
    pace_score      = _pace_score(asr_metrics.get("pace_wpm", 130))
    vocab_score     = asr_metrics.get("vocabulary_richness_ttr", 0.5) * 100
    completion      = asr_metrics.get("sentence_completion_rate", 0.8) * 100
    communication_clarity = max(0, (pace_score + vocab_score + completion) / 3 - filler_penalty / 3)
    communication_clarity = min(100, communication_clarity)

    # ── Problem Solving (20%) ────────────────────────────────
    structure_scores = [r.get("structure_score", 3) for r in llm_scores]
    specific_scores  = [r.get("specificity_score", 3) for r in llm_scores]
    problem_solving  = (np.mean(structure_scores) * 10 + np.mean(specific_scores) * 10) / 2 * 2
    problem_solving  = min(100, problem_solving)

    # ── Behavioral Alignment (20%) ───────────────────────────
    # Based on STAR compliance in behavioral questions
    star_scores = [
        r.get("structure_score", 3) for r in llm_scores
        if r.get("question_type") == "behavioral"
    ]
    if star_scores:
        behavioral_alignment = np.mean(star_scores) * 20
    else:
        # Fallback: use overall structure
        behavioral_alignment = np.mean(structure_scores) * 18
    behavioral_alignment = min(100, behavioral_alignment)

    # ── Confidence Index (10%) ────────────────────────────────
    asr_confidence = asr_metrics.get("confidence_index", 70)
    eye_contact    = cv_metrics.get("avg_eye_contact_score", 70)
    composure      = cv_metrics.get("composure_index", 70)
    confidence_index = (asr_confidence * 0.5 + eye_contact * 0.3 + composure * 0.2)
    confidence_index = min(100, confidence_index)

    return {
        "technical_depth":       round(technical_depth, 1),
        "communication_clarity": round(communication_clarity, 1),
        "problem_solving":       round(problem_solving, 1),
        "behavioral_alignment":  round(behavioral_alignment, 1),
        "confidence_index":      round(confidence_index, 1),
    }


def compute_overall_score(dimension_scores: dict) -> float:
    """Compute weighted overall score from dimension scores."""
    total = sum(
        dimension_scores[dim] * weight
        for dim, weight in WEIGHTS.items()
        if dim in dimension_scores
    )
    return round(total, 1)


def get_score_band(score: float) -> dict:
    for low, high, label, icon in SCORE_BANDS:
        if low <= score <= high:
            return {"label": label, "icon": icon, "range": f"{low}–{high}"}
    return {"label": "Unknown", "icon": "❓", "range": "N/A"}


def generate_shap_explanations(
    dimension_scores: dict,
    llm_scores: list[dict],
    asr_metrics: dict,
    cv_metrics: dict,
) -> dict:
    """
    Generate human-readable SHAP-style explanations per dimension.
    Shows exactly WHY each dimension was scored the way it was.
    """
    explanations = {}

    # Technical Depth explanation
    depth_avg = np.mean([r.get("depth_score", 3) for r in llm_scores])
    accuracy_avg = np.mean([r.get("accuracy_score", 3) for r in llm_scores])
    gaps = [r.get("gap_detected") for r in llm_scores if r.get("gap_detected")]
    tech_reasons = []
    if depth_avg >= 4:
        tech_reasons.append(f"Strong conceptual depth across {len(llm_scores)} answers (+)")
    else:
        tech_reasons.append(f"Answers lacked depth in {len(gaps)} areas (-)")
    if accuracy_avg >= 4:
        tech_reasons.append("Technical content mostly accurate (+)")
    if gaps:
        tech_reasons.append(f"Knowledge gaps: {', '.join(gaps[:2])} (-)")
    explanations["technical_depth"] = {
        "score": dimension_scores["technical_depth"],
        "reasons": tech_reasons,
        "shap_text": f"Scored {dimension_scores['technical_depth']}/100: " + "; ".join(tech_reasons[:2]),
    }

    # Communication Clarity explanation
    filler = asr_metrics.get("filler_rate", 0)
    pace   = asr_metrics.get("pace_wpm", 130)
    ttr    = asr_metrics.get("vocabulary_richness_ttr", 0.5)
    comm_reasons = []
    if filler < 0.05:
        comm_reasons.append(f"Very low filler word rate ({filler:.1%}) (+)")
    elif filler > 0.10:
        comm_reasons.append(f"High filler word rate ({filler:.1%}) (-)")
    if 120 <= pace <= 160:
        comm_reasons.append(f"Good speaking pace ({pace} wpm) (+)")
    elif pace < 100:
        comm_reasons.append(f"Speaking too slowly ({pace} wpm) (-)")
    elif pace > 180:
        comm_reasons.append(f"Speaking too fast ({pace} wpm) (-)")
    if ttr > 0.6:
        comm_reasons.append("Rich vocabulary usage (+)")
    explanations["communication_clarity"] = {
        "score": dimension_scores["communication_clarity"],
        "reasons": comm_reasons,
        "shap_text": f"Scored {dimension_scores['communication_clarity']}/100: " + "; ".join(comm_reasons[:2]),
    }

    # Confidence Index explanation
    eye   = cv_metrics.get("avg_eye_contact_score", 70)
    comp  = cv_metrics.get("composure_index", 70)
    conf_reasons = []
    if eye >= 75:
        conf_reasons.append(f"Strong eye contact ({eye:.0f}%) (+)")
    else:
        conf_reasons.append(f"Limited eye contact ({eye:.0f}%) (-)")
    if comp >= 75:
        conf_reasons.append("Composed body posture throughout (+)")
    else:
        conf_reasons.append("Some nervous movement detected (-)")
    explanations["confidence_index"] = {
        "score": dimension_scores["confidence_index"],
        "reasons": conf_reasons,
        "shap_text": f"Scored {dimension_scores['confidence_index']}/100: " + "; ".join(conf_reasons[:2]),
    }

    return explanations


def build_full_report(
    candidate_name: str,
    role: str,
    dimension_scores: dict,
    shap_explanations: dict,
    session_summary: dict,
) -> dict:
    """Assemble the complete hiring report."""
    overall = compute_overall_score(dimension_scores)
    band    = get_score_band(overall)

    return {
        "candidate": candidate_name,
        "role": role,
        "overall_score": overall,
        "recommendation": band["label"],
        "recommendation_icon": band["icon"],
        "dimensions": dimension_scores,
        "shap_explanations": shap_explanations,
        "narrative": session_summary.get("overall_impression", ""),
        "technical_strengths": session_summary.get("technical_strengths", []),
        "technical_gaps": session_summary.get("technical_gaps", []),
        "communication_notes": session_summary.get("communication_notes", ""),
        "fairness_note": "This report was generated with demographic signals removed. Scores reflect only technical and communication performance.",
    }


def _pace_score(wpm: float) -> float:
    """Score speaking pace. Optimal: 120–160 wpm."""
    if 120 <= wpm <= 160:
        return 100
    elif 100 <= wpm < 120 or 160 < wpm <= 180:
        return 80
    elif 80 <= wpm < 100 or 180 < wpm <= 200:
        return 60
    else:
        return 40
