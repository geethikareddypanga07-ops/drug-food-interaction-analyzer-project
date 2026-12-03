"""Interaction Management Assistant built strictly from analysis outputs and verified retrieved evidence."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.services.evidence_service import (
    _normalize_drug_search_term,
    _normalize_food_search_term,
    evidence_service,
)

SAFETY_NOTICE = (
    "This is an educational research-support tool, not personalised medical advice. "
    "Do not change prescribed medication based on these results. "
    "Discuss possible interactions and dietary changes with a qualified healthcare professional."
)

_MECHANISM_SENTENCE_HINTS = (
    "cyp3a4",
    "cyp2c9",
    "cyp1a2",
    "cyp2c19",
    "cyp2d6",
    "cytochrome",
    "p-glycoprotein",
    "oatp",
    "vitamin k",
    "clotting",
    "coagulation",
    "antagon",
    "inhibit",
    "induc",
    "bioavailability",
    "first-pass",
    "clearance",
    "absorption",
    "metabolism",
    "furanocoumarin",
    "bergamottin",
    "naringin",
    "transporter",
)


def _split_sentences(text: str) -> List[str]:
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if len(p.strip()) >= 20]


class ManagementService:
    """Synthesizes sections A–E of the Interaction Management Assistant without fabricating advice."""

    def build_management_plan(
        self,
        analysis_result: Dict[str, Any],
        evidence_result: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Generates structured educational interaction management strictly from analysis + evidence."""
        drug_name = str(analysis_result.get("drug") or "").strip()
        food_name = str(analysis_result.get("food") or "").strip()
        is_whole_food = bool(
            analysis_result.get("is_whole_food")
            or analysis_result.get("analysis_mode") == "whole_food_constituents"
        )

        if evidence_result is None:
            evidence_result = evidence_service.search_evidence(
                drug_name,
                food_name,
                drug_provenance=analysis_result.get("drug_provenance"),
                food_provenance=analysis_result.get("food_provenance"),
            )

        drug_norm = _normalize_drug_search_term(drug_name, analysis_result.get("drug_provenance"))
        food_norm = _normalize_food_search_term(food_name, analysis_result.get("food_provenance"))

        applicability = analysis_result.get("applicability") or {}
        app_status = applicability.get("status") or "Coverage unknown"
        app_msg = applicability.get("message") or ""
        is_oor = bool(
            applicability.get("is_out_of_range")
            or app_status in ("Outside observed training feature range", "Coverage unknown")
        )

        probs = analysis_result.get("research_probabilities")
        pred_class_name = str(analysis_result.get("class_name") or analysis_result.get("predicted_class") or "Unknown")
        constituent_count = int(analysis_result.get("constituent_count") or 0)

        strongest_evidence = evidence_result.get("strongest_evidence_type", "No reliable evidence found")
        human_clinical = bool(evidence_result.get("human_clinical_evidence_exists"))
        evidence_items: List[Dict[str, Any]] = evidence_result.get("items") or []
        direct_items = [it for it in evidence_items if it.get("directly_discusses_pair")]

        # ── A. Interaction Summary ──────────────────────────────────────────────
        if is_whole_food:
            pred_plain = (
                f"{food_name} was screened as a whole food across {constituent_count} unique-SMILES "
                f"constituents from Phenol-Explorer 3.6. Each constituent received its own XGBoost "
                f"research class; no overall food-level class or safety rating is generated."
            )
        else:
            p0 = float((probs or {}).get("class_0_negative", 0.0)) * 100.0
            p1 = float((probs or {}).get("class_1_positive", 0.0)) * 100.0
            p2 = float((probs or {}).get("class_2_non_significant", 0.0)) * 100.0
            pred_plain = (
                f"The 18-feature XGBoost research model placed {drug_name} + {food_name} in "
                f"'{pred_class_name}' (Negative {p0:.1f}%, Positive {p1:.1f}%, Non-Significant {p2:.1f}%). "
                "This is a statistical classification learned from benchmark chemical structures — "
                "not a measure of clinical severity, and 'Positive' or 'Non-Significant' does not certify safety."
            )

        interaction_summary: Dict[str, Any] = {
            "drug": drug_name,
            "food": food_name,
            "is_whole_food": is_whole_food,
            "constituent_count": constituent_count if is_whole_food else None,
            "research_class": pred_class_name,
            "research_probabilities": probs if not is_whole_food else None,
            "applicability_status": app_status,
            "applicability_warning": is_oor,
            "applicability_message": app_msg,
            "prediction_explanation": pred_plain,
            "clinical_evidence_status": strongest_evidence,
            "human_clinical_evidence_exists": human_clinical,
            "computational_vs_clinical_note": (
                "Computational XGBoost/SHAP predictions describe chemical-feature patterns in the benchmark "
                "dataset and must always be kept separate from verified clinical and FDA evidence."
            ),
        }

        # ── B. Understanding the Interaction ────────────────────────────────────
        mechanisms = self._extract_supported_mechanisms(direct_items)
        if not direct_items:
            simple_exp = (
                f"While the computational model generated a chemical screening classification for "
                f"{drug_name} with {food_name}, our real-time search of FDA labels, PubMed, Europe PMC, "
                f"and NIH resources did not find reliable direct clinical studies proving or ruling out an "
                f"interaction between this specific pair."
            )
            human_ev_text = (
                f"No reliable direct human clinical or observational evidence was retrieved for "
                f"{drug_norm} with {food_norm}."
            )
        elif human_clinical:
            direct_titles = "; ".join(it["title"] for it in direct_items[:2])
            simple_exp = (
                f"Published clinical or regulatory records directly address {drug_norm} and {food_norm} "
                f"({strongest_evidence}). Relevant sources include: {direct_titles}."
            )
            human_ev_text = (
                f"Yes — {strongest_evidence.lower()} directly involving {drug_norm} and {food_norm} "
                f"was retrieved ({len(direct_items)} directly relevant record(s))."
            )
        else:
            simple_exp = (
                f"Retrieved sources for {drug_norm} + {food_norm} are currently limited to mechanistic or "
                f"laboratory findings ({strongest_evidence}). Laboratory activity does not automatically "
                f"confirm a clinically meaningful effect in humans."
            )
            human_ev_text = (
                f"Direct human clinical trials were not found; only mechanistic/laboratory studies were retrieved."
            )

        uncertainty_notes: List[str] = []
        if not human_clinical:
            uncertainty_notes.append(
                "Human clinical evidence for this exact pair is limited or absent; biological effects in patients remain uncertain."
            )
        if evidence_result.get("source_disagreement"):
            uncertainty_notes.append(str(evidence_result["source_disagreement"]))
        if is_oor:
            uncertainty_notes.append(
                f"Model applicability is '{app_status}': chemical descriptors sit outside core training coverage, so benchmark accuracy metrics do not apply reliably here."
            )
        if is_whole_food:
            missing_cnt = int((analysis_result.get("food_provenance") or {}).get("excluded_missing_smiles_count") or 0)
            uncertainty_notes.append(
                f"Whole foods vary in natural constituent concentrations; Phenol-Explorer 3.6 covers phenolic compounds only ({missing_cnt} constituent(s) lacked SMILES structures)."
            )
        if not uncertainty_notes:
            uncertainty_notes.append(
                "Computational dataset classes (0/1/2) reflect benchmark research labels, not individual patient dosing or clinical risk magnitude."
            )

        understanding = {
            "simple_explanation": simple_exp,
            "known_mechanisms": mechanisms,
            "human_clinical_evidence": human_ev_text,
            "uncertainty_notes": uncertainty_notes,
        }

        # ── C. Evidence-Backed Management Suggestions & Food Alternatives ───────
        suggestions, alternatives, alt_note = self._build_evidence_backed_suggestions(
            drug_norm=drug_norm,
            food_norm=food_norm,
            direct_items=direct_items,
            human_clinical=human_clinical,
        )

        # ── D. Questions for a Healthcare Professional ──────────────────────────
        questions = self._build_clinician_questions(
            drug_name=drug_name,
            food_name=food_name,
            is_whole_food=is_whole_food,
            human_clinical=human_clinical,
            is_oor=is_oor,
            direct_items=direct_items,
        )

        return {
            "drug": drug_name,
            "food": food_name,
            "interaction_summary": interaction_summary,
            "understanding": understanding,
            "management_suggestions": suggestions,
            "alternative_foods": alternatives,
            "alternative_foods_note": alt_note,
            "questions_for_clinician": questions,
            "safety_notice": SAFETY_NOTICE,
        }

    @staticmethod
    def _extract_supported_mechanisms(direct_items: List[Dict[str, Any]]) -> List[Dict[str, str]]:
        """Extracts mechanism statements strictly from retrieved pair-specific sources."""
        out: List[Dict[str, str]] = []
        seen: set[str] = set()
        for it in direct_items:
            text = str(it.get("summary") or "")
            for sent in _split_sentences(text):
                low = sent.lower()
                if any(h in low for h in _MECHANISM_SENTENCE_HINTS):
                    norm_key = low[:80]
                    if norm_key in seen:
                        continue
                    seen.add(norm_key)
                    out.append(
                        {
                            "statement": sent,
                            "source_title": str(it.get("title") or it.get("source_name") or "Retrieved Source"),
                            "source_url": str(it.get("url") or ""),
                            "evidence_type": str(it.get("evidence_type") or ""),
                        }
                    )
                    if len(out) >= 4:
                        return out
        return out

    def _build_evidence_backed_suggestions(
        self,
        drug_norm: str,
        food_norm: str,
        direct_items: List[Dict[str, Any]],
        human_clinical: bool,
    ) -> tuple[List[Dict[str, str]], List[Dict[str, str]], str]:
        """Builds suggestions strictly from real FDA labels and direct peer-reviewed items."""
        suggestions: List[Dict[str, str]] = []
        alternatives: List[Dict[str, str]] = []
        fda_direct = [it for it in direct_items if it.get("source_type") == "Official Regulatory Label"]
        clinical_direct = [
            it
            for it in direct_items
            if it.get("evidence_type") in ("Direct clinical evidence", "Human observational evidence")
        ]

        # Extract genuine management notes directly from FDA label text when present
        for fda in fda_direct:
            summary = str(fda.get("summary") or "")
            low = summary.lower()
            if "avoid" in low or "grapefruit" in low:
                detail = (
                    f"The retrieved FDA prescribing label for {drug_norm} directly notes an interaction "
                    f"with {food_norm} (label excerpt: \"{summary}\"). Discuss dietary avoidance or "
                    f"precautions with your prescriber or pharmacist without altering your prescribed dose."
                )
            elif "consistent" in low or "vitamin k" in low or "diet" in low or "inr" in low:
                detail = (
                    f"The retrieved FDA prescribing label for {drug_norm} discusses dietary {food_norm} "
                    f"(label excerpt: \"{summary}\"). Maintaining steady dietary patterns and clinician-guided "
                    f"monitoring should be reviewed with your healthcare provider rather than self-adjusting treatment."
                )
            else:
                detail = (
                    f"Retrieved FDA prescribing information mentions {food_norm} (\"{summary}\"). "
                    "Review this prescribing-label note with your clinician before making dietary changes."
                )

            suggestions.append(
                {
                    "title": f"Follow Official FDA Label Guidance for {drug_norm}",
                    "detail": detail,
                    "source_title": str(fda.get("title") or "FDA Drug Label"),
                    "source_url": str(fda.get("url") or ""),
                    "evidence_type": str(fda.get("evidence_type") or "Direct clinical evidence"),
                }
            )

        # Add peer-reviewed clinical summary item if direct human evidence exists
        for lit in clinical_direct[:2]:
            if lit.get("source_type") == "Official Regulatory Label":
                continue
            suggestions.append(
                {
                    "title": "Review Peer-Reviewed Clinical Findings with Your Clinician",
                    "detail": (
                        f"Published clinical/observational literature directly examined {drug_norm} and "
                        f"{food_norm}: \"{lit.get('summary')}\" Do not stop or alter prescribed medication; "
                        f"share this study context with your pharmacist or physician."
                    ),
                    "source_title": str(lit.get("title") or "PubMed Citation"),
                    "source_url": str(lit.get("url") or ""),
                    "evidence_type": str(lit.get("evidence_type") or "Human observational evidence"),
                }
            )
            if len(suggestions) >= 3:
                break

        # Evidence-backed alternative foods ONLY when reliable literature explicitly supports it
        # Specifically: verified CYP3A4 grapefruit interaction backed by retrieved FDA/PubMed evidence
        if (
            direct_items
            and human_clinical
            and any(w in food_norm.lower() for w in ("grapefruit", "pomelo", "seville orange"))
            and any("cyp3a4" in str(it.get("summary") or "").lower() or "grapefruit" in str(it.get("summary") or "").lower() for it in direct_items)
        ):
            alt_items, _ = evidence_service._fetch_pubmed(
                "orange juice", "furanocoumarin", float(settings.EVIDENCE_REQUEST_TIMEOUT)
            )
            if not alt_items:
                alt_items, _ = evidence_service._fetch_pubmed(
                    "sweet orange", "CYP3A4", float(settings.EVIDENCE_REQUEST_TIMEOUT)
                )
            valid_alt = [
                it
                for it in alt_items
                if "orange" in str(it.get("title") or "").lower()
                or "furanocoumarin" in str(it.get("summary") or "").lower()
                or "bergamottin" in str(it.get("summary") or "").lower()
            ]
            if valid_alt:
                ref = valid_alt[0]
                alternatives.append(
                    {
                        "alternative_food": "Sweet orange (Citrus sinensis)",
                        "reason": (
                            "Unlike grapefruit juice, common sweet orange varieties generally lack the intestinal "
                            "CYP3A4-inactivating furanocoumarins (such as bergamottin / 6',7'-dihydroxybergamottin) "
                            "implicated in CYP3A4 food-drug interactions. Confirm suitability for your personal regimen with your pharmacist."
                        ),
                        "source_title": str(ref.get("title") or ""),
                        "source_url": str(ref.get("url") or ""),
                        "pmid": str(ref.get("pmid") or ""),
                    }
                )

        if not suggestions:
            suggestions.append(
                {
                    "title": "No Pair-Specific Clinical Management Guideline Retrieved",
                    "detail": (
                        f"Neither official FDA labels nor peer-reviewed clinical literature retrieved a "
                        f"verified dietary management rule for {drug_norm} + {food_norm}. Rely on your "
                        "prescriber or pharmacist rather than the computational model alone, and do not "
                        "change medication timing or dosage without clinical advice."
                    ),
                    "source_title": "Retrieved Evidence Summary (No Direct Clinical Directive)",
                    "source_url": "",
                    "evidence_type": evidence_items_fallback_label(direct_items),
                }
            )

        alt_note = (
            "Supported food alternative identified from peer-reviewed CYP3A4 furanocoumarin literature."
            if alternatives
            else "No evidence-supported alternative food recommendation was identified for this drug–food pair."
        )

        return suggestions, alternatives, alt_note

    @staticmethod
    def _build_clinician_questions(
        drug_name: str,
        food_name: str,
        is_whole_food: bool,
        human_clinical: bool,
        is_oor: bool,
        direct_items: List[Dict[str, Any]],
    ) -> List[str]:
        questions: List[str] = [
            f"Is there any clinically meaningful interaction between my prescribed {drug_name} and consuming {food_name} in normal dietary amounts?",
        ]
        if is_whole_food:
            questions.append(
                f"Whole foods like {food_name} contain varying amounts of bioactive compounds — does preparation form (fresh fruit, juice, or concentrated extract) change the risk with {drug_name}?"
            )
        else:
            questions.append(
                f"Would consuming {food_name} as part of a typical meal differ from taking concentrated supplements alongside {drug_name}?"
            )

        if human_clinical and direct_items:
            questions.append(
                f"Published clinical or FDA records note a relationship between {drug_name} and {food_name} — should we keep intake consistent, limit this item, or perform any routine lab monitoring?"
            )
        else:
            questions.append(
                f"Because limited or no human clinical studies were found linking {drug_name} with {food_name}, are there any general dietary precautions I should follow while taking {drug_name}?"
            )

        if is_oor:
            questions.append(
                f"Note that the computational screening model flagged {drug_name} or {food_name} as outside its core training coverage — can you confirm whether any metabolic enzyme or transporter caution applies clinically?"
            )
        return questions[:5]


def evidence_items_fallback_label(direct_items: List[Dict[str, Any]]) -> str:
    if not direct_items:
        return "No reliable evidence found"
    return str(direct_items[0].get("evidence_type") or "Mechanistic/laboratory evidence")


management_service = ManagementService()
