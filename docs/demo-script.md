# Demo script: CareNavigator (P51)

A 12-minute live demo, then questions. Every number below comes from the app's seeded demo data. If you change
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

Turn on **Presenter notes** (top bar): every page then shows 3 to 5 talking points and the module (M1 to M6) behind it.
On the sign-in page, the four role tiles sign in with one click.

## The 10-minute flow

### 0. The problem (30 s, no clicks)

> "A patient with health insurance has to choose a hospital, but does not know what the policy will actually pay.
> Policies are long PDFs full of waiting periods, room-rent limits, sub-limits and co-payments. Our system reads
> the policy, decides what is covered with deterministic rules, estimates the out-of-pocket cost at each
> hospital, ranks the hospitals, and explains every decision with the exact clause behind it."

### 1. Landing page, sign in and roles: M1 (45 s)

Open http://localhost:8000/welcome and scroll once: the problem, how it works, who it is for. Click **Sign in**,
then the **Patient** tile.

> "There are four roles, each with its own home page and menu: patient, hospital insurance desk, insurer claims
> officer and admin. Access is checked on every API route, not just hidden in the UI. Passwords are hashed with
> bcrypt, and the session is an httpOnly cookie, so page scripts cannot read it."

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

Tick **Compare** on Riverside and Parvati, then press **Compare** in the bar at the bottom:

> "Side by side: what you pay, what the insurer pays, room against the limit, distance, rating. The best value in
> each row is highlighted. Parvati is cheapest, but Riverside is closer, NABH-accredited and cashless."

Point at **#2 Greenleaf (Over budget)**: its twin room is ₹6,000 a day against a ₹5,000 limit. Open its hospital
page (click the name): the tariff table flags the over-limit rooms against the patient's own policy.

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
>    the score (score = base value + sum of contributions).
> 5. **What if you choose a different room?**: the same estimator for every room type at this hospital."

For a procedure without a sub-limit (for example **hernia repair**, age 45, **single private** room), the room table
shows real savings: at Riverside the patient pays ₹12,900 in a private room and nothing in a twin room. An
over-limit room triggers a *proportionate deduction*, so the insurer pays only limit ÷ rent of every room-linked
charge. Most patients do not know this.

### 4b. Admission plan and cashless claim (2 min)

Close the drawer, click **Admission plan** on Riverside.

> "A printable plan: the estimate, the cashless steps with the IRDAI time limits, a document checklist and the
> clauses to quote at the billing desk."

Click **Start cashless claim**. The claim tracker opens (CL-2026-…, status *Intimated*).

Sign out, click the **Hospital desk** tile. Its home shows the claim under *Needs your action*. Open it, tick the
five required documents, **Send pre-authorisation**: the IRDAI one-hour clock starts.

Sign out, click **Claims officer**. Open the claim:

> "The claims assistant re-runs the same rules engine: payable ₹1,35,000, with the sub-limit and co-pay flags and
> their clauses. It recommends; the officer decides."

Try **Approve** with ₹2,00,000: the server refuses (above the payable limit). Approve ₹1,35,000 with a note. The
clock shows the decision time against the one-hour limit; the home page shows average decision time and SLA %.

### 4c. The extras that make it feel real (1 min)

- **Bell** (top bar): every step notifies the other parties. After the patient starts a claim, the desk's bell shows
  it; after the officer approves, the patient's does.
- **Documents**: on the claim, **Upload** next to a checklist item attaches a PDF, JPG or PNG (up to 10 MB). The
  server checks the file's first bytes, not its name, and ticks that checklist item.
- **E-health card** (patient dashboard, or a policy's *E-health card* tab): scan the QR code with a phone. The public
  page confirms the card is genuine (HMAC signature with the server key) and shows only what a hospital needs, with
  the surname reduced to an initial. Edit one character of the link and it fails.
- **Language**: switch the top-bar menu to हिन्दी or मराठी; the patient screens follow. Policy clauses and rupee
  figures are never translated, so citations stay exact.
- **Ctrl+K**: a command palette to jump to any page, claim or hospital in two keystrokes.
- **Analytics**: the desk sees performance per insurer; the officer sees it per hospital (decision time, IRDAI %,
  approval rate, money). Settle a claim with it open and watch the confetti.

### 5. When the answer is "no": safety (1 min)

**Find care**, change the policy to **Arogya Shield Silver**, then **Rank hospitals**.

> "This policy started only 7 months before admission, and knee replacement has a 24-month waiting period (clause
> S-7), so nothing is covered, and the system says so with the reason and the clause. In the evaluation, the
> false-reassurance count, meaning cases where we said 'covered' when the truth was 'not covered', is zero."

Optional: **cosmetic surgery** on Suraksha is refused as a permanent exclusion (clause C-40).

### 6. Admin: M6 (1 min)

Sign out, click the **Admin** tile (platform overview with all claims), then open **Admin console**.

> "The ranker is LightGBM LambdaRank, trained on 600 query groups. Its validation nDCG@3 is 0.95, but on *synthetic*
> labels, because no real outcome data exists yet; the console says so. Patient feedback is stored and used when an
> admin retrains it. Every API call is in the audit log, with user, path, status and duration."

### 7. Engineering quality (1 min, in VS Code and GitHub)

- **Testing sidebar** (beaker icon): run all backend tests and show the 132 green ticks.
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
| Tests | 132 backend + 29 frontend |
| Demo accounts | patient, staff (Riverside desk), claims (Suraksha officer), admin; passwords in `backend/.env.example` |
| IRDAI limits (May 2024 circular) | Cashless decision 1 hour, discharge approval 3 hours |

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

**How does the claims workflow stay safe?**
Who may move a claim at each stage is a state machine in `engine/claims.py` with its own tests. The server refuses
an approval above the payable amount the rules engine computes, and every step is stored with who did it and when.

**Is the IRDAI clock real?**
The limits come from the IRDAI Master Circular on Health Insurance Business (29 May 2024): a cashless request must
be decided within one hour and discharge approved within three hours. Each pre-authorisation (including a
resubmission after a query) starts its own clock.

**Is the QR code on the e-health card safe?**
It holds only the policy number and an HMAC-SHA256 signature made with the server's secret key. Anyone can read it,
but nobody can make a valid one for another policy without the key, and the verification page shows the minimum a
hospital needs.

**Why is Greenleaf ranked above Parvati, which is much cheaper?**
The ranking is not "cheapest first". Greenleaf is NABH-accredited and does a high volume of knee replacements, and
the SHAP bars on its "Why this hospital?" panel show those two features pushing it up; Parvati is not NABH-accredited,
which pulls it down. A patient who only cares about cost has the "Lowest out-of-pocket" card at the top of the
results (₹18,500 at Parvati) and can sort the list by cost. The recommendation and the cost estimate are kept
separate on purpose: the ranker suggests, the rules engine decides the money.

**Can a hospital desk or an insurer see everyone's claims?**
No. A desk user is tied to one hospital and an insurer user to one insurance company; the server filters every claim
query by that link, and an account without one sees nothing. The admin sets the link when changing a user's role.
A policy that already has claims cannot be deleted, so the claim history is never lost.

**What if two claims are made on the same policy?**
Amounts already approved or settled on the policy's other claims are subtracted from the remaining sum insured, and
the assessment says so, so an insurer cannot approve more than the cover left.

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
