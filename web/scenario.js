window.SCENARIO = {
 "coverage": {
  "sum_insured": 500000,
  "room_limit": 5000.0,
  "copay": 0.1,
  "policy_start": "2023-03-15"
 },
 "clauses": {
  "C-03": {
   "title": "Sum insured",
   "page": 4,
   "text": "The Sum Insured for the Policy Period is INR 5,00,000 on a floater basis for all Insured Persons..."
  },
  "C-11": {
   "title": "Room rent and ICU charges",
   "page": 9,
   "text": "Room rent is payable up to 1% of the Sum Insured per day and ICU charges up to 2% of the Sum Insured per day. If the Insured Person occupies a room with a higher rent, all Associated Medical Expenses shall be payable in the proportion that the admissible room rent bears to the actual room rent..."
  },
  "C-14": {
   "title": "Co-payment",
   "page": 10,
   "text": "A co-payment of 10% of each admissible claim shall apply where the Insured Person is above 60 years of age at the time of admission..."
  },
  "C-19": {
   "title": "Initial waiting period",
   "page": 13,
   "text": "Expenses for any illness contracted within 30 days from the first policy commencement date are excluded, except claims arising due to an accident..."
  },
  "C-21": {
   "title": "Specific waiting periods",
   "page": 13,
   "text": "The following procedures shall be covered after 24 months of continuous coverage: joint replacement surgery unless due to accident, cataract, hernia ..."
  },
  "C-22": {
   "title": "Pre-existing diseases",
   "page": 13,
   "text": "Expenses related to pre-existing diseases declared in the proposal shall be covered after 36 months of continuous coverage..."
  },
  "C-27": {
   "title": "Sub-limits",
   "page": 15,
   "text": "Total knee replacement: up to INR 1,50,000 per knee per policy period, inclusive of implants..."
  },
  "C-31": {
   "title": "Cashless facility",
   "page": 17,
   "text": "Cashless facility is available only at Network Providers. At non-network hospitals, claims shall be settled on a reimbursement basis..."
  },
  "C-40": {
   "title": "Permanent exclusions (Excl08)",
   "page": 21,
   "text": "Expenses for cosmetic or plastic surgery or any treatment to change appearance unless for reconstruction following an accident..."
  }
 },
 "results": [
  {
   "rank": 1,
   "id": "H1",
   "name": "Riverside Multispeciality Hospital, Kothrud",
   "verdict": "eligible, cashless",
   "distance": 4.2,
   "nabh": true,
   "room_rent": 4500,
   "score": 0.814,
   "base": 0.6727,
   "contrib": {
    "cashless": 0.075,
    "affordability": -0.0019,
    "proximity": 0.0296,
    "nabh": 0.025,
    "volume": 0.0135
   },
   "cost": {
    "bill": 210000,
    "after_proration": 210000.0,
    "after_sub_limit": 150000,
    "after_deductible": 150000,
    "claim": 135000.0,
    "oop": 75000.0,
    "proration_factor": 1.0,
    "copay_applied": 0.1
   },
   "rules": [
    {
     "rule": "initial_waiting_period",
     "passed": true,
     "reason": "1405 days since policy start (needs 30)",
     "clause": "C-19"
    },
    {
     "rule": "specific_waiting_period",
     "passed": true,
     "reason": "46 months completed of 24 required for knee_replacement",
     "clause": "C-21"
    },
    {
     "rule": "permanent_exclusion",
     "passed": true,
     "reason": "knee_replacement is not excluded",
     "clause": "C-40"
    },
    {
     "rule": "network_cashless",
     "passed": true,
     "reason": "network hospital: cashless",
     "clause": "C-31"
    },
    {
     "rule": "sum_insured_available",
     "passed": true,
     "reason": "INR 500,000 remaining",
     "clause": "C-03"
    }
   ]
  },
  {
   "rank": 2,
   "id": "H2",
   "name": "Greenleaf Orthopaedic Centre, Baner",
   "verdict": "eligible, cashless",
   "distance": 9.8,
   "nabh": true,
   "room_rent": 6000,
   "score": 0.7465,
   "base": 0.6727,
   "contrib": {
    "cashless": 0.075,
    "affordability": -0.0544,
    "proximity": -0.0124,
    "nabh": 0.025,
    "volume": 0.0405
   },
   "cost": {
    "bill": 245000,
    "after_proration": 227850.0,
    "after_sub_limit": 150000,
    "after_deductible": 150000,
    "claim": 135000.0,
    "oop": 110000.0,
    "proration_factor": 0.83,
    "copay_applied": 0.1
   },
   "rules": [
    {
     "rule": "initial_waiting_period",
     "passed": true,
     "reason": "1405 days since policy start (needs 30)",
     "clause": "C-19"
    },
    {
     "rule": "specific_waiting_period",
     "passed": true,
     "reason": "46 months completed of 24 required for knee_replacement",
     "clause": "C-21"
    },
    {
     "rule": "permanent_exclusion",
     "passed": true,
     "reason": "knee_replacement is not excluded",
     "clause": "C-40"
    },
    {
     "rule": "network_cashless",
     "passed": true,
     "reason": "network hospital: cashless",
     "clause": "C-31"
    },
    {
     "rule": "sum_insured_available",
     "passed": true,
     "reason": "INR 500,000 remaining",
     "clause": "C-03"
    }
   ]
  },
  {
   "rank": 3,
   "id": "H4",
   "name": "Sunrise Hospital, Hadapsar",
   "verdict": "eligible, cashless",
   "distance": 12.5,
   "nabh": false,
   "room_rent": 3500,
   "score": 0.6337,
   "base": 0.6727,
   "contrib": {
    "cashless": 0.075,
    "affordability": 0.0356,
    "proximity": -0.0326,
    "nabh": -0.075,
    "volume": -0.042
   },
   "cost": {
    "bill": 185000,
    "after_proration": 185000.0,
    "after_sub_limit": 150000,
    "after_deductible": 150000,
    "claim": 135000.0,
    "oop": 50000.0,
    "proration_factor": 1.0,
    "copay_applied": 0.1
   },
   "rules": [
    {
     "rule": "initial_waiting_period",
     "passed": true,
     "reason": "1405 days since policy start (needs 30)",
     "clause": "C-19"
    },
    {
     "rule": "specific_waiting_period",
     "passed": true,
     "reason": "46 months completed of 24 required for knee_replacement",
     "clause": "C-21"
    },
    {
     "rule": "permanent_exclusion",
     "passed": true,
     "reason": "knee_replacement is not excluded",
     "clause": "C-40"
    },
    {
     "rule": "network_cashless",
     "passed": true,
     "reason": "network hospital: cashless",
     "clause": "C-31"
    },
    {
     "rule": "sum_insured_available",
     "passed": true,
     "reason": "INR 500,000 remaining",
     "clause": "C-03"
    }
   ]
  },
  {
   "rank": 4,
   "id": "H3",
   "name": "Lotus General Hospital, Camp",
   "verdict": "eligible, reimbursement only",
   "distance": 6.1,
   "nabh": true,
   "room_rent": 4000,
   "score": 0.4968,
   "base": 0.6727,
   "contrib": {
    "cashless": -0.225,
    "affordability": 0.0206,
    "proximity": 0.0154,
    "nabh": 0.025,
    "volume": -0.012
   },
   "cost": {
    "bill": 195000,
    "after_proration": 195000.0,
    "after_sub_limit": 150000,
    "after_deductible": 150000,
    "claim": 135000.0,
    "oop": 60000.0,
    "proration_factor": 1.0,
    "copay_applied": 0.1
   },
   "rules": [
    {
     "rule": "initial_waiting_period",
     "passed": true,
     "reason": "1405 days since policy start (needs 30)",
     "clause": "C-19"
    },
    {
     "rule": "specific_waiting_period",
     "passed": true,
     "reason": "46 months completed of 24 required for knee_replacement",
     "clause": "C-21"
    },
    {
     "rule": "permanent_exclusion",
     "passed": true,
     "reason": "knee_replacement is not excluded",
     "clause": "C-40"
    },
    {
     "rule": "network_cashless",
     "passed": false,
     "reason": "not in network: reimbursement only",
     "clause": "C-31"
    },
    {
     "rule": "sum_insured_available",
     "passed": true,
     "reason": "INR 500,000 remaining",
     "clause": "C-03"
    }
   ]
  }
 ]
};
