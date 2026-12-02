"""Runs the decision core on the sample scenario and writes web/scenario.js
for the prototype UI. All hospitals, insurer and policy values are fictional
sample data."""
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

from core.decision import Coverage, Hospital, Requirement, rank, check_eligibility, verdict

CLAUSES = {"initial": "C-19", "specific": "C-21", "ped": "C-22", "exclusion": "C-40", "network": "C-31", "si": "C-03"}
CLAUSE_TEXT = {
    "C-03": ("Sum insured", 4, "The Sum Insured for the Policy Period is INR 5,00,000 on a floater basis for all Insured Persons..."),
    "C-11": ("Room rent and ICU charges", 9, "Room rent is payable up to 1% of the Sum Insured per day and ICU charges up to 2% of the Sum Insured per day. If the Insured Person occupies a room with a higher rent, all Associated Medical Expenses shall be payable in the proportion that the admissible room rent bears to the actual room rent..."),
    "C-14": ("Co-payment", 10, "A co-payment of 10% of each admissible claim shall apply where the Insured Person is above 60 years of age at the time of admission..."),
    "C-19": ("Initial waiting period", 13, "Expenses for any illness contracted within 30 days from the first policy commencement date are excluded, except claims arising due to an accident..."),
    "C-21": ("Specific waiting periods", 13, "The following procedures shall be covered after 24 months of continuous coverage: joint replacement surgery unless due to accident, cataract, hernia ..."),
    "C-22": ("Pre-existing diseases", 13, "Expenses related to pre-existing diseases declared in the proposal shall be covered after 36 months of continuous coverage..."),
    "C-27": ("Sub-limits", 15, "Total knee replacement: up to INR 1,50,000 per knee per policy period, inclusive of implants..."),
    "C-31": ("Cashless facility", 17, "Cashless facility is available only at Network Providers. At non-network hospitals, claims shall be settled on a reimbursement basis..."),
    "C-40": ("Permanent exclusions (Excl08)", 21, "Expenses for cosmetic or plastic surgery or any treatment to change appearance unless for reconstruction following an accident..."),
}

cov = Coverage(sum_insured=500000, room_rent_pct=0.01, copay_pct=0.10, copay_min_age=60,
               specific_waits={"knee_replacement": 24, "cataract": 24}, exclusions=["cosmetic_surgery"],
               sub_limits={"knee_replacement": 150000}, network=["H1", "H2", "H4"], policy_start=date(2023, 3, 15),
               clauses=CLAUSES)
req = Requirement("knee_replacement", date(2027, 1, 18), age=63, declared_ped=["diabetes"], budget=100000)
hospitals = [
    Hospital("H1", "Riverside Multispeciality Hospital, Kothrud", 210000, 0.38, 4500, 5, 4.2, True, 0.72),
    Hospital("H2", "Greenleaf Orthopaedic Centre, Baner", 245000, 0.42, 6000, 5, 9.8, True, 0.90),
    Hospital("H3", "Lotus General Hospital, Camp", 195000, 0.40, 4000, 5, 6.1, True, 0.55),
    Hospital("H4", "Sunrise Hospital, Hadapsar", 185000, 0.36, 3500, 5, 12.5, False, 0.35),
]
rows = rank(req, cov, hospitals)
out = {
    "coverage": {"sum_insured": cov.sum_insured, "room_limit": cov.room_limit, "copay": cov.copay_pct,
                 "policy_start": cov.policy_start.isoformat()},
    "clauses": {k: {"title": t, "page": p, "text": x} for k, (t, p, x) in CLAUSE_TEXT.items()},
    "results": [{
        "rank": r["rank"], "id": r["hospital"].id, "name": r["hospital"].name, "verdict": r["verdict"],
        "distance": r["hospital"].distance_km, "nabh": r["hospital"].nabh, "room_rent": r["hospital"].room_rent,
        "score": round(r["score"], 4), "base": round(r["base"], 4),
        "contrib": {k: round(v, 4) for k, v in r["contrib"].items()},
        "cost": {k: round(v, 2) if isinstance(v, float) else v for k, v in asdict(r["cost"]).items()},
        "rules": [{"rule": x.rule, "passed": x.passed, "reason": x.reason, "clause": x.clause_id} for x in r["rules"]],
    } for r in rows],
}
Path(__file__).resolve().parent.parent.joinpath("web", "scenario.js").write_text("window.SCENARIO = " + json.dumps(out, indent=1) + ";\n")
for r in out["results"]:
    print(r["rank"], r["name"], r["verdict"], "OOP", r["cost"]["oop"], "score", r["score"])
