# 0004: LightGBM LambdaRank on synthetic labels, with SHAP explanations

**Status:** accepted; to be revisited once real outcome data exists

**Context.** Ranking the eligible hospitals should balance cost, cashless access, distance, accreditation, volume
and rating. There are no real labels saying which hospital a patient should have chosen.

**Decision.** Train LambdaRank on synthetic query groups, labelled by a noisy version of the documented utility
(Eq. 7.8). When an admin retrains, add the real "was this helpful?" feedback. Explain each score with exact
TreeSHAP contributions. If LightGBM is unavailable, fall back to the transparent linear utility.

**Consequences.** The model mostly recovers the hand-set utility. Its held-out nDCG@3 measures how well it fits the
synthetic labels, **not** real-world quality, and must be reported that way. What carries over to real data is the
infrastructure: the features, SHAP explanations, and retraining with feedback.
