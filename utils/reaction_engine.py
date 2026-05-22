from __future__ import annotations

from utils.database import find_reaction_by_reactants, normalize_species_text


def simulate_reaction(reactants: str) -> dict:
    clean_reactants = normalize_species_text(reactants)
    match = find_reaction_by_reactants(clean_reactants)

    if not match:
        return {
            "found": False,
            "reactants": clean_reactants,
            "message": "No matching reaction found. Add it from the custom reaction page.",
        }

    return {
        "found": True,
        "id": match["id"],
        "class_level": match["class_level"],
        "reactants": match["reactants"],
        "products": match["products"],
        "balanced_equation": match["balanced_equation"],
        "reaction_type": match["reaction_type"],
        "energy_type": match["energy_type"],
        "description": match["description"],
        "created_by": match["created_by"],
        "created_at": match["created_at"],
    }
