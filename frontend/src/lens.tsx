import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Tile } from './tiles'

// A cursor-following lens over a sample certificate. Inside the lens you see the
// signed proof behind the paper. Sample data is made up.
// On touch screens there is no cursor: a button reveals the whole proof instead.

// At rest the lens sits over the corner seal, so the sample name stays readable.
const REST = { x: 0.89, y: 0.83 }
const REST_R = 66
const ACTIVE_R = 104
// Glow head size and strength per state
type GlowState = 'in' | 'out' | 'rest'
const GLOW: Record<GlowState, { r: number; a: number }> = {
  in: { r: 140, a: 0.42 },
  out: { r: 96, a: 0.2 },
  rest: { r: 104, a: 0.28 },
}
const TRAIL_LIFE = 850 // ms the residue takes to fade
const TRAIL_MAX = 320
// 5 x 5 QR-like pattern; 0 = empty cell
const QR = [1, 1, 0, 1, 1, 1, 0, 1, 0, 1, 0, 1, 1, 0, 0, 1, 0, 0, 1, 1, 1, 1, 0, 1, 0]
const clamp01 = (n: number) => Math.min(1, Math.max(0, n))

interface Dot { x: number; y: number; r: number; a: number; t: number }

const SMUDGE = 'rgb(128, 127, 121)' // soft grey, multiplied onto the paper
const CHUNK = 5 // trail points per stroke segment
// Points further apart than this belong to separate strokes (never bridge a jump with a beam).
const GAP = 48

const isTouch = () =>
  typeof window !== 'undefined' && window.matchMedia('(hover: none) and (pointer: coarse)').matches

export function ProofLens() {
  const ref = useRef<HTMLDivElement>(null)
  const glowRef = useRef<HTMLCanvasElement>(null)
  const [touch] = useState(isTouch)
  const [revealed, setRevealed] = useState(false)

  useEffect(() => {
    if (touch) return
    const el = ref.current
    const canvas = glowRef.current
    const ctx = canvas?.getContext('2d')
    if (!el || !canvas || !ctx) return
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    // Lens circle in fractions of the certificate; glow head and trail in viewport pixels.
    const lens = { ...REST, r: REST_R }
    const lensT = { ...lens }
    const head = { x: 0, y: 0, r: GLOW.rest.r, a: GLOW.rest.a }
    const headT = { ...head }
    const trail: Dot[] = []
    let last: { x: number; y: number } | null = null
    let state: GlowState = 'rest'
    let pointer: { x: number; y: number } | null = null
    let raf = 0

    const fit = () => {
      canvas.width = window.innerWidth
      canvas.height = window.innerHeight
    }
    // Solid shapes only; one CSS blur on the canvas softens everything (no stacked gradient edges, no rings).
    const draw = (now: number) => {
      ctx.clearRect(0, 0, canvas.width, canvas.height)
      while (trail.length && now - trail[0].t > TRAIL_LIFE) trail.shift()
      ctx.strokeStyle = SMUDGE
      ctx.fillStyle = SMUDGE
      ctx.lineJoin = 'round'
      ctx.lineCap = 'butt'
      // The head joins the trail only while it follows the cursor; gliding back to rest leaves no line.
      const pts: Dot[] = state === 'rest' ? [...trail] : [...trail, { x: head.x, y: head.y, r: head.r, a: head.a, t: now }]
      const strokes: Dot[][] = []
      for (const p of pts) {
        const cur = strokes[strokes.length - 1]
        const prev = cur?.[cur.length - 1]
        if (!prev || Math.hypot(p.x - prev.x, p.y - prev.y) > GAP) strokes.push([p])
        else cur.push(p)
      }
      for (const stroke of strokes) {
        for (let i = 0; i + 1 < stroke.length; i += CHUNK) {
          const seg = stroke.slice(i, Math.min(i + CHUNK + 1, stroke.length))
          const mid = seg[Math.floor(seg.length / 2)]
          const k = Math.max(0, 1 - (now - mid.t) / TRAIL_LIFE)
          ctx.globalAlpha = mid.a * 0.7 * k
          ctx.lineWidth = mid.r * 1.05 * (0.45 + 0.55 * k)
          ctx.beginPath()
          ctx.moveTo(seg[0].x, seg[0].y)
          for (let j = 1; j < seg.length; j++) ctx.lineTo(seg[j].x, seg[j].y)
          ctx.stroke()
        }
      }
      ctx.globalAlpha = head.a
      ctx.beginPath()
      ctx.arc(head.x, head.y, head.r * 0.58, 0, Math.PI * 2)
      ctx.fill()
      ctx.globalAlpha = 1
    }
    const paintLens = () => {
      el.style.setProperty('--lx', `${lens.x * 100}%`)
      el.style.setProperty('--ly', `${lens.y * 100}%`)
      el.style.setProperty('--lr', `${lens.r}px`)
    }
    // Leave residue along the path the glow head travelled.
    const emit = (now: number) => {
      if (state === 'rest' || reduce) {
        last = null
        return
      }
      if (!last) {
        last = { x: head.x, y: head.y }
        return
      }
      const dx = head.x - last.x
      const dy = head.y - last.y
      const dist = Math.hypot(dx, dy)
      const step = Math.max(6, head.r * 0.16)
      if (dist < step) return
      const n = Math.floor(dist / step)
      for (let i = 1; i <= n; i++) {
        trail.push({ x: last.x + (dx * i) / n, y: last.y + (dy * i) / n, r: head.r, a: head.a, t: now })
      }
      if (trail.length > TRAIL_MAX) trail.splice(0, trail.length - TRAIL_MAX)
      last = { x: head.x, y: head.y }
    }
    const tick = (now: number) => {
      lens.x += (lensT.x - lens.x) * 0.14
      lens.y += (lensT.y - lens.y) * 0.14
      lens.r += (lensT.r - lens.r) * 0.12
      head.x += (headT.x - head.x) * 0.16
      head.y += (headT.y - head.y) * 0.16
      head.r += (headT.r - head.r) * 0.1
      head.a += (headT.a - head.a) * 0.1
      emit(now)
      paintLens()
      draw(now)
      const left =
        Math.abs(lensT.x - lens.x) + Math.abs(lensT.y - lens.y) + Math.abs(lensT.r - lens.r) / 100 +
        (Math.abs(headT.x - head.x) + Math.abs(headT.y - head.y) + Math.abs(headT.r - head.r)) / 500 +
        Math.abs(headT.a - head.a)
      raf = left > 0.0008 || trail.length > 0 ? requestAnimationFrame(tick) : 0
    }
    const go = () => {
      if (reduce) {
        Object.assign(lens, lensT)
        Object.assign(head, headT)
        paintLens()
        draw(performance.now())
      } else if (!raf) {
        raf = requestAnimationFrame(tick)
      }
    }
    // Inside the certificate: the full lens and a strong glow. Outside: the lens closes, a softer glow follows.
    const aim = (snap: boolean) => {
      const b = el.getBoundingClientRect()
      if (pointer) {
        const rx = (pointer.x - b.left) / b.width
        const ry = (pointer.y - b.top) / b.height
        const inside = rx >= 0 && rx <= 1 && ry >= 0 && ry <= 1
        state = inside ? 'in' : 'out'
        lensT.x = clamp01(rx)
        lensT.y = clamp01(ry)
        lensT.r = inside ? ACTIVE_R : 0
        headT.x = pointer.x
        headT.y = pointer.y
      } else {
        state = 'rest'
        Object.assign(lensT, REST, { r: REST_R })
        headT.x = b.left + REST.x * b.width
        headT.y = b.top + REST.y * b.height
      }
      headT.r = GLOW[state].r
      headT.a = GLOW[state].a
      if (snap) {
        head.x = headT.x
        head.y = headT.y
      }
      go()
    }

    const onMove = (e: PointerEvent) => {
      if (e.pointerType === 'touch') return
      // On first entry, jump to the cursor rather than streak across from the resting spot.
      const entering = pointer === null
      pointer = { x: e.clientX, y: e.clientY }
      if (entering) last = null
      aim(entering)
    }
    const onLeavePage = () => {
      if (!pointer) return
      pointer = null
      last = null
      aim(false)
    }
    // mouseleave on <html> is unreliable when the cursor exits over the browser's tab bar or the taskbar.
    const onOut = (e: MouseEvent) => {
      if (!e.relatedTarget) onLeavePage()
    }
    const onScroll = () => aim(!pointer)
    const onResize = () => {
      fit()
      aim(!pointer)
      draw(performance.now())
    }

    fit()
    aim(true)
    Object.assign(head, headT)
    paintLens()
    draw(performance.now())
    const root = document.documentElement
    window.addEventListener('pointermove', onMove, { passive: true })
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onResize)
    root.addEventListener('mouseleave', onLeavePage)
    document.addEventListener('mouseout', onOut)
    window.addEventListener('blur', onLeavePage)
    return () => {
      document.removeEventListener('mouseout', onOut)
      window.removeEventListener('blur', onLeavePage)
      window.removeEventListener('pointermove', onMove)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onResize)
      root.removeEventListener('mouseleave', onLeavePage)
      cancelAnimationFrame(raf)
    }
  }, [touch])

  return (
    <>
    <div
      className={`lens${touch ? ' lens-touch' : ''}${revealed ? ' revealed' : ''}`}
      ref={ref}
      role="img"
      aria-label="Sample certificate. Under the lens: its SHA-256 fingerprint and AWS KMS signature, holder shown by initials only."
      onClick={touch ? () => setRevealed((r) => !r) : undefined}
    >
      {!touch && createPortal(<canvas className="cursor-glow" ref={glowRef} aria-hidden="true" />, document.body)}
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
            <svg width="86" height="26" viewBox="0 0 86 26" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round">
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
          <Tile color="purple" glyph="check" size={50} />
        </div>
      </div>
    </div>
    {touch && (
      <button type="button" className="btn btn-sm lens-toggle" aria-pressed={revealed} onClick={() => setRevealed((r) => !r)}>
        {revealed ? 'Show the certificate' : 'Show the signed proof'}
      </button>
    )}
    </>
  )
}
