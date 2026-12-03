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
    ("Claims Officer", "claims@navigator.local", "insurer", "SEED_INSURER_PASSWORD", "Insurer@12345", None),
]
# Organisation of each demo account: the hospital desk works at Riverside, the
# claims officer at Suraksha (the patient's main insurer).
DEMO_ORG = {
    "staff@navigator.local": {"hospital_id": "H01"},
    "claims@navigator.local": {"insurer": "Suraksha General Insurance Co. Ltd."},
}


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


def _demo_user(name: str, email: str, role: str, password: str, age: int | None) -> User:
    return User(
        name=name,
        email=email,
        role=role,
        password_hash=hash_password(password),
        age=age,
        city="Pune",
        **DEMO_ORG.get(email, {}),
    )


def add_missing_demo_users() -> None:
    """Databases seeded by an earlier version lack newer demo accounts (e.g. the claims officer)."""
    with SessionLocal() as db:
        existing = set(db.scalars(select(User.email)))
        added = False
        for name, email, role, env, default, age in DEMO_USERS:
            if email not in existing:
                try:
                    password = seed_password(env, default)
                except RuntimeError as e:  # outside development without a password set: skip, do not block start-up
                    log.warning("Demo account %s not added: %s", email, e)
                    continue
                db.add(_demo_user(name, email, role, password, age))
                added = True
            else:
                u = db.scalar(select(User).where(User.email == email))
                for k, v in DEMO_ORG.get(email, {}).items():
                    if getattr(u, k) is None:
                        setattr(u, k, v)
                        added = True
        if added:
            db.commit()


def seed_if_empty() -> None:
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(User)):
            add_missing_demo_users()
            return
        log.info("Seeding demo data")
        passwords = {env: seed_password(env, default) for _, _, _, env, default, _ in DEMO_USERS}
        users = {}
        for name, email, role, env, _default, age in DEMO_USERS:
            u = _demo_user(name, email, role, passwords[env], age)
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
