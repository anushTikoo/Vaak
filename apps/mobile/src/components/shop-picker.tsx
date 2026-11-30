import { useEffect, useState } from 'react';
import { Animated, Easing, Image, Pressable, StyleSheet, Text, View, type ImageSourcePropType } from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';
import { SafeAreaView } from 'react-native-safe-area-context';

import type { ShopStatus } from '@/services/api';

import { shopperColors, shopperFont } from './shopper-voice';

const zeptoIcon = require('@/assets/images/zepto-z.png');
const demoIcon = require('@/assets/images/demo-storefront.png');
const demoHint = 'Shop without placing a real order.';

interface ShopPickerProps {
  status: ShopStatus;
  compact: boolean;
  working: boolean;
  connecting: boolean;
  connectionWarning: string;
  readyToConnect: boolean;
  onConnect: () => void;
  onDemo: () => void;
}

export function ShopPicker({
  status, compact, working, connecting, connectionWarning, readyToConnect, onConnect, onDemo,
}: ShopPickerProps) {
  const reducedMotion = useReducedMotion();
  const [entered] = useState(() => new Animated.Value(0));
  const [showWarning, setShowWarning] = useState(false);
  const unavailable = !status.zepto_available;
  const setupWarning = status.sarvam_configured
    ? 'Zepto unavailable. The Zepto connection hasn’t been set up.'
    : 'Zepto unavailable. The Sarvam API key is missing. Voice shopping on Zepto needs Sarvam AI.';
  const warning = showWarning && unavailable ? setupWarning : connectionWarning;
  let zeptoLabel = 'Connect to Zepto';
  if (connecting) zeptoLabel = 'Connecting to Zepto…';
  else if (status.zepto_connected && !unavailable) zeptoLabel = 'Shop on Zepto';
  else if (readyToConnect) zeptoLabel = 'Continue to Zepto';

  useEffect(() => {
    if (reducedMotion) return;
    const entrance = Animated.timing(entered, {
      toValue: 1, duration: 250, easing: Easing.out(Easing.cubic), useNativeDriver: true,
    });
    entrance.start();
    return () => entrance.stop();
  }, [entered, reducedMotion]);

  return (
    <Animated.View style={[styles.card, !reducedMotion && {
      opacity: entered,
      transform: [{ translateY: entered.interpolate({ inputRange: [0, 1], outputRange: [-32, 0] }) }],
    }]}>
      <SafeAreaView edges={['bottom']} style={styles.sheet}>
        <Text accessibilityRole="header" style={[styles.title, compact && styles.compactTitle]}>Choose your shop</Text>
        <View style={styles.option}>
          <ShopButton
            label={zeptoLabel}
            icon={zeptoIcon}
            unavailable={unavailable}
            disabled={working || connecting}
            reducedMotion={reducedMotion}
            onPress={() => {
              if (unavailable) setShowWarning(true);
              else onConnect();
            }}
          />
          {warning !== '' && (
            <Text accessibilityRole="alert" style={[styles.description, styles.warning]}>{warning}</Text>
          )}
        </View>
        <ShopButton label="Use Demo Shop" icon={demoIcon} demo disabled={working}
          reducedMotion={reducedMotion} onPress={onDemo} />
      </SafeAreaView>
    </Animated.View>
  );
}

function ShopButton({ label, icon, demo, unavailable, disabled, reducedMotion, onPress }: {
  label: string;
  icon: ImageSourcePropType;
  demo?: boolean;
  unavailable?: boolean;
  disabled: boolean;
  reducedMotion: boolean;
  onPress: () => void;
}) {
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const [pressed, setPressed] = useState(false);
  const [showTouchHint, setShowTouchHint] = useState(false);
  const [motion] = useState(() => new Animated.Value(0));
  const secondary = demo || unavailable;
  const showHint = demo && !disabled && (hovered || focused || showTouchHint);

  useEffect(() => {
    if (reducedMotion) return;
    const animation = Animated.timing(motion, {
      toValue: disabled ? 0 : pressed ? -1 : hovered ? 1 : 0,
      duration: 150, easing: Easing.out(Easing.cubic), useNativeDriver: true,
    });
    animation.start();
    return () => animation.stop();
  }, [disabled, hovered, motion, pressed, reducedMotion]);

  return (
    <Animated.View style={!reducedMotion && { transform: [
      { translateY: motion.interpolate({ inputRange: [-1, 0, 1], outputRange: [0, 0, -2] }) },
      { scale: motion.interpolate({ inputRange: [-1, 0, 1], outputRange: [0.98, 1, 1.01] }) },
    ] }}>
      <Pressable
        accessibilityRole="button"
        accessibilityHint={demo ? demoHint : undefined}
        disabled={disabled}
        style={[styles.button, demo && styles.demoButton, unavailable && styles.unavailable, focused && styles.focused]}
        onHoverIn={() => setHovered(true)}
        onHoverOut={() => setHovered(false)}
        onFocus={() => setFocused(true)}
        onBlur={() => {
          setFocused(false);
          setShowTouchHint(false);
        }}
        onPressIn={() => setPressed(true)}
        onPressOut={() => setPressed(false)}
        onLongPress={demo ? () => setShowTouchHint(true) : undefined}
        onPress={() => {
          setShowTouchHint(false);
          onPress();
        }}>
        <Image source={icon} style={styles.icon} aria-hidden />
        <Text style={[styles.buttonText, secondary && styles.secondaryLabel]}>{label}</Text>
        <Animated.Text aria-hidden style={[styles.arrow, secondary && styles.secondaryLabel, !reducedMotion && {
          transform: [{ translateX: motion.interpolate({ inputRange: [-1, 0, 1], outputRange: [-5, -5, 0] }) }],
        }]}>→</Animated.Text>
      </Pressable>
      {showHint && (
        <View pointerEvents="none" aria-hidden style={styles.tooltip}>
          <Text style={styles.tooltipText}>{demoHint}</Text>
        </View>
      )}
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  card: { width: '100%', maxWidth: 510 },
  sheet: {
    gap: 22, padding: 26, borderRadius: 26, borderColor: shopperColors.line,
    borderWidth: 1, backgroundColor: '#FCFEFB', boxShadow: '0 15px 40px #163F3013',
  },
  title: { fontFamily: shopperFont, color: shopperColors.ink, fontSize: 21, lineHeight: 26, fontWeight: '700', textAlign: 'left' },
  compactTitle: { fontSize: 18, lineHeight: 23 },
  option: { gap: 7 },
  description: { fontFamily: shopperFont, color: '#456458', fontSize: 13, lineHeight: 18, textAlign: 'left' },
  warning: { color: '#805700' },
  button: {
    flexDirection: 'row', alignItems: 'center', gap: 11, minHeight: 70, paddingHorizontal: 14, paddingVertical: 12,
    borderRadius: 15, borderWidth: 1, backgroundColor: shopperColors.green, borderColor: shopperColors.green,
  },
  demoButton: { backgroundColor: '#EAF3EB', borderColor: '#B8D1C4' },
  unavailable: { backgroundColor: '#EDF0EE', borderColor: '#CCD6D0' },
  focused: { boxShadow: '0 0 0 2px #FCFEFB, 0 0 0 4px #216753' },
  icon: { width: 28, height: 28, borderRadius: 6 },
  buttonText: { fontFamily: shopperFont, color: '#FFFFFF', fontSize: 22, lineHeight: 27, fontWeight: '700', flex: 1 },
  secondaryLabel: { color: shopperColors.green },
  arrow: { color: '#FFFFFF', marginLeft: 'auto', fontSize: 23, lineHeight: 27, fontWeight: '700' },
  tooltip: {
    position: 'absolute', bottom: '100%', left: 0, marginBottom: 6, maxWidth: '100%',
    paddingVertical: 6, paddingHorizontal: 10, borderRadius: 8, backgroundColor: shopperColors.ink,
  },
  tooltipText: { fontFamily: shopperFont, color: '#FFFFFF', fontSize: 13, lineHeight: 18 },
});
