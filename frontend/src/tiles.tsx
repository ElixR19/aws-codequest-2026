import type { CSSProperties, ReactNode } from 'react'

// Flat colour tiles with black geometric glyphs. Our own glyph set.
// Endless palette: greyscale plates. Keys kept so callers don't change.
const TILE_COLORS = {
  pink: '#6f6e69',
  orange: '#b9b7b0',
  purple: '#e2e1dc',
  blue: '#141414',
  green: '#141414',
} as const
const DARK_TILES = new Set(['pink', 'blue', 'green'])
export type TileColor = keyof typeof TILE_COLORS

export type Glyph = 'check' | 'split' | 'slash' | 'ring' | 'qr' | 'key' | 'doc' | 'seal' | 'arc' | 'pill' | 'dot'

const S = { stroke: 'currentColor', fill: 'none', strokeLinecap: 'round', strokeLinejoin: 'round' } as const

const GLYPHS: Record<Glyph, ReactNode> = {
  // Genuine: a heavy tick
  check: <path d="M12 25l8 8 16-18" {...S} strokeWidth={8} />,
  // Modified: a disc torn in two and knocked out of line
  split: (
    <>
      <path d="M21 9a11 11 0 0 0 0 22z" fill="currentColor" />
      <path d="M27 17a11 11 0 0 1 0 22z" fill="currentColor" />
    </>
  ),
  // Revoked: a ring struck through
  slash: (
    <>
      <circle cx="24" cy="24" r="13" {...S} strokeWidth={6} />
      <path d="M15 15l18 18" {...S} strokeWidth={6} />
    </>
  ),
  // Not found: an empty, dashed ring
  ring: <circle cx="24" cy="24" r="13" {...S} strokeWidth={6} strokeDasharray="7 6" />,
  // QR finder squares
  qr: (
    <>
      <rect x="8" y="8" width="13" height="13" rx="3" fill="currentColor" />
      <rect x="27" y="8" width="13" height="13" rx="3" fill="currentColor" />
      <rect x="8" y="27" width="13" height="13" rx="3" fill="currentColor" />
      <rect x="29" y="29" width="9" height="9" rx="2" fill="currentColor" />
    </>
  ),
  // KMS key
  key: (
    <>
      <circle cx="16" cy="24" r="7" {...S} strokeWidth={6} />
      <path d="M23 24h17M34 24v7" {...S} strokeWidth={6} />
    </>
  ),
  // The certificate itself
  doc: (
    <>
      <rect x="12" y="7" width="24" height="34" rx="4" {...S} strokeWidth={5} />
      <path d="M19 19h10M19 27h6" {...S} strokeWidth={5} />
    </>
  ),
  // A rosette seal
  seal: (
    <>
      {[0, 60, 120, 180, 240, 300].map((a) => (
        <circle
          key={a}
          cx={24 + 10 * Math.cos((a * Math.PI) / 180)}
          cy={24 + 10 * Math.sin((a * Math.PI) / 180)}
          r="6"
          fill="currentColor"
        />
      ))}
      <circle cx="24" cy="24" r="6" fill="currentColor" />
    </>
  ),
  arc: <path d="M13 36a23 23 0 0 1 23-23" {...S} strokeWidth={9} />,
  pill: <rect x="7" y="18" width="34" height="12" rx="6" fill="currentColor" transform="rotate(-45 24 24)" />,
  dot: <circle cx="24" cy="24" r="11" fill="currentColor" />,
}

export function Tile({
  color,
  glyph,
  size = 48,
  className = '',
  style,
}: {
  color: TileColor
  glyph: Glyph
  size?: number | string
  className?: string
  style?: CSSProperties
}) {
  return (
    <span
      className={`tile ${className}`}
      style={{ background: TILE_COLORS[color], color: DARK_TILES.has(color) ? '#efeee9' : '#141414', width: size, height: size, ...style }}
      aria-hidden="true"
    >
      <svg viewBox="0 0 48 48" width="72%" height="72%">{GLYPHS[glyph]}</svg>
    </span>
  )
}
