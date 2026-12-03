"""Hospital profile page: the directory record plus facts derived from it.

Facilities are derived with simple, documented rules from beds and specialties
(the demo hospitals are fictional, so nothing here is presented as a real
hospital's capability)."""

from __future__ import annotations

from app.engine.catalog import PROCEDURES, ROOM_CATEGORIES
from app.models import Hospital

SPECIALTY_LABEL = {
    "orthopaedics": "Orthopaedics and joint replacement",
    "general_surgery": "General and laparoscopic surgery",
    "cardiology": "Cardiology and cardiac surgery",
    "ophthalmology": "Ophthalmology",
    "obstetrics": "Obstetrics and gynaecology",
    "ent": "ENT",
    "plastic_surgery": "Plastic and reconstructive surgery",
}


def facilities(h: Hospital) -> list[dict]:
    specs = h.specialties or {}
    rules = [
        ("24x7 emergency and trauma", h.beds >= 100),
        ("Intensive care unit (ICU)", h.beds >= 100),
        ("Cardiac catheterisation lab", "cardiology" in specs),
        ("Modular operation theatres", h.beds >= 120 or len(specs) >= 3),
        ("Blood bank", h.beds >= 200),
        ("Neonatal ICU", "obstetrics" in specs and h.beds >= 150),
        ("In-house pharmacy", True),
        ("Diagnostics: lab, X-ray, ultrasound", True),
        ("CT and MRI imaging", h.beds >= 180),
        ("Physiotherapy and rehabilitation", "orthopaedics" in specs),
        ("Insurance (TPA) help desk", bool(h.networks)),
        ("Ambulance service", h.beds >= 100),
    ]
    return [{"name": n, "available": ok} for n, ok in rules]


def profile(h: Hospital) -> dict:
    specs = h.specialties or {}
    packages = []
    for pid, pk in sorted((h.packages or {}).items(), key=lambda kv: kv[1]["package"]):
        packages.append(
            {
                "procedure": pid,
                "label": PROCEDURES.get(pid, {}).get("label", pid),
                "package": pk["package"],
                "days": pk.get("days", 3),
            }
        )
    return {
        "id": h.id,
        "name": h.name,
        "area": h.area,
        "city": h.city,
        "address": f"{h.area}, {h.city}, Maharashtra",
        "lat": h.lat,
        "lon": h.lon,
        "phone": h.phone,
        "beds": h.beds,
        "icu_beds": round(h.beds * 0.1) if h.beds >= 100 else 0,
        "rating": h.rating,
        "nabh": h.nabh,
        "networks": h.networks or [],
        "departments": [
            {"id": s, "label": SPECIALTY_LABEL.get(s, s.replace("_", " ").capitalize()), "volume": v}
            for s, v in sorted(specs.items(), key=lambda kv: -kv[1])
        ],
        "rooms": [
            {"category": k, "label": ROOM_CATEGORIES.get(k, k), "rent": v}
            for k, v in sorted((h.rooms or {}).items(), key=lambda kv: kv[1])
        ],
        "packages": packages,
        "facilities": facilities(h),
    }
