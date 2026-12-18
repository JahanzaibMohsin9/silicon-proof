import React from 'react';
import { interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { CaptionSegment } from './types';

export const Subtitles: React.FC<{ captions: CaptionSegment[] }> = ({ captions }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;

  const active = captions.find((c) => t >= c.startSec && t <= c.endSec);
  if (!active) return null;

  const fadeIn = interpolate(t, [active.startSec, active.startSec + 0.14], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const fadeOut = interpolate(t, [active.endSec - 0.14, active.endSec], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const opacity = Math.min(fadeIn, fadeOut);
  const translateY = interpolate(t, [active.startSec, active.startSec + 0.14], [8, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <div
      style={{
        position: 'absolute',
        bottom: 24,
        left: 0,
        right: 0,
        display: 'flex',
        justifyContent: 'center',
        pointerEvents: 'none',
        opacity,
        transform: `translateY(${translateY}px)`,
        zIndex: 50,
      }}
    >
      <div
        style={{
          maxWidth: 1380,
          padding: '10px 24px',
          borderRadius: 12,
          backgroundColor: 'rgba(10, 15, 29, 0.90)',
          border: '1px solid rgba(148, 163, 184, 0.28)',
          boxShadow: '0 12px 32px rgba(0, 0, 0, 0.45)',
          color: '#F8FAFC',
          fontFamily: "'Inter', 'Segoe UI', system-ui, sans-serif",
          fontSize: 25,
          fontWeight: 500,
          lineHeight: 1.38,
          letterSpacing: '-0.01em',
          textAlign: 'center',
        }}
      >
        {active.text}
      </div>
    </div>
  );
};
