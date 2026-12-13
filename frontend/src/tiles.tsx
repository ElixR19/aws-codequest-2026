import type { CSSProperties, ReactNode } from 'react'

// Flat colour tiles with black geometric glyphs. Our own glyph set.
const TILE_COLORS = {
  pink: '#FF4F8B',
  orange: '#FF6A13',
  purple: '#B04CFF',
  blue: '#1A73FF',
  green: '#6BE45A',
} as const
export type TileColor = keyof typeof TILE_COLORS

export type Glyph = 'check' | 'split' | 'slash' | 'ring' | 'qr' | 'key' | 'doc' | 'seal' | 'arc' | 'pill' | 'dot'

const S = { stroke: '#000', fill: 'none', strokeLinecap: 'round', strokeLinejoin: 'round' } as const

const GLYPHS: Record<Glyph, ReactNode> = {
  // Genuine: a heavy tick
  check: <path d="M12 25l8 8 16-18" {...S} strokeWidth={8} />,
  // Modified: a disc torn in two and knocked out of line
  split: (
    <>
      <path d="M21 9a11 11 0 0 0 0 22z" fill="#000" />
      <path d="M27 17a11 11 0 0 1 0 22z" fill="#000" />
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
      <rect x="8" y="8" width="13" height="13" rx="3" fill="#000" />
      <rect x="27" y="8" width="13" height="13" rx="3" fill="#000" />
      <rect x="8" y="27" width="13" height="13" rx="3" fill="#000" />
      <rect x="29" y="29" width="9" height="9" rx="2" fill="#000" />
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
          fill="#000"
        />
      ))}
      <circle cx="24" cy="24" r="6" fill="#000" />
    </>
  ),
  arc: <path d="M13 36a23 23 0 0 1 23-23" {...S} strokeWidth={9} />,
  pill: <rect x="7" y="18" width="34" height="12" rx="6" fill="#000" transform="rotate(-45 24 24)" />,
  dot: <circle cx="24" cy="24" r="11" fill="#000" />,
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
      style={{ background: TILE_COLORS[color], width: size, height: size, ...style }}
      aria-hidden="true"
    >
      <svg viewBox="0 0 48 48" width="72%" height="72%">{GLYPHS[glyph]}</svg>
    </span>
  )
}

// Hero composition: a 4 x 4 grid with tiles scattered over it.
const MOSAIC: { col: number; row: number; color: TileColor; glyph: Glyph }[] = [
  { col: 2, row: 1, color: 'pink', glyph: 'seal' },
  { col: 4, row: 1, color: 'orange', glyph: 'doc' },
  { col: 1, row: 2, color: 'purple', glyph: 'key' },
  { col: 3, row: 2, color: 'blue', glyph: 'qr' },
  { col: 4, row: 2, color: 'green', glyph: 'check' },
  { col: 4, row: 3, color: 'orange', glyph: 'arc' },
  { col: 3, row: 4, color: 'pink', glyph: 'pill' },
]

export function TileMosaic() {
  return (
    <div className="mosaic" aria-hidden="true">
      {MOSAIC.map((t, i) => (
        <Tile
          key={i}
          color={t.color}
          glyph={t.glyph}
          size="100%"
          className="mosaic-tile"
          style={{ gridColumn: t.col, gridRow: t.row, animationDelay: `${i * 70}ms` }}
        />
      ))}
    </div>
  )
}
