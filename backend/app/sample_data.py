"""Fictional demo data: hospitals in Pune and two policy wordings rendered to PDF.
None of these hospitals, insurers or plans exist. Prices are illustrative."""

from __future__ import annotations

import textwrap

import pymupdf

INSURERS = [
    "Suraksha General Insurance Co. Ltd.",
    "Arogya Shield Health Insurance Ltd.",
    "Navjeevan Health Insurance Co. Ltd.",
]

BASE = {  # procedure -> (package INR, share subject to proration, stay days, specialty)
    "knee_replacement": (220000, 0.38, 5, "orthopaedics"),
    "hip_replacement": (260000, 0.38, 5, "orthopaedics"),
    "fracture_fixation": (120000, 0.40, 4, "orthopaedics"),
    "cataract": (45000, 0.20, 1, "ophthalmology"),
    "hernia_repair": (85000, 0.45, 3, "general_surgery"),
    "appendectomy": (95000, 0.45, 3, "general_surgery"),
    "cholecystectomy": (110000, 0.45, 3, "general_surgery"),
    "bariatric_surgery": (300000, 0.40, 4, "general_surgery"),
    "angioplasty": (260000, 0.30, 3, "cardiology"),
    "cabg": (380000, 0.35, 7, "cardiology"),
    "c_section": (90000, 0.50, 4, "obstetrics"),
    "tonsillectomy": (50000, 0.45, 2, "ent"),
    "cosmetic_surgery": (150000, 0.40, 2, "plastic_surgery"),
}

# id, name, area, lat, lon, nabh, beds, rating, tier, rooms(general,twin,private), specialties{spec: volume}, networks
_H = [
    (
        "H01",
        "Riverside Multispeciality Hospital",
        "Kothrud",
        18.5049,
        73.8121,
        True,
        320,
        4.4,
        1.00,
        (2200, 4500, 7500),
        {"orthopaedics": 0.72, "general_surgery": 0.65, "cardiology": 0.55, "ophthalmology": 0.4, "ent": 0.4},
        [0, 2],
    ),
    (
        "H02",
        "Greenleaf Orthopaedic Centre",
        "Baner",
        18.5622,
        73.7891,
        True,
        140,
        4.6,
        1.15,
        (3000, 6000, 9000),
        {"orthopaedics": 0.92},
        [0, 1],
    ),
    (
        "H03",
        "Lotus General Hospital",
        "Camp",
        18.5161,
        73.8790,
        True,
        210,
        4.1,
        0.92,
        (2000, 4000, 6500),
        {"orthopaedics": 0.55, "general_surgery": 0.7, "obstetrics": 0.6, "ent": 0.5},
        [1],
    ),
    (
        "H04",
        "Sunrise Hospital",
        "Hadapsar",
        18.5052,
        73.9302,
        False,
        120,
        3.9,
        0.85,
        (1800, 3500, 5500),
        {"orthopaedics": 0.35, "general_surgery": 0.5, "obstetrics": 0.55},
        [0, 1, 2],
    ),
    (
        "H05",
        "Sahyadri Heart & Vascular Institute",
        "Deccan",
        18.5183,
        73.8402,
        True,
        260,
        4.5,
        1.25,
        (2800, 5500, 9500),
        {"cardiology": 0.95, "general_surgery": 0.3},
        [0, 1, 2],
    ),
    (
        "H06",
        "Nayan Eye Care Hospital",
        "Shivajinagar",
        18.5301,
        73.8502,
        True,
        45,
        4.7,
        0.95,
        (1500, 3000, 4500),
        {"ophthalmology": 0.9},
        [0, 1],
    ),
    (
        "H07",
        "Indrayani Community Hospital",
        "Pimpri",
        18.6275,
        73.8023,
        False,
        90,
        3.8,
        0.75,
        (1200, 2500, 4000),
        {"general_surgery": 0.45, "obstetrics": 0.6, "orthopaedics": 0.3, "ent": 0.35},
        [1, 2],
    ),
    (
        "H08",
        "Westbridge Super Speciality Hospital",
        "Wakad",
        18.5998,
        73.7612,
        True,
        380,
        4.3,
        1.20,
        (3200, 6200, 11000),
        {"orthopaedics": 0.7, "cardiology": 0.75, "general_surgery": 0.7, "plastic_surgery": 0.6, "obstetrics": 0.5},
        [0],
    ),
    (
        "H09",
        "Kalyani Women & Child Hospital",
        "Aundh",
        18.5602,
        73.8104,
        True,
        110,
        4.5,
        1.05,
        (2400, 4800, 7800),
        {"obstetrics": 0.9, "general_surgery": 0.3},
        [0, 1, 2],
    ),
    (
        "H10",
        "Eastside Care Hospital",
        "Kharadi",
        18.5498,
        73.9399,
        True,
        180,
        4.2,
        1.00,
        (2500, 4800, 8000),
        {"general_surgery": 0.6, "orthopaedics": 0.5, "ent": 0.45, "obstetrics": 0.4},
        [2],
    ),
    (
        "H11",
        "Mulberry Hospital",
        "Viman Nagar",
        18.5701,
        73.9118,
        True,
        230,
        4.4,
        1.18,
        (3000, 5800, 9800),
        {"orthopaedics": 0.6, "cardiology": 0.6, "general_surgery": 0.75, "plastic_surgery": 0.5},
        [0, 1],
    ),
    (
        "H12",
        "Parvati Charitable Hospital",
        "Swargate",
        18.5003,
        73.8611,
        False,
        150,
        3.9,
        0.70,
        (1000, 2200, 3800),
        {"general_surgery": 0.55, "orthopaedics": 0.45, "ophthalmology": 0.5, "obstetrics": 0.5, "ent": 0.4},
        [0, 1, 2],
    ),
    (
        "H13",
        "Hinjewadi Lifeline Hospital",
        "Hinjewadi",
        18.5899,
        73.7421,
        True,
        130,
        4.0,
        0.95,
        (2200, 4200, 7000),
        {"orthopaedics": 0.45, "general_surgery": 0.55, "ent": 0.3},
        [1],
    ),
    (
        "H14",
        "Katraj Valley Hospital",
        "Katraj",
        18.4560,
        73.8650,
        False,
        100,
        3.7,
        0.78,
        (1200, 2600, 4200),
        {"general_surgery": 0.4, "orthopaedics": 0.4, "obstetrics": 0.45},
        [0, 2],
    ),
]


def hospitals() -> list[dict]:
    out = []
    for hid, name, area, lat, lon, nabh, beds, rating, tier, rooms, specs, nets in _H:
        pk = {}
        for proc, (price, share, days, spec) in BASE.items():
            if spec in specs:
                adj = tier * (1.0 + 0.08 * (specs[spec] - 0.5))  # busier departments charge a little more
                pk[proc] = {"package": int(round(price * adj / 500) * 500), "share": share, "days": days}
        out.append(
            {
                "id": hid,
                "name": name,
                "area": area,
                "city": "Pune",
                "lat": lat,
                "lon": lon,
                "nabh": nabh,
                "beds": beds,
                "rating": rating,
                "phone": f"020-4{int(hid[1:]):03d}-{1000 + 37 * int(hid[1:])}",
                "specialties": specs,
                "rooms": dict(zip(("general", "twin", "private"), rooms, strict=True)),
                "packages": pk,
                "networks": [INSURERS[i] for i in nets],
            }
        )
    return out


POLICY_A = """SURAKSHA FAMILY HEALTH PLUS
Policy Wording (sample document for demonstration only)

Policy Schedule
Insurer: Suraksha General Insurance Co. Ltd.
Plan Name: Suraksha Family Health Plus
Policy Commencement Date: 15/03/2023
Policy Type: Family Floater

C-01 Preamble
This Policy is a contract between the Insurer and the Policyholder. The Insurer will cover the Insured Persons for medical expenses incurred during hospitalisation, subject to the terms, conditions, limits and exclusions of this Policy and the Policy Schedule.

C-02 Definitions
Hospital means an institution registered with the local authorities for in-patient care with qualified nursing staff and at least 10 in-patient beds. Network Provider means a hospital enlisted by the Insurer or its TPA to provide medical services to an Insured Person on payment by a cashless facility. Non-Network Provider means any hospital that is not part of the network.

C-03 Sum Insured
The Sum Insured for the Policy Period is INR 5,00,000 on a floater basis for all Insured Persons named in the Schedule. Claims paid reduce the Sum Insured available for the rest of the Policy Period.

C-05 In-patient hospitalisation
The Insurer will pay for medical expenses for in-patient care of at least 24 consecutive hours, including room charges, nursing, surgeon and anaesthetist fees, operation theatre charges, medicines, implants and diagnostics, when the admission is medically necessary.

C-07 Pre and post hospitalisation
Medical expenses incurred up to 30 days before admission and up to 60 days after discharge are payable, provided they relate to the same condition for which the hospitalisation claim is admitted.

C-09 Day care procedures
Day care procedures that need less than 24 hours of hospitalisation because of technological advancement, such as cataract surgery and lithotripsy, are payable as listed in Annexure I.

C-11 Room rent and ICU charges
Room rent is payable up to 1% of the Sum Insured per day and ICU charges up to 2% of the Sum Insured per day. If the Insured Person occupies a room with a higher rent, all Associated Medical Expenses shall be payable in the proportion that the admissible room rent bears to the actual room rent. Proportionate deduction does not apply to medicines, implants and consumables.

C-14 Co-payment
A co-payment of 10% of each admissible claim shall apply where the Insured Person is above 60 years of age at the time of admission. The co-payment applies after all other limits and deductions.

C-19 Initial waiting period
Expenses for any illness contracted within 30 days from the first policy commencement date are excluded, except claims arising due to an accident.

C-21 Specific waiting periods
The following procedures shall be covered after 24 months of continuous coverage: joint replacement surgery unless due to accident, cataract, hernia of all types, gall bladder stones, tonsillectomy. Bariatric surgery shall be covered after 48 months of continuous coverage.

C-22 Pre-existing diseases
Expenses related to pre-existing diseases declared in the proposal shall be covered after 36 months of continuous coverage from the first policy commencement date.

C-27 Sub-limits
Total knee replacement: up to INR 1,50,000 per knee per policy period, inclusive of implants. Cataract surgery: up to INR 40,000 per eye.

C-31 Cashless facility
Cashless facility is available only at Network Providers. At non-network hospitals, claims shall be settled on a reimbursement basis after submission of documents within 30 days of discharge.

C-33 Reimbursement claims
For treatment at a non-network hospital, the Insured Person shall pay the hospital and submit the claim form, original bills, discharge summary and investigation reports to the Insurer.

C-36 Claim settlement
The Insurer shall settle or reject a claim within 30 days of receiving the last necessary document. Interest is payable for any delay beyond this period.

C-40 Permanent exclusions
The Insurer shall not be liable for the following. (i) Treatment for alcoholism or drug abuse. (ii) Expenses for cosmetic or plastic surgery or any treatment to change appearance unless for reconstruction following an accident, burn or cancer. (iii) Experimental or unproven treatment. (iv) Expenses for spectacles, contact lenses and hearing aids. (v) Treatment taken outside India. (vi) Injury from participation in hazardous sports.

C-44 Grievance redressal
An Insured Person may write to the grievance cell of the Insurer. If the matter is not resolved within 15 days, the Insured Person may approach the Insurance Ombudsman.
"""

POLICY_B = """AROGYA SHIELD SILVER
Policy Wording (sample document for demonstration only)

Policy Details
Insurer: Arogya Shield Health Insurance Ltd.
Plan Name: Arogya Shield Silver
Policy Start Date: 10/06/2026
Policy Type: Individual

1 Scope of cover
The Company will indemnify reasonable and customary medical expenses incurred for in-patient hospitalisation of the Insured Person during the Policy Period, subject to the terms below.

2 Sum insured
The Sum Insured is INR 3,00,000 per Policy Year for the Insured Person.

3 Accommodation charges
Room rent is payable up to INR 3,000 per day. Where the Insured Person chooses a room above this limit, associated medical expenses are reduced in the same proportion, except medicines and implants.

4 Deductible
A deductible of INR 10,000 applies to each claim. The Company pays admissible expenses above this amount.

5 Co-pay
Each admissible claim is subject to a co-payment of 20% payable by the Insured Person.

6 Initial waiting period
No claim is payable for illness that starts within the first 30 days of the policy, except for accidents.

7 Specific waiting periods
Cataract, hernia and joint replacement are covered after 24 months of continuous coverage.

8 Pre-existing diseases
Pre-existing diseases declared at proposal are covered after 24 months of continuous coverage.

9 Sub-limits
Cataract: up to INR 30,000 per eye.

10 Cashless facility
Cashless treatment is available at Network Providers of the Company. Treatment elsewhere is reimbursed on submission of documents.

11 Exclusions
The Company will not pay for (a) cosmetic or aesthetic treatment; (b) bariatric surgery or treatment for obesity; (c) dental treatment unless needed after an accident; (d) self-inflicted injury.
"""


def make_pdf(text: str) -> bytes:
    doc = pymupdf.open()
    lines: list[tuple[str, bool]] = []
    for para in text.strip().split("\n"):
        if not para.strip():
            lines.append(("", False))
            continue
        heading = len(para) < 70 and not para.rstrip().endswith(".")
        for i, ln in enumerate(textwrap.wrap(para, 92) or [""]):
            lines.append((ln, heading and i == 0))
    per_page, y0 = 52, 60
    for start in range(0, len(lines), per_page):
        page = doc.new_page(width=595, height=842)
        y = y0
        for ln, bold in lines[start : start + per_page]:
            page.insert_text((56, y), ln, fontname="hebo" if bold else "helv", fontsize=10)
            y += 14
        page.insert_text((270, 815), f"Page {page.number + 1}", fontname="helv", fontsize=8)
    data = doc.tobytes()
    doc.close()
    return data
