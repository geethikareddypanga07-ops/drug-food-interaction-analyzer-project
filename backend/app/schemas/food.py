from pydantic import BaseModel
from typing import Optional


class FoodSearchItem(BaseModel):
    name: str
    kind: str = "compound"  # whole_food | compound
    compound: Optional[str] = None
    constituent_count: Optional[int] = None
    molecular_formula: Optional[str] = None
    molecular_weight: Optional[float] = None
    pubchem_cid: Optional[int] = None
    chemical_class: Optional[str] = None
    smiles: Optional[str] = None
    data_source: Optional[str] = None
    source_id: Optional[str] = None
    description: Optional[str] = None


class FoodOut(BaseModel):
    id: int
    name: str
    scientific_name: Optional[str] = None
    category: Optional[str] = None
    foodb_id: Optional[str] = None
    description: Optional[str] = None

    class Config:
        from_attributes = True
