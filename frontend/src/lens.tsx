import { useEffect, useRef } from 'react'
import { createPortal } from 'react-dom'
import { Tile } from './tiles'

// A cursor-following lens over a sample certificate. Inside the lens you see the
// signed proof behind the paper. Sample data is made up.

const REST = { x: 0.3, y: 0.5 }
const REST_R = 66
const ACTIVE_R = 104
// 5 x 5 QR-like pattern; 0 = empty cell
const QR = [1, 1, 0, 1, 1, 1, 0, 1, 0, 1, 0, 1, 1, 0, 0, 1, 0, 0, 1, 1, 1, 1, 0, 1, 0]
const clamp01 = (n: number) => Math.min(1, Math.max(0, n))

export function ProofLens() {
  const ref = useRef<HTMLDivElement>(null)
  const glowRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const el = ref.current
    const glow = glowRef.current
    if (!el || !glow) return
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    // Lens circle in fractions of the certificate; glow in viewport pixels.
    const lens = { ...REST, r: REST_R }
    const lensT = { ...lens }
    const g = { x: 0, y: 0 }
    const gT = { x: 0, y: 0 }
    let pointer: { x: number; y: number } | null = null
    let raf = 0

    const paint = () => {
      el.style.setProperty('--lx', `${lens.x * 100}%`)
      el.style.setProperty('--ly', `${lens.y * 100}%`)
      el.style.setProperty('--lr', `${lens.r}px`)
      glow.style.transform = `translate3d(${g.x}px, ${g.y}px, 0) translate(-50%, -50%)`
    }
    const tick = () => {
      lens.x += (lensT.x - lens.x) * 0.14
      lens.y += (lensT.y - lens.y) * 0.14
      lens.r += (lensT.r - lens.r) * 0.12
      g.x += (gT.x - g.x) * 0.16
      g.y += (gT.y - g.y) * 0.16
      paint()
      const left =
        Math.abs(lensT.x - lens.x) + Math.abs(lensT.y - lens.y) + Math.abs(lensT.r - lens.r) / 100 +
        (Math.abs(gT.x - g.x) + Math.abs(gT.y - g.y)) / 500
      raf = left > 0.0008 ? requestAnimationFrame(tick) : 0
    }
    const go = () => {
      if (reduce) {
        Object.assign(lens, lensT)
        Object.assign(g, gT)
        paint()
      } else if (!raf) {
        raf = requestAnimationFrame(tick)
      }
    }
    // Inside the certificate: the full lens. Outside: the lens closes and a softer glow keeps following the cursor.
    const aim = (snapGlow: boolean) => {
      const b = el.getBoundingClientRect()
      let state = 'rest'
      if (pointer) {
        const rx = (pointer.x - b.left) / b.width
        const ry = (pointer.y - b.top) / b.height
        const inside = rx >= 0 && rx <= 1 && ry >= 0 && ry <= 1
        state = inside ? 'in' : 'out'
        lensT.x = clamp01(rx)
        lensT.y = clamp01(ry)
        lensT.r = inside ? ACTIVE_R : 0
        gT.x = pointer.x
        gT.y = pointer.y
      } else {
        Object.assign(lensT, REST, { r: REST_R })
        gT.x = b.left + REST.x * b.width
        gT.y = b.top + REST.y * b.height
      }
      glow.dataset.state = state
      if (snapGlow) Object.assign(g, gT)
      go()
    }

    const onMove = (e: PointerEvent) => {
      if (e.pointerType === 'touch') return
      pointer = { x: e.clientX, y: e.clientY }
      aim(false)
    }
    const onLeavePage = () => {
      pointer = null
      aim(false)
    }
    const onScroll = () => aim(!pointer)

    aim(true)
    paint()
    const root = document.documentElement
    window.addEventListener('pointermove', onMove, { passive: true })
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)
    root.addEventListener('mouseleave', onLeavePage)
    return () => {
      window.removeEventListener('pointermove', onMove)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
      root.removeEventListener('mouseleave', onLeavePage)
      cancelAnimationFrame(raf)
    }
  }, [])

  return (
    <div className="lens" ref={ref} role="img" aria-label="Sample certificate. Under the lens: its SHA-256 fingerprint and AWS KMS signature, holder shown by initials only.">
      {createPortal(<div className="cursor-glow" ref={glowRef} aria-hidden="true" />, document.body)}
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
