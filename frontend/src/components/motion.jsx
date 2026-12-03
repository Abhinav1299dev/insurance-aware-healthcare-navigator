import { useEffect, useRef, useState } from 'react'

const reduced = () => typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

// "₹1,35,000" -> ['₹', 135000, ''], "87%" -> ['', 87, '%'], "12.5 min" -> ['', 12.5, ' min']
export function splitNumber(v) {
  if (typeof v === 'number') return ['', v, '']
  const m = typeof v === 'string' && v.match(/^([^\d-]*)(-?[\d,]+(?:\.\d+)?)(.*)$/)
  if (!m) return null
  const n = Number(m[2].replace(/,/g, ''))
  return Number.isFinite(n) ? [m[1], n, m[3]] : null
}

/** Counts a figure up from zero when it first appears (skipped for users who prefer reduced motion). */
export function CountUp({ value, ms = 750 }) {
  const parts = splitNumber(value)
  const target = parts ? parts[1] : 0
  const [shown, setShown] = useState(() => (parts && !reduced() ? 0 : target))
  const from = useRef(0)
  useEffect(() => {
    if (!parts || reduced()) { setShown(target); return undefined }
    const start = performance.now(), a = from.current
    let raf
    const tick = (t) => {
      const k = Math.min(1, (t - start) / ms)
      const e = 1 - Math.pow(1 - k, 3)
      setShown(a + (target - a) * e)
      if (k < 1) raf = requestAnimationFrame(tick)
      else from.current = target
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [target]) // eslint-disable-line react-hooks/exhaustive-deps
  if (!parts) return value
  const raw = typeof value === 'string' ? value.match(/\d[\d,]*(?:\.(\d+))?/)?.[1] : String(value).split('.')[1]
  const decimals = raw ? raw.length : 0
  const body = shown.toLocaleString('en-IN', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })
  return <>{parts[0]}{body}{parts[2]}</>
}

const COLORS = ['#3b6fd8', '#1f8a5b', '#f2b33d', '#29a3a3', '#c2413a', '#8b5cf6']

/** A short confetti burst, used when a claim is approved or settled. */
export function Confetti({ fire }) {
  const [pieces, setPieces] = useState([])
  useEffect(() => {
    if (!fire || reduced()) return undefined
    setPieces(Array.from({ length: 70 }, (_, i) => ({
      id: `${fire}-${i}`,
      left: Math.random() * 100,
      delay: Math.random() * 0.25,
      dur: 1.6 + Math.random() * 1.2,
      rot: Math.random() * 720 - 360,
      drift: Math.random() * 160 - 80,
      color: COLORS[i % COLORS.length],
      w: 6 + Math.random() * 6,
    })))
    const t = setTimeout(() => setPieces([]), 3200)
    return () => clearTimeout(t)
  }, [fire])
  if (!pieces.length) return null
  return (
    <div className="confetti" aria-hidden="true">
      {pieces.map(p => (
        <i key={p.id} style={{
          left: `${p.left}%`, background: p.color, width: p.w, height: p.w * 0.45, animationDelay: `${p.delay}s`,
          animationDuration: `${p.dur}s`, '--rot': `${p.rot}deg`, '--drift': `${p.drift}px`,
        }} />
      ))}
    </div>
  )
}
