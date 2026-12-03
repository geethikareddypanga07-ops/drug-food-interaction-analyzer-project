from fastapi import APIRouter, Query, HTTPException
from typing import Any, Dict, List, Optional
from app.services.molecular_service import AmbiguousCompoundError, molecular_service
from app.schemas.food import FoodSearchItem

router = APIRouter(prefix="/foods", tags=["Foods & Dietary Compounds"])


@router.get("/search", response_model=List[FoodSearchItem])
def search_foods(
    q: Optional[str] = Query(None, description="Search term for whole food or dietary compound"),
    kind: str = Query("all", description="Filter: all, whole_food, or compound"),
    limit: int = Query(50, ge=1, le=200),
):
    """Searches Phenol-Explorer whole foods and chemical constituents."""
    items = molecular_service.search_foods_and_constituents(q or "", limit=limit, kind=kind)
    return [FoodSearchItem(**item) for item in items]


@router.get("/suggestions", response_model=List[str])
def food_suggestions(q: str = Query("", min_length=1)):
    """Autocomplete suggestions for whole foods and bioactive compounds."""
    return [item["name"] for item in molecular_service.autocomplete_foods(q, limit=12)]


@router.get("/autocomplete")
def food_autocomplete(q: str = Query("", min_length=1)) -> List[Dict[str, Any]]:
    """Structured autocomplete distinguishing whole foods from individual chemical compounds."""
    return molecular_service.autocomplete_foods(q, limit=12)


@router.get("/{name}")
def get_food_details(name: str):
    """Retrieves full whole-food constituent list or chemical compound profile."""
    try:
        smiles, meta = molecular_service.resolve_food_or_constituent(name)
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
    if smiles:
        result["properties"] = molecular_service.compute_descriptors(smiles)
    return result
