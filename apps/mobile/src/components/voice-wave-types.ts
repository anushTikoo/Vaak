export type VoicePhase = 'idle' | 'listening' | 'speaking' | 'working';

export interface VoiceWaveProps {
  phase: VoicePhase;
  readLevel: () => number;
  reducedMotion: boolean;
}

export interface GlassSurfaceProps {
  phase: VoicePhase;
  pressed: boolean;
  pulse: number;
  contact: { x: number; y: number };
}

export const waveColors: Record<VoicePhase, string> = {
  idle: '#89A79B',
  listening: '#953876',
  speaking: '#087C6B',
  working: '#567F72',
};
