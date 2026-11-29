import { useEffect, useRef, type CSSProperties } from 'react';

import { GlassSurfaceProps, VoiceWaveProps, waveColors } from './voice-wave-types';
import styles from './voice-surface.module.css';

export function GlassSurface({ phase, pressed, pulse, contact }: GlassSurfaceProps) {
  const position = { '--contact-x': `${contact.x}px`, '--contact-y': `${contact.y}px` } as CSSProperties;
  return (
    <div aria-hidden="true" className={styles.glass} data-phase={phase} data-pressed={pressed} style={position}>
      {pulse > 0 && !pressed && <div key={pulse} className={styles.ripple} />}
    </div>
  );
}

export function VoiceWave({ phase, readLevel, reducedMotion }: VoiceWaveProps) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const meter = useRef(readLevel);
  useEffect(() => { meter.current = readLevel; }, [readLevel]);

  useEffect(() => {
    const element = canvas.current;
    const context = element?.getContext('2d');
    if (!element || !context) return;
    const active = phase !== 'idle';
    let frame = 0;
    let width = 0;
    let height = 0;
    let level = 0;

    const draw = (time: number) => {
      context.clearRect(0, 0, width, height);
      const measured = phase === 'working' ? 0.17 : meter.current();
      level = reducedMotion ? (active ? 0.24 : 0) : level + (measured - level) * 0.22;
      const amplitude = active ? level * Math.min(41, width * 0.105) : 0;
      const clock = reducedMotion ? 0 : time / 1000;
      // Two travelling harmonics follow the measured envelope and taper into the rim.
      for (let layer = 0; layer < 2; layer++) {
        if (!layer || amplitude > 1) {
          context.beginPath();
          for (let i = 0; i <= 144; i++) {
            const t = i / 144;
            const edge = Math.sin(Math.PI * t);
            const distance = Math.abs(t - 0.5);
            const wave = Math.sin(58 * distance - 9 * clock + layer * 1.3)
              + 0.34 * Math.sin(112 * distance - 13 * clock + layer);
            const y = height / 2 + wave * edge * amplitude * (layer ? 0.62 : 1);
            if (i === 0) context.moveTo(0, y);
            else context.lineTo(t * width, y);
          }
          context.strokeStyle = waveColors[phase];
          context.lineWidth = layer ? 1.3 : 2.2;
          context.globalAlpha = layer ? 0.32 : active ? 0.88 : 0.45;
          context.stroke();
        }
      }
      if (active && !reducedMotion) frame = requestAnimationFrame(draw);
    };

    const resize = () => {
      cancelAnimationFrame(frame);
      width = element.clientWidth;
      height = element.clientHeight;
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      element.width = Math.round(width * ratio);
      element.height = Math.round(height * ratio);
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      draw(performance.now());
    };
    const observer = new ResizeObserver(resize);
    observer.observe(element);
    resize();
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
    };
  }, [phase, reducedMotion]);

  return <canvas ref={canvas} className={styles.wave} aria-hidden="true" data-phase={phase} />;
}
