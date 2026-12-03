# Demo script: CareNavigator (P51)

A 10-minute live demo, then questions. Every number below comes from the app's seeded demo data. If you change
the data, re-check the numbers.

## 30 minutes before

- [ ] Laptop charging, notifications off (Windows: Focus assist), other apps closed.
- [ ] VS Code open on the project. Press **F5** and wait for the browser to open http://localhost:8000.
- [ ] Sign in once as the patient to warm the app up, then sign out.
- [ ] Browser zoom at **125%** (Ctrl and +) so the back row can read it. Close other browser tabs.
- [ ] Internet is needed only for the **map tiles** and the font. Everything else works offline. With no Wi-Fi,
      skip the Map tab.
- [ ] Keep these files open in VS Code tabs: `backend/app/engine/decision.py`, `backend/app/services/retrieval.py`,
      `backend/app/services/explain.py`.
- [ ] **Backup:** screenshots of each step below in a folder, in case the laptop or projector fails.

Click the **Sign in** button rather than pressing Enter after a demo-account button.

## The 10-minute flow

### 0. The problem (30 s, no clicks)

> "A patient with health insurance has to choose a hospital, but does not know what the policy will actually pay.
> Policies are long PDFs full of waiting periods, room-rent limits, sub-limits and co-payments. Our system reads
> the policy, decides what is covered with deterministic rules, estimates the out-of-pocket cost at each
> hospital, ranks the hospitals, and explains every decision with the exact clause behind it."

### 1. Sign in and roles: M1 (30 s)

Click **Use patient**, then **Sign in**.

> "There are three roles, patient, hospital staff and admin, with role-based access on every API route. Passwords
> are hashed with bcrypt, and the session is an httpOnly cookie, so page scripts cannot read it."

### 2. Policy understanding: M2 and M4 (2 min)

**My policies → Suraksha Family Health Plus.**

> "This PDF was read page by page (with OCR for scanned pages) and split into 18 clauses. The extractor turned it
> into structured coverage: sum insured ₹5,00,000, room rent 1% of sum insured per day, a 10% co-payment above age
> 60, a 24-month waiting period for knee replacement and a ₹1,50,000 knee sub-limit. Every field shows a confidence
> score and the clause it came from, and the user can correct it."

In **Ask your policy**, type: `is there a co-payment for senior citizens`

> "The policy never says 'senior citizen'; it says 'above 60 years'. Retrieval combines keyword search (BM25) with
> semantic search and fuses the two rankings with reciprocal rank fusion. Clause C-14, the co-payment clause, is
> ranked first by both."

### 3. Find care: M3 and M5 (2 min)

**Find care.** The defaults are the demo case: total knee replacement, age 63, Kothrud, twin sharing, Suraksha.
Click **Rank hospitals**.

> "11 hospitals are eligible, 7 of them cashless; 3 were filtered out because they don't do knee replacement.
> The top pick is Riverside Multispeciality Hospital, 0.5 km away and cashless: the patient pays about ₹89,000 of a
> ₹2,24,000 bill. The cheapest option is Parvati Charitable Hospital at ₹18,500, but it ranks third because the
> ranking balances cost against distance, cashless access, NABH accreditation, volume and rating."

Point at **#2 Greenleaf (Over budget)**:

> "Greenleaf's twin room is ₹6,000 a day against a ₹5,000 limit. Insurers then apply a *proportionate deduction*:
> they pay only 5,000/6,000, that is 83%, of every room-linked charge, not just the room. Most patients don't know
> this. Here the patient would pay ₹1,26,500."

### 4. Why this hospital? Explainability: M5 (2 min)

Click **Why this hospital?** on Riverside.

> "This is the explainability part of the project, which is shown in four ways:
> 1. **The explanation**: every claim cites a clause, for example C-31 for cashless and C-27 for the sub-limit.
>    Click a citation to see the clause text. A validator checks that every citation was in the retrieved evidence
>    and every rupee figure was computed by the estimator; otherwise the text is rejected.
> 2. **What you pay**: ₹2,24,000 bill, minus ₹74,000 above the ₹1,50,000 knee sub-limit, minus the 10%
>    co-payment of ₹15,000. The insurer pays ₹1,35,000 and the patient ₹89,000.
> 3. **Policy checks**: each rule (waiting periods, exclusions, network, sum insured) with its result and clause.
> 4. **Why it ranked here**: TreeSHAP contributions from the LightGBM ranker show how much each factor moved
>    the score (score = base value + sum of contributions)."

### 5. When the answer is "no": safety (1 min)

**Find care**, change the policy to **Arogya Shield Silver**, then **Rank hospitals**.

> "This policy started only 7 months before admission, and knee replacement has a 24-month waiting period (clause
> S-7), so nothing is covered, and the system says so with the reason and the clause. In the evaluation, the
> false-reassurance count, meaning cases where we said 'covered' when the truth was 'not covered', is zero."

Optional: **cosmetic surgery** on Suraksha is refused as a permanent exclusion (clause C-40).

### 6. Admin: M6 (1 min)

Sign out, then sign in as **admin** and open **Admin**.

> "The ranker is LightGBM LambdaRank, trained on 600 query groups. Its validation nDCG@3 is 0.95, but on *synthetic*
> labels, because no real outcome data exists yet; the console says so. Patient feedback is stored and used when an
> admin retrains it. Every API call is in the audit log, with user, path, status and duration."

### 7. Engineering quality (1 min, in VS Code and GitHub)

- **Testing sidebar** (beaker icon): run all backend tests and show the 82 green ticks.
- Run and Debug → **Evaluation report**: precision, recall, decision accuracy and the retrieval comparison.
- GitHub: the **Actions** tab (CI on every push: lint, tests, Docker build and smoke test), plus CodeQL
  scanning and `docs/adr` (design decision records).

## Numbers to remember

| What | Value |
|---|---|
| Demo case | Knee replacement, age 63, Kothrud, twin room, Suraksha policy |
| Eligible / cashless / filtered out | 11 / 7 / 3 |
| Top pick | Riverside: bill ₹2,24,000, insurer ₹1,35,000, patient ₹89,000 |
| Room-rent limit (Suraksha) | 1% of ₹5,00,000 = ₹5,000/day |
| Arogya refusal | 7 of 24 months completed (clause S-7) |
| Retrieval, hybrid + expansion | Recall@4 0.893, MRR 0.805 (BM25 only: 0.857, 0.791) |
| Decisions in evaluation | 648 cases on the sample policies, accuracy 1.0, false reassurance 0 |
| Ranker | LambdaRank, 6 features, 600 groups, nDCG@3 0.95 (synthetic labels) |
| Most important ranking feature | Cashless (0.49), then affordability (0.21) |
| Tests | 82 backend + 23 frontend |

## Likely questions

**Why not let an LLM decide coverage?**
Coverage decides real money, and an LLM can state a wrong number confidently. Decisions are deterministic rules in
`engine/decision.py`, so they are reproducible, testable and auditable. The LLM is optional: it can help extract
fields (checked against the clause text) and rephrase explanations (checked by the validator). See ADR 0001.

**What is reciprocal rank fusion?**
Each clause gets 1/(k + rank) from each ranking (BM25 and dense), with k = 60, and the scores are added. It needs
only ranks, not comparable scores, and rewards clauses that both methods rank well.

**Why hybrid retrieval rather than embeddings only?**
Policy text mixes exact terms ("co-payment", "Annexure I") that keyword search handles well with paraphrase that
needs semantic matching. In our ablation, hybrid + expansion gets Recall@4 0.893 against 0.857 for BM25 alone.
No vector database is used because each search covers one policy's few dozen clauses (ADR 0002).

**How do you stop hallucinated explanations?**
Without an API key, explanations come from grounded templates. With Claude, the text is accepted only if every
cited clause was in the retrieved evidence and every rupee figure matches the estimator; otherwise the template is
used. The failure counts are visible at `/api/admin/llm`.

**What does SHAP show?**
How much each feature (cashless, affordability, proximity, NABH, volume, rating) pushed this hospital's score above
or below the average, computed exactly for tree models (TreeSHAP).

**Your evaluation scores are 1.0. Isn't that suspicious?**
Yes, and we say so. The extractor was developed on these two sample policies, so they act as a regression test,
not a measure of real accuracy. The harness does catch errors (a test injects wrong gold values and checks they
are detected). The next step is annotating real public policy wordings.

**Why synthetic labels for ranking?**
No dataset records which hospital a patient *should* have chosen. The labels come from a documented utility
function with noise, so the model mostly learns that function. What carries over to real data is the pipeline:
features, SHAP explanations and retraining with feedback (ADR 0004).

**What about scanned PDFs?**
Pages without a text layer go through Tesseract OCR, and the policy page shows how many pages needed it.

**How is the cost calculated?**
Proportionate deduction for an over-limit room, then the procedure sub-limit, then the deductible, then the
co-payment, all capped by the remaining sum insured (report Eqs. 7.3–7.7, in `engine/decision.py`).

**Privacy and security?**
No real patient data is used. Passwords are hashed with bcrypt, sessions use httpOnly cookies with CSRF protection,
failed logins are throttled, every API call is audit-logged, and production refuses default secrets (ADR 0007).

**Limitations and future work?**
Real policy data and annotation, real hospital tariffs, outcome labels for the ranker, more rule types (zone-based
co-pay, restoration benefit), and instant session revocation.

## If something goes wrong

| Problem | Fix |
|---|---|
| Browser shows "can't connect" | The app isn't running: press F5 in VS Code and wait about 20 seconds. |
| Port 8000 already in use | An old copy is still running: stop it in VS Code (Shift+F5), or restart VS Code. |
| Map is grey | No internet: use the List view. |
| Sign-in does nothing | Click the **Sign in** button instead of pressing Enter. |
| Demo data looks wrong after experiments | Stop the app, delete `backend/navigator.db`, and start again; it re-seeds. |
| Laptop or projector fails | Use the backup screenshots. |
