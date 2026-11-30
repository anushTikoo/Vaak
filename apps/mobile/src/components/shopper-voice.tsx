import { useEffect, useMemo, useState } from 'react';
import { Animated, Easing, Image, Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions, type GestureResponderEvent } from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';
import { SafeAreaView } from 'react-native-safe-area-context';

import type { CartData } from '@/services/api';

import type { OrderConfirmationKind } from './shop-context';
import { GlassSurface, VoiceWave } from './voice-surface';
import type { VoicePhase } from './voice-wave-types';

export const shopperColors = {
  paper: '#F4F7F2',
  ink: '#172E28',
  green: '#184C3F',
  brick: '#873B2E',
  line: '#CDDCD3',
  white: '#FFFFFF',
};

export const shopperFont = 'AtkinsonNext';

const money = (amount: number) => `₹${amount.toFixed(2)}`;
const cueArrow = require('@/assets/images/voice-cue-arrow.png');

interface ShopperVoiceProps {
  recording: boolean;
  assistantSpeaking: boolean;
  readLevel: () => number;
  busy: boolean;
  ready: boolean;
  cue?: string;
  reply: string;
  status: string;
  cart: CartData;
  paymentLink?: string;
  onMic: () => void;
  onPayment: () => void;
}

function ReplyQuote({ text, reducedMotion }: { text: string; reducedMotion: boolean }) {
  const characters = useMemo(() => typeof Intl.Segmenter === 'function'
    ? Array.from(new Intl.Segmenter().segment(text), ({ segment }) => segment)
    : Array.from(text), [text]);
  const [shown, setShown] = useState(0);
  const length = characters.length;
  useEffect(() => {
    if (reducedMotion) return;
    let next = 0;
    const timer = setInterval(() => {
      next++;
      setShown(next);
      if (next >= length) clearInterval(timer);
    }, Math.min(19, 3200 / length));
    return () => clearInterval(timer);
  }, [length, reducedMotion]);

  const count = reducedMotion ? length : shown;
  return (
    <View style={styles.quote} accessible accessibilityLabel={`Vaak said: ${text}`}>
      <Text aria-hidden style={styles.quoteTitle}>Vaak said</Text>
      {count === length ? <Text aria-hidden style={styles.quoteText}>“{text}”</Text> : (
        <View aria-hidden>
          <Text style={[styles.quoteText, styles.quoteMeasure]}>“{text}”</Text>
          <Text style={[styles.quoteText, styles.quoteReveal]}>“{characters.slice(0, count).join('')}</Text>
        </View>
      )}
    </View>
  );
}

const orderSuccessCopy = {
  demo: { title: 'Simulated order placed', body: 'No payment or delivery.' },
  live: { title: 'Order placed on Zepto', body: 'Payment confirmed.' },
  cod: { title: 'Order placed on Zepto', body: 'Pay cash when it arrives.' },
};

export function OrderSuccess({ kind, top, onDismiss }: { kind: OrderConfirmationKind; top: number; onDismiss: () => void }) {
  const reducedMotion = useReducedMotion();
  const [enter] = useState(() => new Animated.Value(0));
  const [tick] = useState(() => new Animated.Value(0));
  useEffect(() => {
    const timeout = setTimeout(onDismiss, 5000);
    return () => clearTimeout(timeout);
  }, [onDismiss]);
  useEffect(() => {
    if (reducedMotion) return;
    const animation = Animated.parallel([
      Animated.timing(enter, { toValue: 1, duration: 360, easing: Easing.out(Easing.cubic), useNativeDriver: true }),
      Animated.spring(tick, { toValue: 1, delay: 180, tension: 112, friction: 7, useNativeDriver: true }),
    ]);
    animation.start();
    return () => animation.stop();
  }, [enter, tick, reducedMotion]);
  return (
    <Animated.View style={[styles.success, { top }, !reducedMotion && {
      opacity: enter,
      transform: [{ translateY: enter.interpolate({ inputRange: [0, 1], outputRange: [-105, 0] }) }],
    }]}>
      <Animated.View aria-hidden style={[styles.successIcon, !reducedMotion && { transform: [{ scale: tick }] }]}>
        <View style={styles.check} />
      </Animated.View>
      <View style={styles.successCopy} accessibilityRole="alert" accessibilityLiveRegion="polite">
        <Text style={styles.successTitle}>{orderSuccessCopy[kind].title}</Text>
        <Text style={styles.successBody}>{orderSuccessCopy[kind].body}</Text>
      </View>
      <Pressable accessibilityRole="button" accessibilityLabel="Dismiss confirmation" onPress={onDismiss}
        style={({ pressed }) => [styles.dismiss, pressed && styles.dismissPressed]}>
        <Text style={styles.dismissText}>×</Text>
      </Pressable>
    </Animated.View>
  );
}

export function ShopperVoice({
  recording, assistantSpeaking, readLevel, busy, ready, cue, reply, status, cart, paymentLink,
  onMic, onPayment,
}: ShopperVoiceProps) {
  const reducedMotion = useReducedMotion();
  const { width } = useWindowDimensions();
  const compact = width < 600;
  const [focused, setFocused] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [pressed, setPressed] = useState(false);
  const [pulse, setPulse] = useState(0);
  const micSize = compact ? Math.min(196, width - 110) : 258;
  const [contact, setContact] = useState({ x: micSize / 2, y: micSize / 2 });
  const phase: VoicePhase = busy ? 'working' : recording ? 'listening' : assistantSpeaking ? 'speaking' : 'idle';
  const micLabel = busy ? 'Checking your request…' : recording ? 'Tap to finish' : 'Tap to speak';
  const disabled = !ready || busy || Boolean(paymentLink);
  const showCart = cart.items.length > 0 && !paymentLink;
  const [pressScale] = useState(() => new Animated.Value(1));
  useEffect(() => {
    if (reducedMotion) return;
    const response = Animated.spring(pressScale, {
      toValue: disabled ? 1 : pressed ? 0.925 : hovered ? 1.025 : 1,
      stiffness: 425, damping: 25, mass: 0.7, useNativeDriver: true,
    });
    response.start();
    return () => response.stop();
  }, [disabled, hovered, pressScale, pressed, reducedMotion]);

  function beginPress({ nativeEvent }: GestureResponderEvent) {
    const localPosition = (offset: number) => Number.isFinite(offset)
      ? Math.max(0, Math.min(micSize, offset))
      : micSize / 2;
    setContact({ x: localPosition(nativeEvent.locationX), y: localPosition(nativeEvent.locationY) });
    setPressed(true);
  }

  return (
    <SafeAreaView edges={['left', 'right']} style={styles.page}>
      <View style={styles.announcement} accessibilityLiveRegion="polite">
        <Text>{reply ? `Vaak said: ${reply}` : ''}</Text>
      </View>
      <ScrollView showsVerticalScrollIndicator={showCart} contentContainerStyle={[styles.scroll, compact && styles.compactScroll]}>
        <View style={styles.content}>
          <View style={[styles.voice, compact && styles.compactVoice]}>
            <Text accessibilityRole="header" style={[styles.title, compact && styles.compactTitle]}>Shop by voice</Text>
            <View style={[styles.soundstage, compact && styles.compactStage]}>
              <VoiceWave phase={phase} readLevel={readLevel} reducedMotion={reducedMotion} />
              <View>
                <Animated.View style={{ transform: [{ scale: pressScale }] }}>
                  <Pressable
                    accessibilityRole="button"
                    accessibilityLabel={micLabel}
                    accessibilityState={{ busy, disabled }}
                    disabled={disabled}
                    onPress={() => {
                      if (!reducedMotion) setPulse((count) => count + 1);
                      onMic();
                    }}
                    onPressIn={beginPress}
                    onPressOut={() => setPressed(false)}
                    onHoverIn={() => setHovered(true)}
                    onHoverOut={() => setHovered(false)}
                    onFocus={() => setFocused(true)}
                    onBlur={() => setFocused(false)}
                    style={[styles.mic, { width: micSize }, focused && styles.micFocused]}>
                    <GlassSurface phase={phase} pressed={pressed} pulse={pulse} contact={contact} />
                    <View aria-hidden pointerEvents="none" style={styles.glyph}>
                      {recording && !busy ? <View style={styles.stop} /> : (
                        <>
                          <View style={styles.micCapsule} />
                          <View style={styles.micCradle} />
                          <View style={styles.micStem} />
                          <View style={styles.micFoot} />
                        </>
                      )}
                    </View>
                  </Pressable>
                </Animated.View>
                {phase === 'idle' && !disabled && (
                  <View pointerEvents="none" aria-hidden style={StyleSheet.absoluteFill}>
                    <Image source={cueArrow} style={[styles.cueArrow, styles.leftArrow, styles.lowerArrow]} />
                    <Image source={cueArrow} style={[styles.cueArrow, styles.rightArrow, styles.lowerArrow, styles.flipHorizontal]} />
                    <Image source={cueArrow} style={[styles.cueArrow, styles.leftArrow, styles.upperArrow, styles.flipVertical]} />
                    <Image source={cueArrow} style={[styles.cueArrow, styles.rightArrow, styles.upperArrow, styles.flipBoth]} />
                  </View>
                )}
              </View>
            </View>
            <View style={styles.voiceCopy}>
              {phase !== 'idle' && (
                <Text accessibilityLiveRegion="polite" style={[styles.micLabel, phase === 'speaking' && styles.speaking]}>
                  {phase === 'speaking' ? 'Vaak is speaking' : micLabel}
                </Text>
              )}
              {!paymentLink && <Text style={styles.cue}>
                {busy ? 'One moment while Vaak checks.' : recording ? 'Listening to you…' :
                  phase === 'speaking' ? 'Tap the microphone to speak.' :
                  cue ? `Say “${cue}”` : 'Try saying “Add one litre of milk.”'}
              </Text>}
            </View>
          </View>

          {!!reply && <ReplyQuote key={reply} text={reply} reducedMotion={reducedMotion} />}

          {showCart && (
            <View style={styles.cart}>
              <Text accessibilityRole="header" style={styles.heading}>Your cart</Text>
              {cart.items.map((item) => (
                <View key={item.id} style={styles.row}>
                  <View style={styles.line}>
                    <View style={styles.item}>
                      <Text style={styles.label}>{item.name}</Text>
                      <Text style={styles.body}>
                        {item.pack_size ? `${item.pack_size} · ` : ''}Qty {item.quantity}
                      </Text>
                    </View>
                    <Text style={styles.label}>{money(item.total_price)}</Text>
                  </View>
                </View>
              ))}
              <View style={styles.line}>
                <Text style={styles.label}>Items subtotal</Text>
                <Text style={styles.label}>{money(cart.subtotal)}</Text>
              </View>
            </View>
          )}

          {!!status && <Text accessibilityLiveRegion="polite" style={styles.status}>{status}</Text>}
          {!!paymentLink && (
            <Pressable accessibilityRole="link" onPress={onPayment} style={styles.action}>
              <Text style={styles.actionText}>Open Zepto payment</Text>
            </Pressable>
          )}
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: shopperColors.paper, overflow: 'hidden' },
  announcement: { position: 'absolute', width: 1, height: 1, overflow: 'hidden' },
  scroll: { alignItems: 'center', paddingHorizontal: 32, paddingTop: 20, paddingBottom: 52 },
  compactScroll: { paddingHorizontal: 16, paddingTop: 12, paddingBottom: 36 },
  content: { width: '100%', maxWidth: 900, gap: 24 },
  voice: {
    alignItems: 'center', paddingHorizontal: 28, paddingTop: 38, paddingBottom: 36, gap: 10,
    borderRadius: 32, backgroundColor: '#FCFEFB', borderWidth: 1, borderColor: shopperColors.line,
    boxShadow: '0 14px 42px #163F3010',
  },
  compactVoice: { borderRadius: 26, paddingHorizontal: 12, paddingTop: 27, paddingBottom: 26 },
  title: { fontFamily: shopperFont, color: shopperColors.ink, fontSize: 36, lineHeight: 43, letterSpacing: -1, fontWeight: '700', textAlign: 'center' },
  compactTitle: { fontSize: 28, lineHeight: 34, letterSpacing: -0.5 },
  soundstage: { width: '100%', height: 294, alignItems: 'center', justifyContent: 'center' },
  compactStage: { height: 224 },
  mic: { aspectRatio: 1, borderRadius: 140, alignItems: 'center', justifyContent: 'center' },
  micFocused: { boxShadow: '0 0 0 4px #FCFEFB, 0 0 0 7px #216753' },
  cueArrow: { position: 'absolute', width: 30, height: 25, opacity: 0.8 },
  leftArrow: { left: -28 },
  rightArrow: { right: -28 },
  lowerArrow: { bottom: 0 },
  upperArrow: { top: 0 },
  flipHorizontal: { transform: [{ scaleX: -1 }] },
  flipVertical: { transform: [{ scaleY: -1 }] },
  flipBoth: { transform: [{ scaleX: -1 }, { scaleY: -1 }] },
  voiceCopy: { minHeight: 64, alignItems: 'center', gap: 6, paddingHorizontal: 8 },
  micLabel: { fontFamily: shopperFont, color: shopperColors.ink, fontSize: 24, lineHeight: 29, fontWeight: '700', textAlign: 'center' },
  speaking: { color: shopperColors.green },
  glyph: { width: 50, height: 58, alignItems: 'center', justifyContent: 'center' },
  micCapsule: { position: 'absolute', top: 2, width: 20, height: 32, borderRadius: 11, backgroundColor: '#123E33' },
  micCradle: {
    position: 'absolute', top: 16, width: 36, height: 27, borderColor: '#123E33',
    borderWidth: 4, borderTopWidth: 0, borderBottomLeftRadius: 18, borderBottomRightRadius: 18,
  },
  micStem: { position: 'absolute', top: 42, width: 4, height: 10, backgroundColor: '#123E33' },
  micFoot: { position: 'absolute', top: 50, width: 18, height: 4, borderRadius: 2, backgroundColor: '#123E33' },
  stop: { width: 29, height: 29, borderRadius: 7, backgroundColor: '#123E33' },
  cue: { fontFamily: shopperFont, color: '#456458', fontSize: 18, lineHeight: 24, textAlign: 'center' },
  quote: { padding: 22, borderRadius: 22, backgroundColor: '#E5F0E8', borderWidth: 1, borderColor: '#D2E2D6' },
  quoteTitle: { fontFamily: shopperFont, color: shopperColors.green, fontSize: 16, fontWeight: '700', marginBottom: 8 },
  quoteText: { fontFamily: shopperFont, color: shopperColors.ink, fontSize: 21, lineHeight: 29 },
  quoteMeasure: { opacity: 0 },
  quoteReveal: { position: 'absolute', top: 0, left: 0, right: 0 },
  body: { fontFamily: shopperFont, color: '#456458', fontSize: 18, lineHeight: 24 },
  label: { fontFamily: shopperFont, color: shopperColors.ink, fontSize: 18, fontWeight: '700' },
  heading: { fontFamily: shopperFont, color: shopperColors.ink, fontSize: 26, fontWeight: '700' },
  cart: { gap: 16, borderWidth: 1, borderColor: shopperColors.line, padding: 22, borderRadius: 22, backgroundColor: '#FCFEFB' },
  row: { paddingBottom: 14, borderBottomWidth: 1, borderColor: shopperColors.line },
  line: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12 },
  item: { flex: 1, minWidth: 0 },
  action: { minHeight: 52, alignItems: 'center', justifyContent: 'center', backgroundColor: shopperColors.green, padding: 12, borderRadius: 15 },
  actionText: { fontFamily: shopperFont, color: shopperColors.white, fontSize: 19, fontWeight: '700', textAlign: 'center' },
  status: { fontFamily: shopperFont, color: shopperColors.ink, fontSize: 19, fontWeight: '700' },
  success: {
    position: 'absolute', alignSelf: 'center', width: '92%', maxWidth: 460, zIndex: 20,
    flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 86, paddingVertical: 12,
    paddingLeft: 14, paddingRight: 8, backgroundColor: '#184C3F', borderRadius: 22,
    borderColor: '#4E8F79', borderWidth: 1, boxShadow: '0 12px 30px #103D3350',
  },
  successIcon: { width: 42, height: 42, borderRadius: 21, backgroundColor: '#B8EDD3', alignItems: 'center', justifyContent: 'center' },
  check: { width: 12, height: 21, borderBottomWidth: 3, borderRightWidth: 3, borderColor: '#16523F', transform: [{ translateY: -2 }, { rotate: '44deg' }] },
  successCopy: { flex: 1 },
  successTitle: { fontFamily: shopperFont, color: '#FFFFFF', fontSize: 20, lineHeight: 24, fontWeight: '700' },
  successBody: { fontFamily: shopperFont, color: '#CBF1DD', fontSize: 16, lineHeight: 22 },
  dismiss: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: '#FFFFFF1C' },
  dismissPressed: { opacity: 0.75 },
  dismissText: { color: '#FFFFFF', fontSize: 24 },
});
