import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Img,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import { FilmProps } from './types';
import { Subtitles } from './Subtitles';

const FONT = "'Inter', 'Segoe UI', system-ui, sans-serif";
const MONO = "'JetBrains Mono', 'Cascadia Code', Consolas, monospace";

const fadeSlide = (frame: number, start: number, fps: number, dist = 24) => {
  const prog = spring({ frame: frame - start, fps, config: { damping: 18, stiffness: 120 } });
  const opacity = interpolate(prog, [0, 1], [0, 1]);
  const y = interpolate(prog, [0, 1], [dist, 0]);
  return { opacity, transform: `translateY(${y}px)` };
};

const SceneBadge: React.FC<{ label: string; color?: string }> = ({ label, color = '#38BDF8' }) => (
  <div
    style={{
      display: 'inline-flex',
      alignItems: 'center',
      gap: 10,
      padding: '7px 16px',
      borderRadius: 999,
      backgroundColor: `${color}1A`,
      border: `1px solid ${color}66`,
      color,
      fontSize: 16,
      fontWeight: 700,
      letterSpacing: '0.1em',
      textTransform: 'uppercase',
      fontFamily: FONT,
    }}
  >
    <span style={{ width: 8, height: 8, borderRadius: 999, backgroundColor: color }} />
    {label}
  </div>
);

/* --------------------------------------------------------------------------
 * SCENE 1 (0 - 9s = 540f): Real-World Hardware Engineering Opening Hook
 * -------------------------------------------------------------------------- */
const Scene1Hook: React.FC<FilmProps> = ({ u5Pages, u5TokensLabel }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const docs = [
    { code: 'RM0456', role: 'Reference Manual', pages: '3,651p', color: '#38BDF8' },
    { code: 'DS13737', role: 'Electrical Datasheet', pages: '346p', color: '#FBBF24' },
    { code: 'ES0499', role: 'Silicon Errata', pages: '51p', color: '#F87171' },
    { code: 'AN2867', role: 'Oscillator Design', pages: '60p', color: '#A78BFA' },
    { code: 'AN5373', role: 'Hardware Guide', pages: '47p', color: '#34D399' },
    { code: 'AN5652', role: 'Power Optimization', pages: '28p', color: '#FB923C' },
  ];

  const scanX = interpolate(frame, [120, 480], [-200, 1950], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <AbsoluteFill style={{ padding: '56px 92px 160px', justifyContent: 'space-between' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', ...fadeSlide(frame, 0, fps, 14) }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
          <div
            style={{
              width: 48,
              height: 48,
              borderRadius: 12,
              background: 'linear-gradient(135deg, #2563EB 0%, #0EA5E9 100%)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: 22,
              fontWeight: 800,
              color: '#fff',
            }}
          >
            SP
          </div>
          <span style={{ fontSize: 24, fontWeight: 700, color: '#F8FAFC', letterSpacing: '-0.02em' }}>
            SiliconProof
          </span>
        </div>
        <SceneBadge label="Blind Engineering Change-Impact Audit" color="#38BDF8" />
      </div>

      <div style={{ maxWidth: 1520 }}>
        <div style={{ ...fadeSlide(frame, 18, fps, 28) }}>
          <h1
            style={{
              margin: 0,
              fontSize: 82,
              fontWeight: 800,
              lineHeight: 1.05,
              letterSpacing: '-0.035em',
              color: '#FFFFFF',
            }}
          >
            One hardware change.
            <br />
            <span style={{ color: '#38BDF8' }}>{u5Pages.toLocaleString()} pages</span> of silicon documentation.
          </h1>
        </div>
        <p
          style={{
            marginTop: 22,
            fontSize: 30,
            lineHeight: 1.4,
            color: '#CBD5E1',
            maxWidth: 1180,
            ...fadeSlide(frame, 42, fps, 22),
          }}
        >
          When engineers switch voltage mode to save battery, hidden rules break across unrelated manuals,
          datasheets, errata sheets, and C firmware—with <strong style={{ color: '#F8FAFC' }}>no checklist</strong> of
          what to search for.
        </p>
      </div>

      {/* 6 Official ST PDF cards + live scanner beam */}
      <div style={{ position: 'relative' }}>
        <div
          style={{
            position: 'absolute',
            top: -12,
            bottom: -12,
            left: scanX,
            width: 6,
            background: 'linear-gradient(180deg, transparent, #38BDF8, transparent)',
            boxShadow: '0 0 36px 8px rgba(56, 189, 248, 0.55)',
            zIndex: 5,
          }}
        />
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gap: 18 }}>
          {docs.map((d, i) => (
            <div
              key={d.code}
              style={{
                padding: '20px 18px',
                borderRadius: 16,
                backgroundColor: 'rgba(15, 23, 42, 0.92)',
                border: `1px solid ${d.color}66`,
                boxShadow: `0 12px 28px rgba(0,0,0,0.45)`,
                ...fadeSlide(frame, 60 + i * 14, fps, 26),
              }}
            >
              <div style={{ fontFamily: MONO, fontSize: 15, fontWeight: 700, color: d.color }}>{d.pages}</div>
              <div style={{ fontSize: 26, fontWeight: 800, color: '#F8FAFC', marginTop: 6 }}>{d.code}</div>
              <div style={{ fontSize: 16, color: '#94A3B8', marginTop: 4 }}>{d.role}</div>
            </div>
          ))}
        </div>
        <div
          style={{
            marginTop: 18,
            display: 'flex',
            justifyContent: 'space-between',
            fontFamily: MONO,
            fontSize: 18,
            color: '#94A3B8',
            ...fadeSlide(frame, 150, fps, 14),
          }}
        >
          <span>INPUT: Raw ECO + BOM CSV + Linker Script + C Firmware + 6 Official ST PDFs</span>
          <span style={{ color: '#38BDF8', fontWeight: 700 }}>
            SINGLE SAVANT 1.4 PASS · {u5TokensLabel} TOKENS
          </span>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* --------------------------------------------------------------------------
 * SCENE 2 (9 - 24s = 900f): Animated 3-Document Dependency Graph (U5M-03)
 * -------------------------------------------------------------------------- */
const Scene2DocGraph: React.FC<FilmProps> = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const line1 = interpolate(frame, [90, 190], [1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const line2 = interpolate(frame, [210, 320], [1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const line3 = interpolate(frame, [350, 460], [1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const pulse = Math.sin(frame * 0.14) * 0.5 + 0.5;

  return (
    <AbsoluteFill style={{ padding: '48px 86px 160px', justifyContent: 'space-between' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', ...fadeSlide(frame, 0, fps) }}>
        <div>
          <SceneBadge label="Flagship Breakthrough · U5M-03 Cross-Document Trap" color="#FBBF24" />
          <h2 style={{ margin: '14px 0 0', fontSize: 48, fontWeight: 800, color: '#FFFFFF', letterSpacing: '-0.03em' }}>
            Why Keyword Search Missed the Breaking Constraint
          </h2>
        </div>
        <div
          style={{
            padding: '14px 22px',
            borderRadius: 14,
            backgroundColor: 'rgba(15, 23, 42, 0.9)',
            border: '1px solid rgba(248, 113, 113, 0.55)',
            textAlign: 'right',
          }}
        >
          <div style={{ fontSize: 14, fontWeight: 700, color: '#F87171', letterSpacing: '0.08em' }}>
            10 / 10 NON-FULL BASELINES FAILED U5M-03
          </div>
          <div style={{ fontSize: 22, fontWeight: 700, color: '#F8FAFC', marginTop: 3 }}>
            0 / 10 Retrieved All Required PDFs
          </div>
        </div>
      </div>

      {/* Animated SVG Relationship Canvas */}
      <div style={{ position: 'relative', height: 610, width: '100%' }}>
        <svg
          width="1748"
          height="610"
          viewBox="0 0 1748 610"
          style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }}
        >
          {/* Connection C Firmware -> DS13737 (missed by RAG!) */}
          <path
            d="M 410 305 C 620 120, 740 120, 920 140"
            fill="none"
            stroke="#FBBF24"
            strokeWidth="4"
            strokeDasharray="680"
            strokeDashoffset={680 * line1}
          />
          {/* Connection C Firmware -> ES0499 */}
          <path
            d="M 410 305 C 620 305, 740 305, 920 305"
            fill="none"
            stroke="#F87171"
            strokeWidth="4"
            strokeDasharray="600"
            strokeDashoffset={600 * line2}
          />
          {/* Connection RM0456 -> Zephyr / Verifier */}
          <path
            d="M 410 305 C 620 490, 740 490, 920 475"
            fill="none"
            stroke="#38BDF8"
            strokeWidth="4"
            strokeDasharray="680"
            strokeDashoffset={680 * line3}
          />
          {/* Triangle closure connecting DS13737 + ES0499 + RM0456 */}
          <path
            d="M 1450 140 L 1450 475"
            fill="none"
            stroke="#34D399"
            strokeWidth="3.5"
            strokeDasharray="360"
            strokeDashoffset={360 * line3}
          />
        </svg>

        {/* Left Anchor Node: Unstructured ECO & C Firmware */}
        <div
          style={{
            position: 'absolute',
            left: 0,
            top: 165,
            width: 410,
            padding: 24,
            borderRadius: 18,
            backgroundColor: '#0F172A',
            border: '2px solid #38BDF8',
            boxShadow: '0 20px 50px rgba(0,0,0,0.6)',
            ...fadeSlide(frame, 10, fps),
          }}
        >
          <div style={{ fontSize: 13, fontWeight: 700, color: '#38BDF8', letterSpacing: '0.1em' }}>
            ECO FIRMWARE ARTIFACT
          </div>
          <div style={{ fontSize: 24, fontWeight: 800, color: '#FFFFFF', marginTop: 4 }}>
            main_telemetry.c (Rev U)
          </div>
          <pre
            style={{
              marginTop: 14,
              marginBottom: 0,
              padding: 14,
              borderRadius: 10,
              backgroundColor: '#020617',
              fontFamily: MONO,
              fontSize: 16,
              lineHeight: 1.5,
              color: '#E2E8F0',
              border: '1px solid rgba(148,163,184,0.2)',
            }}
          >
            {`PWR->VOSR = VOS_RANGE_4;\n// Low-power 0.9V mode\nOCTOSPI1_CLK = 40 MHz;\nWCCR.DQSE = 0; // SDR NOR`}
          </pre>
        </div>

        {/* Node 1: DS13737 (MISSED BY ALL 7 BASELINES) */}
        <div
          style={{
            position: 'absolute',
            left: 920,
            top: 30,
            width: 790,
            padding: '20px 24px',
            borderRadius: 18,
            backgroundColor: '#0F172A',
            border: `2px solid rgba(251, 191, 36, ${0.6 + 0.4 * pulse})`,
            boxShadow: '0 16px 40px rgba(251, 191, 36, 0.14)',
            ...fadeSlide(frame, 75, fps),
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontFamily: MONO, fontSize: 16, fontWeight: 700, color: '#FBBF24' }}>
              PDF 1 · DS13737 Rev 10 · p.286 Table 140 (Electrical Datasheet)
            </span>
            <span
              style={{
                padding: '4px 12px',
                borderRadius: 999,
                backgroundColor: 'rgba(239, 68, 68, 0.2)',
                border: '1px solid rgba(248, 113, 113, 0.6)',
                color: '#FCA5A5',
                fontSize: 14,
                fontWeight: 700,
              }}
            >
              MISSED BY 10 / 10 BASELINES
            </span>
          </div>
          <div style={{ fontSize: 22, fontWeight: 700, color: '#FFFFFF', marginTop: 8 }}>
            Voltage Range 4 cuts OCTOSPI max speed to <span style={{ color: '#FBBF24' }}>24 MHz</span> (40 MHz fails!)
          </div>
        </div>

        {/* Node 2: ES0499 */}
        <div
          style={{
            position: 'absolute',
            left: 920,
            top: 220,
            width: 790,
            padding: '20px 24px',
            borderRadius: 18,
            backgroundColor: '#0F172A',
            border: '2px solid rgba(248, 113, 113, 0.75)',
            ...fadeSlide(frame, 195, fps),
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontFamily: MONO, fontSize: 16, fontWeight: 700, color: '#F87171' }}>
              PDF 2 · ES0499 Rev 12 · §2.6.1 p.19 &amp; Table 3 p.3 (Silicon Errata)
            </span>
            <span style={{ fontSize: 14, fontWeight: 700, color: '#FCA5A5' }}>ACTIVE ON REV U (P)</span>
          </div>
          <div style={{ fontSize: 22, fontWeight: 700, color: '#FFFFFF', marginTop: 8 }}>
            Memory-mapped writes fail with <span style={{ color: '#F87171' }}>AHB Bus Error</span> unless{' '}
            <code>DQSE = 1</code>
          </div>
        </div>

        {/* Node 3: RM0456 + Independent Upstream Zephyr */}
        <div
          style={{
            position: 'absolute',
            left: 920,
            top: 410,
            width: 790,
            padding: '20px 24px',
            borderRadius: 18,
            backgroundColor: '#0F172A',
            border: '2px solid rgba(52, 211, 153, 0.75)',
            ...fadeSlide(frame, 320, fps),
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontFamily: MONO, fontSize: 16, fontWeight: 700, color: '#34D399' }}>
              PDF 3 · RM0456 p.1098 + Zephyr Upstream flash_stm32_ospi.c:1051
            </span>
            <span style={{ fontSize: 14, fontWeight: 700, color: '#6EE7B7' }}>INDEPENDENT CORROBORATION</span>
          </div>
          <div style={{ fontSize: 22, fontWeight: 700, color: '#FFFFFF', marginTop: 8 }}>
            <code>OCTOSPI1-&gt;WCCR (0x420D1580)</code> Bit 29 confirmed in official ST SVD &amp; Zephyr OSPI
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* --------------------------------------------------------------------------
 * SCENE 3 (24 - 41s = 1020f): Authentic App Footage & Highlighted ST PDFs
 * -------------------------------------------------------------------------- */
const Scene3EvidenceAndUI: React.FC<FilmProps> = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Phase 1 (0..420f): Real captured UI screen of Change Impact U5M-03 with slow camera pan/zoom
  // Phase 2 (420..1020f): Macro Ken Burns zoom onto Side-by-Side official amber-highlighted PDFs
  const showMacroPdfs = frame >= 380;
  const appScale = interpolate(frame, [0, 380], [1.0, 1.03], { extrapolateRight: 'clamp' });
  const appPanY = interpolate(frame, [0, 380], [0, -18], { extrapolateRight: 'clamp' });

  const pdfZoom1 = interpolate(frame, [380, 890], [1.0, 1.15], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const pdfPan1Y = interpolate(frame, [380, 890], [0, -75], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const pdfZoom2 = interpolate(frame, [380, 890], [1.0, 1.12], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });

  return (
    <AbsoluteFill style={{ padding: '44px 72px 160px', justifyContent: 'space-between' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', ...fadeSlide(frame, 0, fps) }}>
        <div>
          <SceneBadge
            label={showMacroPdfs ? 'L1 · Verbatim Official PDF Highlights' : 'Authentic Application · 7-Step Visual Evidence Chain'}
            color="#34D399"
          />
          <h2 style={{ margin: '10px 0 0', fontSize: 38, fontWeight: 800, color: '#FFFFFF' }}>
            {showMacroPdfs
              ? 'Every Finding Verified Word-for-Word on Official ST Pages'
              : 'Trace Every Decision Across Competing Methods in One View'}
          </h2>
        </div>
        <span style={{ fontFamily: MONO, fontSize: 16, color: '#94A3B8', whiteSpace: 'nowrap' }}>
          pypdfium2 exact substring check · zero-key static replay
        </span>
      </div>

      {!showMacroPdfs ? (
        <div
          style={{
            height: 675,
            borderRadius: 18,
            overflow: 'hidden',
            border: '2px solid rgba(56, 189, 248, 0.45)',
            boxShadow: '0 28px 80px rgba(0,0,0,0.65)',
            backgroundColor: '#FFFFFF',
          }}
        >
          <Img
            src={staticFile('screens/change_impact_u5m03.png')}
            style={{
              width: '100%',
              transform: `scale(${appScale}) translateY(${appPanY}px)`,
              transformOrigin: 'top center',
            }}
          />
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 24, height: 675 }}>
          {[
            {
              title: 'DS13737 p.286 · Table 140',
              sub: '24 MHz Voltage Range 4 Ceiling',
              src: 'crops/stm32u5_DS13737_p286_hl_d82a5b32.png',
              scale: pdfZoom1,
              panY: pdfPan1Y,
              border: '#FBBF24',
            },
            {
              title: 'ES0499 p.19 · Errata §2.6.1',
              sub: 'Memory-Mapped Write Error if DQSE=0',
              src: 'crops/stm32u5_ES0499_p19_hl_be727f66.png',
              scale: pdfZoom2,
              panY: 110,
              border: '#F87171',
            },
            {
              title: 'RM0456 p.1098 · OCTOSPI_WCCR',
              sub: 'Bit 29 DQSE Control Definition',
              src: 'crops/stm32u5_RM0456_p1098_hl.png',
              scale: pdfZoom2,
              panY: -120,
              border: '#38BDF8',
            },
          ].map((c, idx) => (
            <div
              key={c.title}
              style={{
                borderRadius: 16,
                backgroundColor: '#0F172A',
                border: `2px solid ${c.border}`,
                overflow: 'hidden',
                display: 'flex',
                flexDirection: 'column',
                ...fadeSlide(frame - 380, idx * 14, fps),
              }}
            >
              <div style={{ padding: '14px 18px', borderBottom: '1px solid rgba(148,163,184,0.2)' }}>
                <div style={{ fontFamily: MONO, fontSize: 16, fontWeight: 700, color: c.border }}>{c.title}</div>
                <div style={{ fontSize: 17, fontWeight: 600, color: '#F8FAFC', marginTop: 2 }}>{c.sub}</div>
              </div>
              <div style={{ flex: 1, overflow: 'hidden', backgroundColor: '#FFFFFF' }}>
                <Img
                  src={staticFile(c.src)}
                  style={{
                    width: '100%',
                    transform: `scale(${c.scale}) translateY(${c.panY}px)`,
                    transformOrigin: 'center center',
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </AbsoluteFill>
  );
};

/* --------------------------------------------------------------------------
 * SCENE 4 (41 - 54s = 780f): Hardware X-Ray, SVD Bitfields & C11 Probes
 * -------------------------------------------------------------------------- */
const Scene4HardwareXRay: React.FC<FilmProps> = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const fixedState = frame >= 360;
  const dqseVal = fixedState ? 1 : 0;

  return (
    <AbsoluteFill style={{ padding: '44px 76px 160px', justifyContent: 'space-between' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', ...fadeSlide(frame, 0, fps) }}>
        <div>
          <SceneBadge label="Hardware X-Ray · Official ARM CMSIS-SVD + C11 MMIO Probes" color="#A78BFA" />
          <h2 style={{ margin: '10px 0 0', fontSize: 38, fontWeight: 800, color: '#FFFFFF' }}>
            32-Bit Chip Register Maps &amp; Compiled Hardware Invariants
          </h2>
        </div>
        <div
          style={{
            padding: '10px 18px',
            borderRadius: 10,
            backgroundColor: fixedState ? 'rgba(16, 185, 129, 0.16)' : 'rgba(239, 68, 68, 0.16)',
            border: `1px solid ${fixedState ? '#34D399' : '#F87171'}`,
            fontFamily: MONO,
            fontSize: 17,
            fontWeight: 700,
            color: fixedState ? '#6EE7B7' : '#FCA5A5',
            whiteSpace: 'nowrap',
          }}
        >
          {fixedState ? 'PATCHED · EXIT 0 (11 / 11 RED → GREEN)' : 'PRE-FIX · EXIT 1 (2 REGISTER VIOLATIONS)'}
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1.1fr 0.9fr', gap: 28, height: 640 }}>
        {/* Left: Authentic Hardware X-Ray UI */}
        <div
          style={{
            borderRadius: 16,
            overflow: 'hidden',
            border: '1px solid rgba(167, 139, 250, 0.45)',
            backgroundColor: '#FFFFFF',
            boxShadow: '0 24px 60px rgba(0,0,0,0.55)',
            ...fadeSlide(frame, 12, fps),
          }}
        >
          <Img
            src={staticFile('screens/hardware_xray.png')}
            style={{ width: '100%', height: '100%', objectFit: 'contain', objectPosition: 'center top', backgroundColor: '#FFFFFF' }}
          />
        </div>

        {/* Right: Animated 32-bit OCTOSPI1_WCCR Bitfield + C11 Zig/Clang Trace */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          <div
            style={{
              padding: 22,
              borderRadius: 16,
              backgroundColor: '#0F172A',
              border: '1px solid rgba(56, 189, 248, 0.45)',
              ...fadeSlide(frame, 30, fps),
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: MONO, fontSize: 15, color: '#94A3B8' }}>
              <span>STM32U575.svd · OCTOSPI1-&gt;WCCR</span>
              <span style={{ color: '#38BDF8', fontWeight: 700 }}>0x420D1580</span>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(8, 1fr)', gap: 8, marginTop: 14 }}>
              {[31, 30, 29, 28, 27, 26, 25, 24].map((bit) => {
                const isDqse = bit === 29;
                const val = isDqse ? dqseVal : bit === 24 ? 1 : 0;
                return (
                  <div
                    key={bit}
                    style={{
                      padding: '10px 6px',
                      borderRadius: 10,
                      textAlign: 'center',
                      backgroundColor: isDqse
                        ? fixedState
                          ? 'rgba(16, 185, 129, 0.25)'
                          : 'rgba(239, 68, 68, 0.28)'
                        : '#020617',
                      border: `2px solid ${
                        isDqse ? (fixedState ? '#34D399' : '#F87171') : 'rgba(148,163,184,0.22)'
                      }`,
                    }}
                  >
                    <div style={{ fontSize: 12, fontFamily: MONO, color: '#94A3B8' }}>b{bit}</div>
                    <div style={{ fontSize: 22, fontWeight: 800, color: '#FFFFFF', margin: '2px 0' }}>{val}</div>
                    <div style={{ fontSize: 12, fontWeight: 700, color: isDqse ? (fixedState ? '#6EE7B7' : '#FCA5A5') : '#64748B' }}>
                      {isDqse ? 'DQSE' : bit === 24 ? 'DMODE' : 'Res'}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div
            style={{
              flex: 1,
              padding: 22,
              borderRadius: 16,
              backgroundColor: '#020617',
              border: `1px solid ${fixedState ? '#34D39966' : '#F8717166'}`,
              fontFamily: MONO,
              fontSize: 16,
              lineHeight: 1.55,
              color: '#E2E8F0',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              ...fadeSlide(frame, 60, fps),
            }}
          >
            <div>
              <div style={{ color: '#94A3B8', marginBottom: 10 }}>
                $ ziglang cc -std=c11 u5m03_octospi_range4_dqse.c
              </div>
              <div style={{ color: fixedState ? '#6EE7B7' : '#FCA5A5' }}>
                {fixedState
                  ? '[01] PWR->VOSR @ 0x4602080C -> Range 4, CLK=24MHz <= 24MHz [OK]'
                  : '[01] PWR->VOSR @ 0x4602080C -> Range 4, CLK=40MHz > 24MHz [FAIL: DS13737]'}
              </div>
              <div style={{ color: fixedState ? '#6EE7B7' : '#FCA5A5', marginTop: 8 }}>
                {fixedState
                  ? '[02] OCTOSPI1->WCCR @ 0x420D1580 -> DQSE=1 set [OK: ES0499 §2.6.1]'
                  : '[02] OCTOSPI1->WCCR @ 0x420D1580 -> DQSE=0 on write [FAIL: AHB ERROR]'}
              </div>
              <div style={{ marginTop: 18, fontWeight: 700, color: fixedState ? '#34D399' : '#F87171' }}>
                {fixedState
                  ? '> Assertion Verdict: PASS (Exit 0) — 11 / 11 Probes Green'
                  : '> Assertion Verdict: FAIL (Exit 1) — 2 Register Violations'}
              </div>
            </div>
            <div style={{ fontSize: 14, color: '#94A3B8', borderTop: '1px solid rgba(148,163,184,0.2)', paddingTop: 10 }}>
              *Scope Disclosure: Author-written C11 register simulation fixtures; NOT physical silicon validation.
            </div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* --------------------------------------------------------------------------
 * SCENE 5 (54 - 68s = 840f): Honest Empirical Proof Across 100+ Saved Runs
 * -------------------------------------------------------------------------- */
const Scene5Benchmarks: React.FC<FilmProps> = ({
  u5Pages,
  fullU5Supported,
  fullU5F1,
  fullU5Prec,
  fullU5ExactDec,
  bars,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  return (
    <AbsoluteFill style={{ padding: '44px 82px 158px', justifyContent: 'space-between' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', ...fadeSlide(frame, 0, fps) }}>
        <div>
          <SceneBadge label="Deterministic Zero-LLM-Judge Benchmarks" color="#38BDF8" />
          <h2 style={{ margin: '10px 0 0', fontSize: 38, fontWeight: 800, color: '#FFFFFF', whiteSpace: 'nowrap' }}>
            Full Context vs. 10 Baselines ({u5Pages.toLocaleString()}p STM32U5 Suite)
          </h2>
        </div>
        <div style={{ display: 'flex', gap: 12 }}>
          {[
            { k: 'SUPPORTED', v: fullU5Supported, c: '#34D399' },
            { k: 'EXACT-PAGE CITES', v: fullU5ExactDec, c: '#38BDF8' },
            { k: 'F1 / PREC (0/4 FP)', v: `${fullU5F1} / ${fullU5Prec}`, c: '#FBBF24' },
          ].map((m) => (
            <div
              key={m.k}
              style={{
                padding: '9px 15px',
                borderRadius: 12,
                backgroundColor: '#0F172A',
                border: `1px solid ${m.c}55`,
                whiteSpace: 'nowrap',
              }}
            >
              <div style={{ fontSize: 11, fontWeight: 700, color: m.c, letterSpacing: '0.08em' }}>{m.k}</div>
              <div style={{ fontSize: 21, fontWeight: 800, color: '#F8FAFC' }}>{m.v}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Animated Bar Chart */}
      <div
        style={{
          padding: '20px 26px',
          borderRadius: 18,
          backgroundColor: 'rgba(15, 23, 42, 0.92)',
          border: '1px solid rgba(148, 163, 184, 0.22)',
          display: 'flex',
          flexDirection: 'column',
          gap: 12,
        }}
      >
        {bars.map((b, i) => {
          const prog = spring({ frame: frame - (20 + i * 10), fps, config: { damping: 20, stiffness: 90 } });
          const w = Math.max(2, b.value * prog);
          return (
            <div key={b.label} style={{ display: 'grid', gridTemplateColumns: '360px 1fr 315px', gap: 18, alignItems: 'center' }}>
              <div>
                <div style={{ fontSize: 18, fontWeight: b.highlight ? 800 : 600, color: b.highlight ? '#38BDF8' : '#E2E8F0' }}>
                  {b.label}
                </div>
                <div style={{ fontSize: 13.5, color: '#94A3B8' }}>{b.sublabel}</div>
              </div>
              <div style={{ height: 24, borderRadius: 8, backgroundColor: '#020617', overflow: 'hidden', position: 'relative' }}>
                <div
                  style={{
                    height: '100%',
                    width: `${w}%`,
                    borderRadius: 8,
                    background: b.highlight
                      ? 'linear-gradient(90deg, #2563EB, #38BDF8)'
                      : b.zeroFail
                      ? '#EF4444'
                      : 'rgba(148, 163, 184, 0.55)',
                  }}
                />
              </div>
              <div style={{ fontFamily: MONO, fontSize: 16, fontWeight: 700, color: b.highlight ? '#6EE7B7' : '#CBD5E1', textAlign: 'right', whiteSpace: 'nowrap' }}>
                {b.value.toFixed(1)}% · F1 {b.f1.toFixed(3)} · {b.cites}
              </div>
            </div>
          );
        })}
      </div>

      {/* Honest Transparency Footer */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1fr 1fr',
          gap: 20,
          ...fadeSlide(frame, 180, fps),
        }}
      >
        <div style={{ padding: '16px 20px', borderRadius: 14, backgroundColor: '#0F172A', border: '1px solid rgba(52,211,153,0.4)' }}>
          <div style={{ fontSize: 15, fontWeight: 700, color: '#34D399' }}>
            Upstream Open-Source Corroboration (Zero-Hint Whole-Stack)
          </div>
          <div style={{ fontSize: 17, color: '#E2E8F0', marginTop: 4 }}>
            3 deep RM0456 findings (<code>U5-08/09</code> DMA SUSPF, <code>U5-10</code> VREFBUF ASV) independently match
            public <code>stm32u5xx-hal-driver</code> &amp; Zephyr commits — 0/4 RAG baselines found them.
          </div>
        </div>
        <div style={{ padding: '16px 20px', borderRadius: 14, backgroundColor: '#0F172A', border: '1px solid rgba(251,191,36,0.4)' }}>
          <div style={{ fontSize: 15, fontWeight: 700, color: '#FBBF24' }}>
            Verified Quote != Engineering Proof (512K Window &amp; Retrieval Scale)
          </div>
          <div style={{ fontSize: 17, color: '#E2E8F0', marginTop: 4 }}>
            Truncated 512K scored 95.5% valid PDF quotes yet <strong>0% supported discovery</strong>; on smaller 2,142p
            F4 suites iterative RAG stayed competitive, but collapsed when the suite grew to 4,183p.
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* --------------------------------------------------------------------------
 * SCENE 6 (68 - 79s = 660f): 6-Level Evidence Ladder & Closing Brand Slate
 * -------------------------------------------------------------------------- */
const Scene6Closing: React.FC<FilmProps> = ({ totalCorpusPages, totalRuns }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const ladder = [
    { lv: 'L1', name: 'Verbatim PDF Quotes', status: 'pypdfium2 + Amber Crops', c: '#34D399' },
    { lv: 'L2', name: 'Firmware Source Refs', status: 'Exact File & Line Match', c: '#34D399' },
    { lv: 'L3', name: 'ARM CMSIS-SVD Maps', status: '150 Register Schemas', c: '#34D399' },
    { lv: 'L4', name: 'Pre-Frozen Keys & HAL', status: 'Zero LLM Judge + Upstream', c: '#38BDF8' },
    { lv: 'L5', name: '11 Controlled C11 Probes', status: 'ziglang cc RED → GREEN', c: '#38BDF8' },
    { lv: 'L6', name: 'Physical Silicon Board', status: 'Not Tested (Disclosed)', c: '#94A3B8' },
  ];

  return (
    <AbsoluteFill style={{ padding: '54px 92px 160px', justifyContent: 'space-between' }}>
      <div style={{ textAlign: 'center', ...fadeSlide(frame, 0, fps) }}>
        <SceneBadge label="Honest Provenance · Zero-Key Offline Replay Ready" color="#34D399" />
        <h2 style={{ margin: '18px 0 0', fontSize: 66, fontWeight: 800, color: '#FFFFFF', letterSpacing: '-0.03em' }}>
          SiliconProof
        </h2>
        <p style={{ margin: '10px 0 0', fontSize: 28, color: '#CBD5E1' }}>
          One engineering change. Thousands of pages. Verified down to the register bit.
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gap: 16 }}>
        {ladder.map((l, idx) => (
          <div
            key={l.lv}
            style={{
              padding: '22px 18px',
              borderRadius: 16,
              backgroundColor: '#0F172A',
              border: `1.5px solid ${l.c}66`,
              ...fadeSlide(frame, 35 + idx * 14, fps),
            }}
          >
            <div style={{ fontFamily: MONO, fontSize: 18, fontWeight: 800, color: l.c }}>{l.lv}</div>
            <div style={{ fontSize: 20, fontWeight: 700, color: '#FFFFFF', marginTop: 8 }}>{l.name}</div>
            <div style={{ fontSize: 15, color: '#94A3B8', marginTop: 6 }}>{l.status}</div>
          </div>
        ))}
      </div>

      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          padding: '22px 28px',
          borderRadius: 16,
          backgroundColor: 'rgba(15, 23, 42, 0.9)',
          border: '1px solid rgba(56, 189, 248, 0.35)',
          ...fadeSlide(frame, 160, fps),
        }}
      >
        <div style={{ fontSize: 22, fontWeight: 700, color: '#F8FAFC' }}>
          Built with <span style={{ color: '#38BDF8' }}>SubQ Savant 1.4</span> · #BuiltWithSavant #contest
        </div>
        <div style={{ fontFamily: MONO, fontSize: 18, color: '#94A3B8' }}>
          {totalCorpusPages.toLocaleString()}p Corpus · {totalRuns} Saved Runs · Interactive Zero-Key Web App
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const SiliconProofFilm: React.FC<FilmProps> = (props) => {
  const { fps } = useVideoConfig();
  const s1 = Math.round(8.80 * fps);
  const s2 = Math.round((21.45 - 8.80) * fps);
  const s3 = Math.round((36.55 - 21.45) * fps);
  const s4 = Math.round((48.62 - 36.55) * fps);
  const s5 = Math.round((68.18 - 48.62) * fps);
  const s6 = 80 * fps - (s1 + s2 + s3 + s4 + s5);

  return (
    <AbsoluteFill
      style={{
        background: 'radial-gradient(circle at 25% 18%, #0F172A 0%, #050814 70%, #02040A 100%)',
        fontFamily: FONT,
      }}
    >
      {/* Subtle Blueprint Grid */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundImage:
            'linear-gradient(rgba(56, 189, 248, 0.05) 1px, transparent 1px), linear-gradient(90deg, rgba(56, 189, 248, 0.05) 1px, transparent 1px)',
          backgroundSize: '48px 48px',
        }}
      />

      {props.hasAudio ? <Audio src={staticFile('audio/narration_mix.wav')} /> : null}

      <Sequence from={0} durationInFrames={s1}>
        <Scene1Hook {...props} />
      </Sequence>
      <Sequence from={s1} durationInFrames={s2}>
        <Scene2DocGraph {...props} />
      </Sequence>
      <Sequence from={s1 + s2} durationInFrames={s3}>
        <Scene3EvidenceAndUI {...props} />
      </Sequence>
      <Sequence from={s1 + s2 + s3} durationInFrames={s4}>
        <Scene4HardwareXRay {...props} />
      </Sequence>
      <Sequence from={s1 + s2 + s3 + s4} durationInFrames={s5}>
        <Scene5Benchmarks {...props} />
      </Sequence>
      <Sequence from={s1 + s2 + s3 + s4 + s5} durationInFrames={s6}>
        <Scene6Closing {...props} />
      </Sequence>

      <Subtitles captions={props.captions} />
    </AbsoluteFill>
  );
};
