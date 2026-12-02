"""Seed demo users, hospitals and sample policies on first start.

Demo passwords come from environment variables (see .env.example); the
defaults are for local development only."""
from __future__ import annotations

import logging
import os

from sqlalchemy import func, select

from app.config import get_settings
from app.db import SessionLocal
from app.models import Hospital, Policy, User
from app.sample_data import POLICY_A, POLICY_B, hospitals, make_pdf
from app.security import hash_password
from app.services import policies as svc

log = logging.getLogger(__name__)

DEMO_USERS = [
    ("Admin", "admin@navigator.local", "admin", "SEED_ADMIN_PASSWORD", "Admin@12345", None),
    ("Hospital Desk", "staff@navigator.local", "staff", "SEED_STAFF_PASSWORD", "Staff@12345", None),
    ("Meera Kulkarni", "patient@navigator.local", "patient", "SEED_PATIENT_PASSWORD", "Patient@12345", 63),
]


def seed_if_empty() -> None:
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(User)):
            return
        log.info("Seeding demo data")
        users = {}
        for name, email, role, env, default, age in DEMO_USERS:
            u = User(name=name, email=email, role=role, password_hash=hash_password(os.getenv(env, default)),
                     age=age, city="Pune")
            db.add(u)
            users[role] = u
        for h in hospitals():
            db.add(Hospital(**h))
        db.commit()
        for text, fname in ((POLICY_A, "suraksha_family_health_plus.pdf"), (POLICY_B, "arogya_shield_silver.pdf")):
            data = make_pdf(text)
            p = Policy(owner_id=users["patient"].id, name=fname, filename=fname)
            db.add(p)
            db.commit()
            (get_settings().upload_dir / f"policy_{p.id}.pdf").write_bytes(data)
            svc.process(db, p, data)
