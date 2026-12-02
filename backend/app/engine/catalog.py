"""Procedure catalogue: canonical ids, display labels, specialty and the words
policy documents use for them (used by the rule extractor and the UI)."""

from __future__ import annotations

PROCEDURES: dict[str, dict] = {
    "knee_replacement": {
        "label": "Total knee replacement",
        "specialty": "orthopaedics",
        "keywords": ["knee replacement", "joint replacement", "arthroplasty"],
    },
    "hip_replacement": {
        "label": "Hip replacement",
        "specialty": "orthopaedics",
        "keywords": ["hip replacement", "joint replacement"],
    },
    "cataract": {"label": "Cataract surgery", "specialty": "ophthalmology", "keywords": ["cataract"]},
    "hernia_repair": {"label": "Hernia repair", "specialty": "general_surgery", "keywords": ["hernia"]},
    "appendectomy": {
        "label": "Appendectomy",
        "specialty": "general_surgery",
        "keywords": ["appendectomy", "appendicitis"],
    },
    "cholecystectomy": {
        "label": "Gall bladder removal",
        "specialty": "general_surgery",
        "keywords": ["cholecystectomy", "gall bladder", "gallbladder", "gall stone"],
    },
    "angioplasty": {
        "label": "Coronary angioplasty (PTCA)",
        "specialty": "cardiology",
        "keywords": ["angioplasty", "ptca", "coronary stent"],
    },
    "cabg": {"label": "Bypass surgery (CABG)", "specialty": "cardiology", "keywords": ["cabg", "bypass"]},
    "c_section": {
        "label": "Caesarean delivery",
        "specialty": "obstetrics",
        "keywords": ["caesarean", "c-section", "maternity"],
    },
    "fracture_fixation": {"label": "Fracture fixation", "specialty": "orthopaedics", "keywords": ["fracture", "orif"]},
    "tonsillectomy": {"label": "Tonsillectomy", "specialty": "ent", "keywords": ["tonsil"]},
    "cosmetic_surgery": {
        "label": "Cosmetic surgery",
        "specialty": "plastic_surgery",
        "keywords": ["cosmetic", "plastic surgery", "aesthetic"],
    },
    "bariatric_surgery": {
        "label": "Bariatric surgery",
        "specialty": "general_surgery",
        "keywords": ["bariatric", "obesity", "weight control"],
    },
}

ROOM_CATEGORIES = {"general": "General ward", "twin": "Twin sharing", "private": "Single private"}


def label(proc: str) -> str:
    return PROCEDURES.get(proc, {}).get("label", proc.replace("_", " ").title())
