import React from 'react';
import { AbsoluteFill, Img, staticFile } from 'remotion';
import { FilmProps } from './types';

export const Thumbnail: React.FC<FilmProps> = ({ u5Pages, u5TokensLabel }) => {
  return (
    <AbsoluteFill
      style={{
        background: 'radial-gradient(circle at 20% 20%, #0F172A 0%, #050814 68%, #02040A 100%)',
        color: '#F8FAFC',
        fontFamily: "'Inter', 'Segoe UI', system-ui, sans-serif",
        padding: 72,
        display: 'flex',
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
        overflow: 'hidden',
      }}
    >
      {/* Subtle architectural engineering grid */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundImage:
            'linear-gradient(rgba(56, 189, 248, 0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(56, 189, 248, 0.06) 1px, transparent 1px)',
          backgroundSize: '48px 48px',
        }}
      />

      {/* Left narrative column */}
      <div style={{ width: '53%', zIndex: 2, display: 'flex', flexDirection: 'column', gap: 22 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
          <div
            style={{
              width: 56,
              height: 56,
              borderRadius: 14,
              background: 'linear-gradient(135deg, #2563EB 0%, #0EA5E9 100%)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: 24,
              fontWeight: 800,
              letterSpacing: '-0.03em',
              boxShadow: '0 8px 28px rgba(37, 99, 235, 0.45)',
            }}
          >
            SP
          </div>
          <span
            style={{
              fontSize: 22,
              fontWeight: 700,
              letterSpacing: '0.14em',
              textTransform: 'uppercase',
              color: '#38BDF8',
            }}
          >
            SiliconProof · Built with SubQ Savant 1.4
          </span>
        </div>

        <h1
          style={{
            margin: 0,
            fontSize: 78,
            fontWeight: 800,
            lineHeight: 1.03,
            letterSpacing: '-0.035em',
            color: '#FFFFFF',
          }}
        >
          One Change.
          <br />
          <span style={{ color: '#38BDF8' }}>{u5Pages.toLocaleString()} Pages.</span>
          <br />
          Zero Blind Spots.
        </h1>

        <p
          style={{
            margin: 0,
            fontSize: 28,
            lineHeight: 1.4,
            color: '#CBD5E1',
            maxWidth: 780,
          }}
        >
          Cross-document silicon failure across <strong>Datasheet</strong>, <strong>Errata</strong> &amp;{' '}
          <strong>Reference Manual</strong> — missed by <strong>10 / 10</strong> search baselines, linked verbatim in
          one <strong>{u5TokensLabel}</strong> pass.
        </p>

        <div style={{ display: 'flex', gap: 16, marginTop: 8 }}>
          {[
            { label: 'SINGLE PASS', val: `${u5Pages.toLocaleString()}p · ${u5TokensLabel}`, accent: '#38BDF8' },
            { label: 'CITATIONS', val: '100% Verbatim PDF', accent: '#34D399' },
            { label: 'VERIFIED', val: 'Zephyr + C11 Probes', accent: '#FBBF24' },
          ].map((b) => (
            <div
              key={b.label}
              style={{
                padding: '12px 18px',
                borderRadius: 12,
                backgroundColor: 'rgba(15, 23, 42, 0.9)',
                border: `1px solid ${b.accent}55`,
              }}
            >
              <div style={{ fontSize: 13, fontWeight: 700, letterSpacing: '0.1em', color: b.accent }}>
                {b.label}
              </div>
              <div style={{ fontSize: 22, fontWeight: 700, color: '#F8FAFC', marginTop: 2 }}>{b.val}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Right visual collage of real highlighted ST PDFs */}
      <div
        style={{
          width: '43%',
          height: '100%',
          position: 'relative',
          zIndex: 2,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <div
          style={{
            position: 'absolute',
            top: 22,
            right: 16,
            width: 470,
            borderRadius: 16,
            overflow: 'hidden',
            border: '2px solid rgba(248, 113, 113, 0.85)',
            boxShadow: '0 24px 60px rgba(0,0,0,0.65)',
            transform: 'rotate(3deg)',
            backgroundColor: '#FFFFFF',
          }}
        >
          <div style={{ background: '#0F172A', color: '#FCA5A5', padding: '6px 14px', fontSize: 15, fontWeight: 700, fontFamily: 'monospace' }}>
            ES0499 · p.19 — Silicon Bug: Write Error if DQSE=0
          </div>
          <Img
            src={staticFile('crops/stm32u5_ES0499_p19_hl_be727f66.png')}
            style={{ width: '100%', display: 'block' }}
          />
        </div>
        <div
          style={{
            position: 'absolute',
            bottom: 34,
            left: 10,
            width: 510,
            borderRadius: 16,
            overflow: 'hidden',
            border: '2px solid rgba(56, 189, 248, 0.9)',
            boxShadow: '0 28px 70px rgba(0,0,0,0.75)',
            transform: 'rotate(-2.5deg)',
            backgroundColor: '#FFFFFF',
          }}
        >
          <div style={{ background: '#0F172A', color: '#FBBF24', padding: '6px 14px', fontSize: 15, fontWeight: 700, fontFamily: 'monospace' }}>
            DS13737 · p.286 — 24 MHz Max (Missed by 10/10 Baselines)
          </div>
          <Img
            src={staticFile('crops/stm32u5_DS13737_p286_hl_d82a5b32.png')}
            style={{ width: '100%', display: 'block' }}
          />
        </div>
      </div>
    </AbsoluteFill>
  );
};
