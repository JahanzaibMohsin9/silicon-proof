import React, { useMemo, useState } from 'react'
import { SvdCheck, SvdField } from '../types'

interface Props {
  svdEntry?: SvdCheck | null
  highlightField?: string
}

export const RegisterBitmap: React.FC<Props> = ({ svdEntry, highlightField }) => {
  const [selectedBit, setSelectedBit] = useState<number | null>(null)

  const hiTargets = useMemo(
    () =>
      (highlightField || '')
        .split(/[/,]/)
        .map((s) => s.replace(/\([^)]*\)/g, '').replace(/\[\d+(?::\d+)?\]/g, '').trim().toUpperCase())
        .filter(Boolean),
    [highlightField]
  )

  if (!svdEntry || !svdEntry.found || !svdEntry.register_schema) {
    return (
      <div className="panel-sub">
        No CMSIS-SVD register schema matched this entry.
      </div>
    )
  }

  const schema = svdEntry.register_schema
  const bitToField: Array<SvdField | null> = new Array(32).fill(null)
  for (const f of schema.fields || []) {
    for (let b = f.lsb; b <= f.msb && b < 32; b++) {
      bitToField[b] = f
    }
  }

  const isTarget = (f: SvdField | null): boolean => {
    if (!f) return false
    const nm = f.name.toUpperCase()
    return hiTargets.some((t) => t === nm || nm.startsWith(t) || t.startsWith(nm))
  }

  const defaultField =
    (schema.fields || []).find((f) => isTarget(f)) ||
    svdEntry.bitfield ||
    (schema.fields || [])[0] ||
    null

  const inspectedField: SvdField | null =
    selectedBit !== null ? bitToField[selectedBit] : defaultField

  const renderRow = (bits: number[], label: string) => (
    <div>
      <div className="bit-row-label">{label}</div>
      <div className="bit-grid">
        {bits.map((b) => {
          const f = bitToField[b]
          const target = isTarget(f)
          const selected = selectedBit === b
          const cls = [
            'bit-cell',
            f ? 'used' : '',
            target ? 'target' : '',
            selected ? 'selected' : '',
          ]
            .filter(Boolean)
            .join(' ')
          return (
            <button
              key={b}
              type="button"
              className={cls}
              title={f ? `Bit ${b}: ${f.name} (${f.access}) — ${f.description}` : `Bit ${b}: Reserved`}
              onClick={() => setSelectedBit(b)}
            >
              <span className="bit-num">{b}</span>
              <span className="bit-name">{f ? f.name : '—'}</span>
            </button>
          )
        })}
      </div>
    </div>
  )

  return (
    <div>
      <div className="reg-meta">
        <span>
          <strong>{svdEntry.peripheral}.{svdEntry.register}</strong>
        </span>
        <span>Addr: <strong>{svdEntry.absolute_address_hex || '—'}</strong></span>
        <span>Offset: {svdEntry.offset_hex || schema.offset_hex}</span>
        <span>Reset: {svdEntry.reset_value_hex || schema.reset_value_hex}</span>
        <span>Access: {svdEntry.access || schema.access || 'rw'}</span>
      </div>

      {renderRow([31, 30, 29, 28, 27, 26, 25, 24, 23, 22, 21, 20, 19, 18, 17, 16], 'Bits 31 .. 16')}
      {renderRow([15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0], 'Bits 15 .. 0')}

      <div className="bit-inspector">
        {inspectedField ? (
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', gap: 10, flexWrap: 'wrap', marginBottom: 4 }}>
              <span className="mono">
                <strong>{inspectedField.name}</strong>{' '}
                [{inspectedField.msb === inspectedField.lsb
                  ? `bit ${inspectedField.lsb}`
                  : `bits ${inspectedField.msb}:${inspectedField.lsb}`}]
              </span>
              <span className="mono" style={{ color: 'var(--muted)' }}>
                mask {inspectedField.mask_hex} · {inspectedField.access}
              </span>
            </div>
            <div style={{ color: 'var(--ink-2)' }}>
              {inspectedField.description || 'Defined in official ARM CMSIS-SVD register schema.'}
            </div>
          </div>
        ) : (
          <div style={{ color: 'var(--muted)' }}>
            Bit {selectedBit}: Reserved bit (must be kept at reset value). Click any named bit to inspect its CMSIS-SVD definition.
          </div>
        )}
      </div>
    </div>
  )
}
