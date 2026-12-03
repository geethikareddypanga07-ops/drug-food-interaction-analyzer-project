import csv
import io
import re
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from fastapi.responses import Response
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional
from app.database.session import get_db
from app.models import AnalysisHistory, Interaction
from app.schemas.interaction import (
    AnalyzeRequest,
    AnalysisResponse,
    EvidenceRequest,
    EvidenceResponse,
    ManagementRequest,
    ManagementResponse,
    PdfReportRequest,
)
from app.services.evidence_service import evidence_service
from app.services.management_service import management_service
from app.services.ml_service import ml_service
from app.services.molecular_service import AmbiguousCompoundError
from app.services.pdf_service import pdf_service

router = APIRouter(prefix="/interactions", tags=["Interactions"])

@router.post("/analyze", response_model=AnalysisResponse)
def analyze_interaction(req: AnalyzeRequest, db: Session = Depends(get_db)):
    """Analyzes metabolic interaction between a drug and a food or chemical compound."""
    drug = req.resolved_drug.strip()
    food = req.resolved_food.strip()
    if not drug or not food:
        raise HTTPException(status_code=400, detail="Both drug_name (or drug) and food_name (or food) are required.")

    try:
        result = ml_service.predict_interaction(drug, food, req.dose_level or "standard")
    except AmbiguousCompoundError as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "message": str(exc),
                "code": "AMBIGUOUS_COMPOUND",
                "role": exc.role,
                "candidates": exc.candidates,
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    
    # Save to history table in database
    try:
        hist_entry = AnalysisHistory(
            drug_name=result["drug"],
            food_name=result["food"],
            dose_level=req.dose_level or "standard",
            severity=result["interaction"]["severity"],
            predicted_class=result["predicted_class"],
            confidence=float(result["confidence"]) if result["confidence"] is not None else 0.0,
            result_json=result
        )
        db.add(hist_entry)
        db.commit()
    except Exception:
        db.rollback()

    return result
@router.post("/upload-csv")
async def upload_csv(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a CSV file."
        )

    content = await file.read()

    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail="CSV file must be smaller than 5 MB."
        )

    try:
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Could not read the CSV file."
        )

    if not reader.fieldnames:
        raise HTTPException(
            status_code=400,
            detail="CSV file is empty."
        )

    headers = {
        name.strip().lower()
        for name in reader.fieldnames
        if name
    }

    if not (
        ("drug_name" in headers or "drug" in headers)
        and ("food_name" in headers or "food" in headers)
    ):
        raise HTTPException(
            status_code=400,
            detail="CSV needs drug_name and food_name columns."
        )

    results = []
    row_number = 1

    for row in reader:
        row_number += 1

        values = {
            str(key).strip().lower(): (value or "").strip()
            for key, value in row.items()
            if key
        }

        drug = values.get("drug_name") or values.get("drug")
        food = values.get("food_name") or values.get("food")
        dose = values.get("dose_level") or "standard"

        if not drug or not food:
            results.append({
                "row": row_number,
                "status": "error",
                "message": "Drug name or food name is missing."
            })
            continue

        try:
            prediction = ml_service.predict_interaction(
                drug, food, dose
            )

            results.append({
                "row": row_number,
                "status": "success",
                "drug": drug,
                "food": food,
                "prediction": prediction
            })

        except Exception as error:
            results.append({
                "row": row_number,
                "status": "error",
                "drug": drug,
                "food": food,
                "message": str(error)
            })

    successful = sum(
        1 for item in results
        if item["status"] == "success"
    )

    return {
        "total_rows": len(results),
        "successful": successful,
        "failed": len(results) - successful,
        "results": results
    }

@router.get("/pairings")
def get_benchmark_pairings() -> List[Dict[str, Any]]:
    """Returns curated benchmark research pairings."""
    return [
        {
            "id": 1,
            "drug": "Warfarin",
            "food": "Vitamin K",
            "mechanism": "Anticoagulant antagonism via VKORC1 pathway bypass and accelerated gamma-carboxylation of clotting factors.",
            "severity": "major",
            "pathway": "VKORC1 / Hepatic Clotting Cascade",
            "predicted_class": "CLASS 3",
            "confidence": 0.94,
            "badge": "Clinical Black Box Warning"
        },
        {
            "id": 2,
            "drug": "Simvastatin",
            "food": "Naringin",
            "mechanism": "Intestinal and hepatic CYP3A4 suicide-inhibition by grapefruit furanocoumarins elevating statin AUC >3-fold.",
            "severity": "moderate",
            "pathway": "CYP3A4 / Intestinal First-Pass",
            "predicted_class": "CLASS 2",
            "confidence": 0.89,
            "badge": "Established Pharmacokinetic Clash"
        },
        {
            "id": 3,
            "drug": "Metformin",
            "food": "Dietary Compounds",
            "mechanism": "Delayed gastric emptying and modest Cmax attenuation; interaction with OCT1/OCT2 organic cation transporters.",
            "severity": "minor",
            "pathway": "OCT1 / AMPK Activation",
            "predicted_class": "CLASS 1",
            "confidence": 0.79,
            "badge": "Preclinical Pathway Modulation"
        },
        {
            "id": 4,
            "drug": "Digoxin",
            "food": "St. John's Wort",
            "mechanism": "Hyperforin PXR-mediated profound induction of ABCB1 (P-glycoprotein), slashing therapeutic cardiac glycoside concentrations.",
            "severity": "major",
            "pathway": "P-glycoprotein (ABCB1) Efflux",
            "predicted_class": "CLASS 3",
            "confidence": 0.91,
            "badge": "Therapeutic Failure Risk"
        },
        {
            "id": 5,
            "drug": "Clopidogrel",
            "food": "Curcumin",
            "mechanism": "Modulation of CYP2C19 bioactivation and additive antiplatelet hemostatic inhibition.",
            "severity": "moderate",
            "pathway": "CYP2C19 Prodrug Bioactivation",
            "predicted_class": "CLASS 2",
            "confidence": 0.82,
            "badge": "Bioactivation Interference"
        }
    ]

@router.get("/screening")
def get_research_screening() -> List[Dict[str, Any]]:
    """Returns research screening dietary bioactive compounds."""
    return [
        {
            "compound": "Quercetin",
            "name": "Quercetin",
            "potential_mechanism": "Flavonoid scaffold providing competitive inhibition of CYP3A4 and CYP1A2 in vitro.",
            "evidence_level": "Level B — In Vitro / Animal",
            "interaction_relevance": "Moderate",
            "chemical_class": "Flavonol",
            "dietary_source": "Red onions, capers, apples"
        },
        {
            "compound": "Curcumin",
            "name": "Curcumin",
            "potential_mechanism": "Non-competitive reversible inhibition of CYP1A2, CYP2C9, and P-glycoprotein ATPase activity.",
            "evidence_level": "Level B — Clinical PK Studies",
            "interaction_relevance": "Moderate / High",
            "chemical_class": "Curcuminoid Polyphenol",
            "dietary_source": "Turmeric (Curcuma longa)"
        },
        {
            "compound": "Genistein",
            "name": "Genistein",
            "potential_mechanism": "Isoflavone phytoestrogen with mild BCRP and CYP1B1 binding kinetics.",
            "evidence_level": "Level C — In Silico Docking",
            "interaction_relevance": "Minor",
            "chemical_class": "Isoflavone",
            "dietary_source": "Soybeans, legumes"
        },
        {
            "compound": "Luteolin",
            "name": "Luteolin",
            "potential_mechanism": "Weak substrate displacement at CYP3A4 catalytic site; minimal plasma concentration at culinary doses.",
            "evidence_level": "Level B — In Vitro Assays",
            "interaction_relevance": "Low / Minor",
            "chemical_class": "Flavone",
            "dietary_source": "Celery, broccoli, chamomile"
        },
        {
            "compound": "Apigenin",
            "name": "Apigenin",
            "potential_mechanism": "Flavone derivative showing allosteric modulation of GABA-A receptors and mild CYP2C9 interaction.",
            "evidence_level": "Level B — Preclinical",
            "interaction_relevance": "Minor",
            "chemical_class": "Flavone",
            "dietary_source": "Chamomile tea, parsley"
        }
    ]


def _resolve_reused_analysis(
    analysis_result: Optional[Dict[str, Any]],
    drug_name: Optional[str],
    food_name: Optional[str],
) -> Dict[str, Any]:
    """Reuses an existing analysis payload when valid; otherwise computes cleanly once."""
    if analysis_result and analysis_result.get("drug") and analysis_result.get("food"):
        return analysis_result
    d = (drug_name or "").strip()
    f = (food_name or "").strip()
    if not d or not f:
        raise HTTPException(
            status_code=400,
            detail="Either a valid analysis_result payload or both drug_name and food_name are required.",
        )
    try:
        return ml_service.predict_interaction(d, f, "standard")
    except AmbiguousCompoundError as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "message": str(exc),
                "code": "AMBIGUOUS_COMPOUND",
                "role": exc.role,
                "candidates": exc.candidates,
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/evidence", response_model=EvidenceResponse)
def retrieve_pair_evidence(req: EvidenceRequest):
    """Retrieves real biomedical & FDA label evidence for a drug-food/compound pair."""
    drug = req.drug_name.strip()
    food = req.food_name.strip()
    if not drug or not food:
        raise HTTPException(status_code=400, detail="Both drug_name and food_name are required.")
    return evidence_service.search_evidence(
        drug,
        food,
        drug_provenance=req.drug_provenance,
        food_provenance=req.food_provenance,
    )


@router.get("/evidence", response_model=EvidenceResponse)
def retrieve_pair_evidence_get(
    drug: str = Query(..., min_length=1),
    food: str = Query(..., min_length=1),
):
    """GET variant of real evidence retrieval."""
    return evidence_service.search_evidence(drug.strip(), food.strip())


@router.post("/management", response_model=ManagementResponse)
def build_interaction_management(req: ManagementRequest):
    """Generates educational management summary, evidence-backed notes, and clinician questions."""
    analysis = _resolve_reused_analysis(req.analysis_result, req.drug_name, req.food_name)
    ev = req.evidence_result
    if ev is None:
        ev = evidence_service.search_evidence(
            str(analysis.get("drug") or ""),
            str(analysis.get("food") or ""),
            drug_provenance=analysis.get("drug_provenance"),
            food_provenance=analysis.get("food_provenance"),
        )
    return management_service.build_management_plan(analysis, evidence_result=ev)


@router.post("/report/pdf")
def export_pdf_report(req: PdfReportRequest):
    """Generates a downloadable multi-page PDF report from actual analysis, evidence, and management data."""
    analysis = _resolve_reused_analysis(req.analysis_result, req.drug_name, req.food_name)
    ev = req.evidence_result
    if ev is None:
        ev = evidence_service.search_evidence(
            str(analysis.get("drug") or ""),
            str(analysis.get("food") or ""),
            drug_provenance=analysis.get("drug_provenance"),
            food_provenance=analysis.get("food_provenance"),
        )
    mgmt = req.management_result
    if mgmt is None:
        mgmt = management_service.build_management_plan(analysis, evidence_result=ev)

    pdf_bytes = pdf_service.build_pdf_bytes(analysis, evidence_result=ev, management_result=mgmt)
    safe_drug = re.sub(r"[^A-Za-z0-9._-]+", "_", str(analysis.get("drug") or "drug")).strip("_")
    safe_food = re.sub(r"[^A-Za-z0-9._-]+", "_", str(analysis.get("food") or "food")).strip("_")
    filename = f"DFI_Report_{safe_drug}_{safe_food}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
