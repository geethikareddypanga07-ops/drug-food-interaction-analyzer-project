from fastapi import APIRouter, Query, HTTPException
from typing import Any, Dict, List, Optional
from app.services.molecular_service import AmbiguousCompoundError, molecular_service
from app.schemas.drug import DrugSearchItem

router = APIRouter(prefix="/drugs", tags=["Drugs"])


@router.get("/search", response_model=List[DrugSearchItem])
def search_drugs(
    q: Optional[str] = Query(None, description="Search term for drug"),
    limit: int = Query(50, ge=1, le=200),
):
    """Searches the expanded DrugCentral + curated drug catalog."""
    return [DrugSearchItem(**item) for item in molecular_service.search_drugs(q or "", limit=limit)]


@router.get("/suggestions", response_model=List[str])
def drug_suggestions(q: str = Query("", min_length=1)):
    """Autocomplete suggestions for pharmaceutical medications."""
    return [item["name"] for item in molecular_service.autocomplete_drugs(q, limit=12)]


@router.get("/autocomplete")
def drug_autocomplete(q: str = Query("", min_length=1)) -> List[Dict[str, Any]]:
    """Structured drug autocomplete items with data source and identifier provenance."""
    return molecular_service.autocomplete_drugs(q, limit=12)


@router.get("/{name}")
def get_drug_details(name: str):
    """Retrieves full molecular and provenance profile of a drug."""
    try:
        smiles, meta = molecular_service.resolve_drug(name)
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
        raise HTTPException(status_code=404, detail=str(exc))
    result = dict(meta)
    result["properties"] = molecular_service.compute_descriptors(smiles)
    return result
