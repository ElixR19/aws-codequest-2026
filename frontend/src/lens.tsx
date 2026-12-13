import { useEffect, useRef } from 'react'
import { Tile } from './tiles'

// A cursor-following lens over a sample certificate. Inside the lens you see the
// signed proof behind the paper. Sample data is made up.

const REST = { x: 0.3, y: 0.5, r: 66 }
const ACTIVE_R = 104
// 5 x 5 QR-like pattern; 0 = empty cell
const QR = [1, 1, 0, 1, 1, 1, 0, 1, 0, 1, 0, 1, 1, 0, 0, 1, 0, 0, 1, 1, 1, 1, 0, 1, 0]

export function ProofLens() {
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const cur = { ...REST }
    const target = { ...REST }
    let raf = 0

    const paint = () => {
      el.style.setProperty('--lx', `${cur.x * 100}%`)
      el.style.setProperty('--ly', `${cur.y * 100}%`)
      el.style.setProperty('--lr', `${cur.r}px`)
    }
    const tick = () => {
      cur.x += (target.x - cur.x) * 0.14
      cur.y += (target.y - cur.y) * 0.14
      cur.r += (target.r - cur.r) * 0.12
      paint()
      const left = Math.abs(target.x - cur.x) + Math.abs(target.y - cur.y) + Math.abs(target.r - cur.r) / 100
      raf = left > 0.0008 ? requestAnimationFrame(tick) : 0
    }
    const go = () => {
      if (reduce) {
        Object.assign(cur, target)
        paint()
      } else if (!raf) {
        raf = requestAnimationFrame(tick)
      }
    }
    const onMove = (e: PointerEvent) => {
      const b = el.getBoundingClientRect()
      target.x = Math.min(1, Math.max(0, (e.clientX - b.left) / b.width))
      target.y = Math.min(1, Math.max(0, (e.clientY - b.top) / b.height))
      target.r = ACTIVE_R
      go()
    }
    const onLeave = () => {
      Object.assign(target, REST)
      go()
    }

    paint()
    el.addEventListener('pointermove', onMove)
    el.addEventListener('pointerleave', onLeave)
    return () => {
      el.removeEventListener('pointermove', onMove)
      el.removeEventListener('pointerleave', onLeave)
      cancelAnimationFrame(raf)
    }
  }, [])

  return (
    <div className="lens" ref={ref} role="img" aria-label="Sample certificate. Under the lens: its SHA-256 fingerprint and AWS KMS signature, holder shown by initials only.">
      <div className="lens-layer lens-paper" aria-hidden="true">
        <div className="lp-top">
          <span>KIIT Coding Club</span>
          <span className="mono">RP-7KQ2MX9A</span>
        </div>
        <div className="lp-mid">
          <span className="lp-kicker">Certificate of participation</span>
          <span className="lp-name">Ananya Rao</span>
          <span className="lp-line">for taking part in HackFest 2026 · 13 Dec 2026</span>
        </div>
        <div className="lp-bottom">
          <div className="lp-sign">
            <svg width="86" height="26" viewBox="0 0 86 26" fill="none" stroke="#111" strokeWidth="1.6" strokeLinecap="round">
              <path d="M3 19c6-12 10-15 12-9s-3 11 2 8 8-14 12-10-2 10 3 9 6-9 10-8 3 7 8 6 8-5 12-6 9 1 18-1" />
            </svg>
            <span>Event lead</span>
          </div>
          <div className="lp-qr">
            {QR.map((on, i) => <i key={i} className={on ? '' : 'o'} />)}
          </div>
        </div>
      </div>

      <div className="lens-glow" aria-hidden="true" />

      <div className="lens-layer lens-xray" aria-hidden="true">
        <div className="lp-top">
          <span>issuer · verified org</span>
          <span className="mono lp-accent">RP-7KQ2MX9A ✓</span>
        </div>
        <div className="lp-mid">
          <span className="lp-kicker">Signed record</span>
          <span className="lp-name">Holder: A. R.</span>
          <span className="lp-line mono">sha-256 3f9a…c27e · matches</span>
        </div>
        <div className="lp-bottom">
          <div className="lp-sign">
            <span className="mono lp-accent">ECDSA P-256 · AWS KMS</span>
            <span>signature valid · key never leaves AWS</span>
          </div>
          <Tile color="green" glyph="check" size={54} />
        </div>
      </div>
    </div>
  )
}
