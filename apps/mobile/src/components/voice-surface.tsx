import { useEffect, useState } from 'react';
import { Animated, StyleSheet, View } from 'react-native';

import { GlassSurfaceProps, VoiceWaveProps, waveColors } from './voice-wave-types';

export function VoiceWave({ phase, readLevel, reducedMotion }: VoiceWaveProps) {
  const [height] = useState(() => new Animated.Value(2));
  const active = phase === 'listening' || phase === 'speaking';
  useEffect(() => {
    height.setValue(active && reducedMotion ? 5 : 2);
    if (!active || reducedMotion) return;
    const interval = setInterval(() => height.setValue(2 + readLevel() * 13), 80);
    return () => clearInterval(interval);
  }, [active, height, readLevel, reducedMotion]);
  return (
    <View pointerEvents="none" style={styles.track} aria-hidden>
      <Animated.View style={{ height, backgroundColor: waveColors[phase], opacity: 0.6, borderRadius: 10 }} />
    </View>
  );
}

const glassTints = {
  idle: { backgroundColor: '#DDA8D7', borderRightColor: '#AE79A7', borderBottomColor: '#965988' },
  listening: { backgroundColor: '#E4AFD3', borderRightColor: '#B277AA', borderBottomColor: '#9B5089' },
  speaking: { backgroundColor: '#58D3AE', borderRightColor: '#70AF9E', borderBottomColor: '#4C8C7C' },
  working: { backgroundColor: '#B8E5D3', borderRightColor: '#70AF9E', borderBottomColor: '#4C8C7C' },
};

export function GlassSurface({ phase, pressed }: GlassSurfaceProps) {
  return (
    <View pointerEvents="none" aria-hidden style={[styles.glass, glassTints[phase]]}>
      <View style={[styles.highlight, pressed && styles.pressedHighlight]} />
    </View>
  );
}

const styles = StyleSheet.create({
  track: { ...StyleSheet.absoluteFill, justifyContent: 'center' },
  glass: {
    ...StyleSheet.absoluteFill, borderRadius: 140, borderWidth: 2,
    borderTopColor: '#FFFFFF', borderLeftColor: '#EDFFF8', borderRightColor: '#70AF9E',
    borderBottomColor: '#4C8C7C', boxShadow: '0 12px 23px #20584838, inset 0 0 18px #FFFFFFB0',
  },
  highlight: { position: 'absolute', top: '10%', left: '18%', width: '53%', height: '26%', borderRadius: 60, backgroundColor: '#FFFFFF58', transform: [{ rotate: '-20deg' }] },
  pressedHighlight: { backgroundColor: '#FFFFFF88' },
});
