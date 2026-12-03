import { Link, Navigate } from 'react-router-dom'
import {
  ArrowRight, BadgeCheck, Building2, CalendarClock, FileSearch, HeartPulse, Hospital, IndianRupee, ListChecks,
  Scale, ShieldCheck, Sparkles, Stethoscope, UserRound,
} from 'lucide-react'
import { useApp } from '../context'
import { LangSelect, useT } from '../i18n'

const STEPS = [
  [FileSearch, 'Upload your policy', 'We read the PDF, even scanned pages, and pull out sum insured, room limits, co-pay, waiting periods and exclusions.'],
  [Stethoscope, 'Tell us the treatment', 'Choose the procedure, admission date, your area and the room you want.'],
  [Scale, 'We check every rule', 'Waiting periods, exclusions and the insurer’s network are checked with fixed, auditable rules.'],
  [IndianRupee, 'See what you pay', 'Hospitals ranked by your real out-of-pocket cost, with every reason linked to a clause in your policy.'],
]

const AUDIENCES = [
  [UserRound, 'For patients and families', ['Know the bill before admission', 'Avoid room-rent surprises', 'Printable cashless checklist']],
  [Hospital, 'For hospital staff', ['Keep tariffs and packages current', 'See which insurers you are cashless with', 'Fewer billing disputes at discharge']],
  [Building2, 'For insurers', ['Pre-authorisations checked by the rules engine', 'IRDAI turnaround clocks', 'Approvals capped at the payable amount']],
  [ShieldCheck, 'For administrators', ['Audit log of every request', 'Ranking model you can retrain', 'Quality metrics shown openly']],
]

// The headline as one sentence per language, so word order stays natural.
const HEADLINE = {
  en: <>Know what you will pay <span>before</span> you are admitted.</>,
  hi: <>भर्ती होने से <span>पहले</span> जानिए आप कितना देंगे।</>,
  mr: <>दाखल होण्याच्या <span>आधी</span> जाणून घ्या तुम्ही किती भरणार.</>,
}

export default function Welcome() {
  const { user } = useApp()
  const { t, lang } = useT()
  if (user) return <Navigate to="/" replace />
  return (
    <div className="landing">
      <header className="land-nav">
        <div className="row" style={{ gap: 10 }}>
          <div className="brand-mark"><HeartPulse size={18} color="#fff" /></div>
          <b style={{ fontSize: 16 }}>CareNavigator</b>
        </div>
        <div className="row">
          <LangSelect />
          <Link to="/login" className="btn ghost">{t('Sign in')}</Link>
          <Link to="/register" className="btn">{t('Create free account')}</Link>
        </div>
      </header>

      <section className="hero">
        <div className="hero-copy">
          <span className="chip blue"><Sparkles size={13} />{t('Explainable AI for health insurance')}</span>
          <h1>{HEADLINE[lang] || HEADLINE.en}</h1>
          <p>Health policies hide the real cost in room-rent limits, sub-limits, co-payments and waiting periods.
            CareNavigator reads your policy, checks every rule, and ranks hospitals near you by what you will
            actually pay, with the clause behind every answer.</p>
          <div className="row wrap" style={{ marginTop: 26 }}>
            <Link to="/login" className="btn lg">{t('Start planning')}<ArrowRight size={16} /></Link>
            <a href="#how" className="btn lg secondary">{t('How it works')}</a>
          </div>
          <div className="hero-trust">
            <span><BadgeCheck size={15} />Rules decide coverage, not guesswork</span>
            <span><ListChecks size={15} />Every claim cites your policy</span>
          </div>
        </div>

        <div className="hero-card card" aria-label="Example estimate">
          <div className="row between"><span className="muted small">Example estimate</span><span className="chip green">Cashless</span></div>
          <h3 style={{ marginTop: 6 }}>Total knee replacement</h3>
          <div className="muted small">Riverside Multispeciality · 0.5 km · NABH</div>
          <div className="waterfall" style={{ marginTop: 12 }}>
            <div className="line"><span>Hospital bill</span><b className="num">₹2,24,000</b></div>
            <div className="line"><span className="muted">Above knee sub-limit <span className="cite">C-27</span></span><span className="num neg">− ₹74,000</span></div>
            <div className="line"><span className="muted">10% co-pay, age 60+ <span className="cite">C-14</span></span><span className="num neg">− ₹15,000</span></div>
            <div className="line"><span>Insurer pays</span><b className="num" style={{ color: 'var(--green)' }}>₹1,35,000</b></div>
            <div className="line total"><span>You pay</span><span className="num">₹89,000</span></div>
          </div>
          <div className="faint small" style={{ marginTop: 8 }}>Fictional demo hospital and policy.</div>
        </div>
      </section>

      <section className="land-stats">
        <div><b>6</b><span>policy rules checked for every hospital</span></div>
        <div><b>4-step</b><span>cost model: room proration, sub-limit, deductible, co-pay</span></div>
        <div><b>100%</b><span>of explanations checked by a citation validator</span></div>
        <div><b>0</b><span>wrong “covered” answers in 648 evaluation cases</span></div>
      </section>

      <section id="how" className="land-section">
        <h2>How it works</h2>
        <p className="muted">From policy PDF to a ranked, explained hospital list in four steps.</p>
        <div className="grid g4" style={{ marginTop: 22 }}>
          {STEPS.map(([Icon, t, d], i) => (
            <div key={t} className="card card-pad step">
              <div className="row between"><div className="icon-tile"><Icon size={18} /></div><span className="step-n">{i + 1}</span></div>
              <h3 style={{ marginTop: 14 }}>{t}</h3>
              <p className="muted small" style={{ marginTop: 6 }}>{d}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="land-section">
        <div className="insight card">
          <div className="icon-tile" style={{ background: 'var(--amber-50)', color: 'var(--amber)', width: 44, height: 44 }}><CalendarClock size={22} /></div>
          <div>
            <h3>The hidden cost most patients miss</h3>
            <p className="muted" style={{ marginTop: 6 }}>If your room costs ₹6,000 a day and your policy allows ₹5,000, many insurers pay only
              5,000 ÷ 6,000 = 83% of <b>every room-linked charge</b> (surgeon, nursing, OT), not just the room. CareNavigator shows this
              before you book, and tells you how much a different room would save.</p>
          </div>
        </div>
      </section>

      <section className="land-section">
        <h2>Built for everyone in the journey</h2>
        <div className="grid g3" style={{ marginTop: 22 }}>
          {AUDIENCES.map(([Icon, t, pts]) => (
            <div key={t} className="card card-pad">
              <div className="icon-tile"><Icon size={18} /></div>
              <h3 style={{ marginTop: 12 }}>{t}</h3>
              <ul className="ticks">{pts.map(p => <li key={p}>{p}</li>)}</ul>
            </div>
          ))}
        </div>
      </section>

      <section className="land-cta">
        <Building2 size={26} />
        <h2>Plan your treatment with your cover in view.</h2>
        <Link to="/login" className="btn lg">Sign in to try the demo<ArrowRight size={16} /></Link>
      </section>

      <footer className="land-foot">
        <span>CareNavigator · Capstone project P51, MIT-WPU · Explainable AI for Insurance-Aware Healthcare Navigation</span>
        <span>All hospitals, insurers and policies shown are fictional demo data. Estimates are not a claim decision or medical advice.</span>
      </footer>
    </div>
  )
}
