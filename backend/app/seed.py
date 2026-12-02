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


def seed_password(env: str, default: str) -> str:
    """Demo password from the environment. Outside development the public default is refused."""
    pw = os.getenv(env)
    if get_settings().is_development:
        return pw or default
    if not pw or pw == default or len(pw) < 12:
        raise RuntimeError(
            f"APP_ENV={get_settings().app_env}: set {env} (12+ characters, not the demo default) "
            "before the first start, or the seeded account would use a public password."
        )
    return pw


def seed_if_empty() -> None:
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(User)):
            return
        log.info("Seeding demo data")
        passwords = {env: seed_password(env, default) for _, _, _, env, default, _ in DEMO_USERS}
        users = {}
        for name, email, role, env, _default, age in DEMO_USERS:
            u = User(
                name=name, email=email, role=role, password_hash=hash_password(passwords[env]), age=age, city="Pune"
            )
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
