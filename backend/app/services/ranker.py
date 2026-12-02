"""M5: learning-to-rank with LightGBM LambdaRank and TreeSHAP contributions.

Training data. Until real outcome labels exist, the ranker learns from
synthetic query groups: random requirements over the hospital feature space,
labelled 0-3 by a noisy version of the documented utility (Eq. 7.8). User
feedback ("helpful" / "not helpful") is appended as real labels and the admin
can retrain. All of this is stated in the API's /admin/ranker response so the
source of the model is never hidden.

Explanations. LightGBM's pred_contrib returns exact TreeSHAP values per
feature plus a base value; score = base + sum(contributions)."""

from __future__ import annotations

import json
import logging
import threading
from datetime import UTC, datetime

import numpy as np

from app.config import get_settings
from app.engine.decision import WEIGHTS

log = logging.getLogger(__name__)
FEATURES = ["cashless", "affordability", "proximity", "nabh", "volume", "rating"]
UTILITY_W = {**WEIGHTS, "rating": 0.0}
_lock = threading.Lock()


def _synthetic(n_groups: int = 600, seed: int = 7):
    rng = np.random.default_rng(seed)
    X, y, groups = [], [], []
    for _ in range(n_groups):
        m = int(rng.integers(3, 9))
        g = np.column_stack(
            [
                rng.random(m) < 0.65,  # cashless
                np.clip(rng.beta(2.2, 1.6, m), 0, 1),  # affordability
                np.clip(rng.beta(2, 1.5, m), 0, 1),  # proximity
                rng.random(m) < 0.7,  # nabh
                np.clip(rng.beta(2, 2, m), 0, 1),  # volume
                np.clip((rng.normal(4.1, 0.35, m) - 3) / 2, 0, 1),  # rating, scaled
            ]
        ).astype(float)
        u = g @ np.array([UTILITY_W[f] for f in FEATURES]) + 0.04 * g[:, 5] + rng.normal(0, 0.03, m)
        # graded relevance from within-group order (top -> 3)
        order = np.argsort(-u)
        lab = np.zeros(m, dtype=int)
        for r, i in enumerate(order):
            lab[i] = 3 if r == 0 else 2 if r < 3 else 1 if r < m * 0.7 else 0
        X.append(g)
        y.append(lab)
        groups.append(m)
    return np.vstack(X), np.concatenate(y), groups


class Ranker:
    def __init__(self):
        self.booster = None
        self.meta: dict = {}
        self.kind = "linear"
        self.path = get_settings().model_dir / "ranker.txt"
        self.meta_path = get_settings().model_dir / "ranker.json"

    def load_or_train(self):
        try:
            import lightgbm as lgb
        except Exception as e:  # libomp missing etc.
            log.warning("LightGBM unavailable (%s): using linear utility ranker", e)
            self.kind, self.meta = "linear", {"reason": str(e)}
            return
        if self.path.exists():
            self.booster = lgb.Booster(model_file=str(self.path))
            self.meta = json.loads(self.meta_path.read_text()) if self.meta_path.exists() else {}
            self.kind = "lightgbm"
            return
        self.train([])

    def train(self, feedback_rows: list[tuple[list[float], int, int]]):
        """feedback_rows: (features, label, group_id)."""
        import lightgbm as lgb

        with _lock:
            X, y, groups = _synthetic()
            n_fb = 0
            if feedback_rows:
                by_g: dict[int, list] = {}
                for f, lab, g in feedback_rows:
                    by_g.setdefault(g, []).append((f, lab))
                for rows in by_g.values():
                    if len(rows) < 2:
                        continue
                    X = np.vstack([X, np.array([r[0] for r in rows])])
                    y = np.concatenate([y, np.array([r[1] for r in rows])])
                    groups.append(len(rows))
                    n_fb += len(rows)
            # hold out the last 15% of groups for nDCG@3
            cut = int(len(groups) * 0.85)
            idx = int(sum(groups[:cut]))
            dtrain = lgb.Dataset(X[:idx], y[:idx], group=groups[:cut], feature_name=FEATURES)
            dvalid = lgb.Dataset(X[idx:], y[idx:], group=groups[cut:], reference=dtrain)
            params = {
                "objective": "lambdarank",
                "metric": "ndcg",
                "ndcg_eval_at": [3],
                "learning_rate": 0.05,
                "num_leaves": 15,
                "min_data_in_leaf": 20,
                "verbosity": -1,
                "seed": 7,
                "label_gain": [0, 1, 3, 7],
            }
            ev: dict = {}
            booster = lgb.train(
                params,
                dtrain,
                num_boost_round=300,
                valid_sets=[dvalid],
                valid_names=["valid"],
                callbacks=[lgb.early_stopping(30, verbose=False), lgb.record_evaluation(ev)],
            )
            ndcg = (
                ev["valid"]["ndcg@3"][booster.best_iteration - 1]
                if booster.best_iteration
                else ev["valid"]["ndcg@3"][-1]
            )
            booster.save_model(str(self.path))
            self.booster, self.kind = booster, "lightgbm"
            self.meta = {
                "trained_at": datetime.now(UTC).isoformat(),
                "groups": len(groups),
                "rows": int(len(y)),
                "feedback_rows": n_fb,
                "best_iteration": booster.best_iteration,
                "valid_ndcg_at_3": round(float(ndcg), 4),
                "label_source": "synthetic utility-derived labels + user feedback",
                "features": FEATURES,
            }
            self.meta_path.write_text(json.dumps(self.meta, indent=2))
            return self.meta

    def score(self, X: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
        """Returns scores, per-feature contributions (n x f), base value."""
        if self.kind == "lightgbm" and self.booster is not None:
            contrib = self.booster.predict(X, pred_contrib=True)
            phi, base = contrib[:, :-1], float(contrib[0, -1])
            return phi.sum(axis=1) + base, phi, base
        w = np.array([UTILITY_W[f] for f in FEATURES])
        mean = X.mean(axis=0)
        phi = (X - mean) * w
        base = float(mean @ w)
        return phi.sum(axis=1) + base, phi, base

    def importance(self) -> dict[str, float]:
        if self.kind != "lightgbm":
            return {f: UTILITY_W[f] for f in FEATURES}
        g = self.booster.feature_importance("gain")
        tot = float(g.sum()) or 1.0
        return {f: round(float(v) / tot, 4) for f, v in zip(FEATURES, g, strict=True)}


ranker = Ranker()
