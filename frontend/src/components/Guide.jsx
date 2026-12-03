import { GraduationCap, X } from 'lucide-react'
import { useApp } from '../context'

// Presenter notes: short talking points shown on each page when "Presenter notes" is on.
// Each entry names the module (M1-M6) so the page itself can be used to explain the project.
export const NOTES = {
  dashboard: {
    title: 'Patient dashboard',
    module: 'M6 Platform',
    points: [
      'One screen for the patient: cover at a glance, recent searches and what each treatment costs.',
      '"When is each treatment covered?" counts down waiting periods using the same rules engine as the ranking.',
      'All figures come from the policy the patient uploaded, not from fixed text.',
      'The e-health card carries a QR code signed with the server key (HMAC): the hospital desk scans it to verify cover.',
      'The bell shows live claim updates; the language menu switches the patient screens to Hindi or Marathi.',
    ],
  },
  find: {
    title: 'Describing the treatment',
    module: 'M3 input',
    points: [
      'The patient gives treatment, admission date, age, area, room type and budget.',
      'Age matters because co-payment applies above 60. The date matters for waiting periods.',
      'Room type matters because a room above the policy limit cuts the claim on every room-linked charge.',
    ],
  },
  results: {
    title: 'Ranked hospitals',
    module: 'M3 + M4 + M5',
    points: [
      'Step 1, rules (M3): each hospital passes or fails waiting periods, exclusions and network checks. No AI decides cover.',
      'Step 2, cost (M3): proportionate deduction, then sub-limit, deductible and co-pay give what the patient pays.',
      'Step 3, ranking (M5): LightGBM LambdaRank balances cost, distance, cashless, NABH, volume and rating.',
      'Tick two or three hospitals and press Compare to see the trade-offs side by side.',
    ],
  },
  explain: {
    title: 'Why this hospital?',
    module: 'M5 Explainability',
    points: [
      'Every sentence cites a policy clause; click a citation to see the exact text.',
      'A validator rejects any explanation that cites a clause it did not retrieve or a rupee figure it did not compute.',
      'The bar chart is TreeSHAP: how much each factor pushed this hospital up or down. Score = base + contributions.',
      'Room options show how much a cheaper room would save at this same hospital.',
    ],
  },
  plan: {
    title: 'Admission plan',
    module: 'Patient next steps',
    points: [
      'Turns the recommendation into a checklist the family can print and carry to the hospital.',
      'Includes the cost estimate, documents for cashless pre-authorisation and the clauses to know.',
      'Cashless timings follow the IRDAI Master Circular on Health Insurance (May 2024).',
    ],
  },
  policies: {
    title: 'Policy understanding',
    module: 'M2 + M4',
    points: [
      'The PDF is read page by page; scanned pages go through Tesseract OCR.',
      'Text is split into numbered clauses, then rules extract sum insured, room limit, co-pay, waiting periods and exclusions.',
      'Each field shows a confidence score and its source clause, and the patient can correct it.',
      '"Ask your policy" uses hybrid search: BM25 keywords plus semantic search, merged by reciprocal rank fusion.',
    ],
  },
  hospitals: {
    title: 'Hospital directory',
    module: 'Data layer',
    points: [
      'Each hospital has procedure packages, room tariffs, departments and insurer tie-ups.',
      'Staff users can update tariffs; the next search uses the new prices.',
      'Data is fictional demo data for Pune, clearly labelled as such.',
    ],
  },
  hospital: {
    title: 'Hospital profile',
    module: 'Data layer',
    points: [
      'Room tariffs are compared with the patient’s own policy limit, so over-limit rooms are flagged before booking.',
      'Departments show the hospital’s case volume, which the ranker uses as a quality signal.',
      'Cashless tie-ups decide whether the patient pays upfront or the insurer settles directly.',
    ],
  },
  history: {
    title: 'Search history',
    module: 'M6 Platform',
    points: [
      'Every recommendation is stored exactly as shown, so it can be audited later.',
      'If the policy, hospital data or model changes, the old result is flagged as changed.',
    ],
  },
  claims: {
    title: 'Claims list',
    module: 'Claims workflow',
    points: [
      'Each role sees only its claims: patients their own, a hospital desk its hospital, an insurer its company.',
      '"Needs action" shows what is waiting for this user; the insurer queue is sorted oldest first.',
      'The clock column counts the IRDAI turnaround live.',
    ],
  },
  claim: {
    title: 'One cashless claim',
    module: 'Claims workflow',
    points: [
      'Five stages: intimated, pre-auth sent, approved, final bill, settled. A query sends it back to the hospital.',
      'Who may act at each stage is a tested state machine; the buttons shown depend on the role.',
      'The claims assistant re-runs the same rules engine and recommends an amount; the officer decides.',
      'Amounts above the policy’s payable limit are refused by the server, not just hidden in the UI.',
      'IRDAI (May 2024): cashless decision within 1 hour, discharge approval within 3 hours, timed live.',
    ],
  },
  desk: {
    title: 'Hospital insurance desk',
    module: 'Role: hospital staff',
    points: [
      'This is the TPA desk inside a hospital: it receives cashless intimations from patients.',
      'It confirms documents, sends the pre-authorisation, answers queries and submits the final bill.',
      'It only sees claims for its own hospital.',
    ],
  },
  insurer: {
    title: 'Insurer claims operations',
    module: 'Role: insurer',
    points: [
      'The claims officer decides pre-authorisations and final bills for their insurer.',
      'KPIs: average decision time and the share decided within the IRDAI limits.',
      'Decisions are explainable: each one shows the rules, clauses and the computed payable amount.',
    ],
  },
  adminhome: {
    title: 'Platform overview',
    module: 'M6 Platform',
    points: [
      'The administrator sees usage, model quality and every claim across hospitals and insurers.',
      'The admin console has the ranking model, users and roles, and the audit log.',
    ],
  },
  admin: {
    title: 'Admin console',
    module: 'M6 Platform',
    points: [
      'Ranker: LightGBM LambdaRank, 6 features, nDCG@3 0.95 on synthetic labels (stated honestly).',
      'Patient feedback is stored and used when the admin retrains the model.',
      'Four roles with server-side access control: patient, hospital desk, insurer, admin.',
      'Every API call is in the audit log with user, path, status and time taken.',
    ],
  },
}

export function PresenterToggle() {
  const { presenter, setPresenter } = useApp()
  return (
    <button className={`btn sm ${presenter ? '' : 'secondary'}`} onClick={() => setPresenter(!presenter)} title="Show talking points on each page">
      <GraduationCap size={15} /><span className="presenter-label">Presenter notes{presenter ? ': on' : ''}</span>
    </button>
  )
}

export default function Guide({ page }) {
  const { presenter, setPresenter } = useApp()
  const n = NOTES[page]
  if (!presenter || !n) return null
  return (
    <aside className="guide" aria-label="Presenter notes">
      <div className="row between">
        <div className="row" style={{ gap: 8 }}><GraduationCap size={17} /><b>{n.title}</b><span className="chip guide-chip">{n.module}</span></div>
        <button className="btn ghost sm" onClick={() => setPresenter(false)} aria-label="Hide presenter notes"><X size={15} /></button>
      </div>
      <ul>{n.points.map(p => <li key={p}>{p}</li>)}</ul>
    </aside>
  )
}
