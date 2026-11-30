import { DarkTheme, DefaultTheme, ThemeProvider, usePathname, useRootNavigationState, useRouter } from 'expo-router';
import { useFonts } from 'expo-font';
import * as SplashScreen from 'expo-splash-screen';
import * as WebBrowser from 'expo-web-browser';
import { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Animated, Easing, Image, Platform, Pressable, ScrollView, StyleSheet, Text, View, useColorScheme, useWindowDimensions } from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';

import { AnimatedSplashOverlay } from '@/components/animated-icon';
import AppTabs from '@/components/app-tabs';
import { DeveloperModeContext } from '@/components/developer-mode';
import { DemoOrderContext, ShopContext, type OrderConfirmationKind } from '@/components/shop-context';
import { ShopPicker } from '@/components/shop-picker';
import { OrderSuccess, shopperColors, shopperFont } from '@/components/shopper-voice';
import { CheckoutResponse, ShopStatus, VaakApi } from '@/services/api';

SplashScreen.preventAutoHideAsync();

export default function TabLayout() {
  const colorScheme = useColorScheme();
  const router = useRouter();
  const pathname = usePathname();
  const navigationReady = Boolean(useRootNavigationState()?.key);
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const compact = width < 600;
  const reducedMotion = useReducedMotion();
  useFonts({ [shopperFont]: require('@/assets/fonts/AtkinsonHyperlegibleNext.ttf') });
  const [developerMode, setDeveloperMode] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const [togglePressed, setTogglePressed] = useState(false);
  const [thumbPosition] = useState(() => new Animated.Value(0));
  const [toggleScale] = useState(() => new Animated.Value(1));
  const [changeShopArrow] = useState(() => new Animated.Value(0));
  const [demoOrder, setDemoOrder] = useState<CheckoutResponse>();
  const [confirmation, setConfirmation] = useState<{ kind: OrderConfirmationKind; key: number }>();
  const showConfirmation = useCallback((kind: OrderConfirmationKind) => {
    setConfirmation((previous) => ({ kind, key: (previous?.key ?? 0) + 1 }));
  }, []);
  const dismissConfirmation = useCallback(() => setConfirmation(undefined), []);
  const [status, setStatus] = useState<ShopStatus>();
  const [savingPayment, setSavingPayment] = useState(false);
  const [choosing, setChoosing] = useState<boolean | null>(null);
  const [working, setWorking] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [connectionWarning, setConnectionWarning] = useState('');
  const [preparedLogin, setPreparedLogin] = useState<{ url: string; expiresAt: number }>();
  const [error, setError] = useState('');
  const loginCheck = useRef<AbortController | null>(null);
  const activeLogin = useRef<ReturnType<typeof setInterval> | undefined>(undefined);
  const loginPopup = useRef<Window | null>(null);
  const showShopPicker = choosing ?? Boolean(status && !status.shop);
  const returningToMic = !developerMode && pathname !== '/';

  useEffect(() => {
    if (returningToMic && navigationReady) router.replace('/');
  }, [navigationReady, returningToMic, router]);

  useEffect(() => {
    if (reducedMotion) return;
    const slide = Animated.spring(thumbPosition, {
      toValue: developerMode ? 16 : 0, stiffness: 380, damping: 27, mass: 0.7, useNativeDriver: true,
    });
    slide.start();
    return () => slide.stop();
  }, [developerMode, reducedMotion, thumbPosition]);

  useEffect(() => {
    if (reducedMotion) return;
    const animate = Animated.timing(toggleScale, {
      toValue: togglePressed ? 0.92 : hovered ? 1.07 : 1,
      duration: 140, easing: Easing.out(Easing.cubic), useNativeDriver: true,
    });
    animate.start();
    return () => animate.stop();
  }, [hovered, reducedMotion, togglePressed, toggleScale]);

  function stopLoginCheck() {
    loginCheck.current?.abort();
    loginCheck.current = null;
    clearInterval(activeLogin.current);
    activeLogin.current = undefined;
    loginPopup.current?.close();
    loginPopup.current = null;
  }

  useEffect(() => {
    let mounted = true;
    VaakApi.loadShop().then((shop) => {
      if (mounted) setStatus(shop);
    }).catch(() => {
      if (mounted) setError('Could not reach Vaak. Try again in a moment.');
    });
    return () => {
      mounted = false;
      stopLoginCheck();
    };
  }, []);

  async function openShop(shop: 'demo' | 'live') {
    stopLoginCheck();
    setPreparedLogin(undefined);
    setConnectionWarning('');
    setConnecting(false);
    setWorking(true);
    setError('');
    try {
      setStatus(await VaakApi.selectShop(shop));
      setChoosing(false);
    } catch (cause) {
      setError((cause as Error).message);
    } finally {
      setWorking(false);
    }
  }

  async function connect() {
    if (status?.zepto_connected) {
      await openShop('live');
      return;
    }
    stopLoginCheck();
    setConnecting(true);
    setConnectionWarning('');
    setError('');
    const controller = new AbortController();
    loginCheck.current = controller;
    const prepared = preparedLogin && preparedLogin.expiresAt > Date.now() ? preparedLogin : undefined;
    setPreparedLogin(undefined);
    const deadline = prepared?.expiresAt ?? Date.now() + 10 * 60 * 1000;
    let checking = false;

    try {
      const url = prepared?.url ?? await VaakApi.zeptoLoginUrl(controller.signal);
      if (controller.signal.aborted) return;

      if (Platform.OS === 'web') {
        loginPopup.current = window.open(url, 'vaak-zepto-sign-in');
        if (!loginPopup.current) {
          if (!prepared) {
            setPreparedLogin({ url, expiresAt: deadline });
            setConnecting(false);
            return;
          }
          throw new Error('Allow pop-ups to connect Zepto, or continue with the demo shop.');
        }
      }

      const timer = setInterval(async () => {
        if (checking) return;
        checking = true;
        try {
          const latest = await VaakApi.loadShop();
          if (activeLogin.current !== timer) return;
          if (latest.shop === 'live') {
            stopLoginCheck();
            setConnecting(false);
            setStatus(latest);
            setChoosing(false);
          } else if (loginPopup.current?.closed || Date.now() > deadline) {
            stopLoginCheck();
            setConnecting(false);
            setError('Zepto sign-in did not finish. Try again or continue with the demo shop.');
          }
        } catch {
          if (activeLogin.current !== timer) return;
          stopLoginCheck();
          setConnecting(false);
          setError('Could not check your Zepto connection.');
        } finally {
          checking = false;
        }
      }, 1200);
      activeLogin.current = timer;

      if (Platform.OS !== 'web') {
        await WebBrowser.openBrowserAsync(url);
      }
    } catch (cause) {
      if (controller.signal.aborted) return;
      stopLoginCheck();
      setConnecting(false);
      setConnectionWarning((cause as Error).message);
    }
  }

  const showSetup = showShopPicker || !status;
  const activeShop = showSetup ? null : status?.shop;
  const cashOnDelivery = status?.cash_on_delivery_enabled ?? false;

  async function toggleCashOnDelivery() {
    setSavingPayment(true);
    setError('');
    try {
      const saved = await VaakApi.setCashOnDelivery(!cashOnDelivery);
      setStatus((previous) => previous?.shop === 'live'
        ? { ...previous, cash_on_delivery_enabled: saved.cash_on_delivery_enabled }
        : previous);
    } catch (cause) {
      setError((cause as Error).message);
    } finally {
      setSavingPayment(false);
    }
  }

  function moveChangeShopArrow(hovering: boolean) {
    if (reducedMotion) return;
    Animated.timing(changeShopArrow, {
      toValue: hovering ? -5 : 0, duration: 150, easing: Easing.out(Easing.cubic), useNativeDriver: true,
    }).start();
  }

  return (
    <ThemeProvider value={developerMode && colorScheme === 'dark' ? DarkTheme : DefaultTheme}>
      <DeveloperModeContext.Provider value={developerMode}>
        <View style={[styles.frame, developerMode && styles.developerFrame]}>
          <View style={[styles.topBar, compact && styles.phoneTopBar, {
            paddingTop: insets.top + (compact ? 18 : 24),
            paddingLeft: insets.left + (compact ? 16 : 36),
            paddingRight: insets.right + (compact ? 68 : 84),
          }]}>
            <Text style={[styles.wordmark, compact && styles.phoneWordmark, developerMode && styles.developerText]}>Vaak</Text>
            {activeShop && (
              <Pressable accessibilityRole="button" accessibilityLabel="Change shop"
                style={({ pressed }) => [styles.shopControl, styles.changeShopControl, compact && styles.phoneShopControl, pressed && styles.pressed]}
                onHoverIn={() => moveChangeShopArrow(true)}
                onHoverOut={() => moveChangeShopArrow(false)}
                onPress={() => {
                  changeShopArrow.setValue(0);
                  setError('');
                  setChoosing(true);
                }}>
                <Animated.Text aria-hidden style={[styles.changeShopArrow, { transform: [{ translateX: changeShopArrow }] }]}>←</Animated.Text>
                <Text style={[styles.shopLink, styles.changeShopLabel, compact && styles.phoneShopLink]}>Change shop</Text>
              </Pressable>
            )}
          </View>
          <ShopContext.Provider value={status ?? null}>
            <DemoOrderContext.Provider value={{ order: demoOrder, setOrder: setDemoOrder, showConfirmation }}>
              <View style={[styles.tabs, (showSetup || returningToMic) && styles.hidden]}>
                <AppTabs key={status?.shop ?? 'demo'} developerMode={developerMode} />
              </View>
            </DemoOrderContext.Provider>
          </ShopContext.Provider>
          {showSetup && (
            <ScrollView contentContainerStyle={styles.page} style={styles.setup}>
              {status ? (
                <ShopPicker status={status} compact={compact} working={working} connecting={connecting}
                  connectionWarning={connectionWarning} readyToConnect={Boolean(preparedLogin)}
                  onConnect={connect} onDemo={() => openShop('demo')} />
              ) : (
                <SafeAreaView edges={['bottom']} style={styles.loading}>
                  {error ? (
                    <Pressable accessibilityRole="button" style={({ pressed }) => [styles.shopControl, pressed && styles.pressed]} onPress={async () => {
                      setError('');
                      try {
                        setStatus(await VaakApi.loadShop());
                      } catch {
                        setError('Could not reach Vaak. Try again in a moment.');
                      }
                    }}>
                      <Text style={styles.shopLink}>Try again</Text>
                    </Pressable>
                  ) : <ActivityIndicator accessibilityLabel="Loading your shop" />}
                </SafeAreaView>
              )}
            </ScrollView>
          )}
          {(activeShop || error) && (
            <View style={[styles.footer, {
              paddingBottom: insets.bottom + (compact ? 12 : 20),
              paddingLeft: insets.left + (compact ? 16 : 36),
              paddingRight: insets.right + (compact ? 16 : 36),
            }]}>
              <View style={styles.footerNotices}>
                {activeShop === 'demo' && <Notice shop="demo" text="Demo shop" />}
                {activeShop === 'live' && <Notice shop="live" text="Shopping on Zepto" />}
                {activeShop && !status?.sarvam_configured && (
                  <Notice text="Sarvam API key not set. Using demo voice." warning />
                )}
                {error ? <Notice text={error} warning alert /> : null}
              </View>
              {activeShop === 'live' && (
                <Pressable accessibilityRole="switch" accessibilityLabel="Cash on delivery"
                  accessibilityState={{ checked: cashOnDelivery, disabled: savingPayment, busy: savingPayment }}
                  accessibilityHint="Sets the default payment method for Zepto orders"
                  disabled={savingPayment} onPress={toggleCashOnDelivery}
                  style={({ pressed }) => [styles.notice, styles.paymentControl,
                    cashOnDelivery ? styles.warning : styles.shopNotice, pressed && styles.pressed]}>
                  {cashOnDelivery && <WarningIcon />}
                  <Text style={[styles.noticeText, cashOnDelivery ? styles.warningText : styles.shopNoticeText]}>
                    {cashOnDelivery ? 'Using COD by default' : 'Cash on delivery off'}
                  </Text>
                  <View aria-hidden style={[styles.modeTrack, cashOnDelivery && styles.paymentTrackOn]}>
                    <View style={[styles.modeThumb, cashOnDelivery && styles.paymentThumbOn]} />
                  </View>
                </Pressable>
              )}
            </View>
          )}
          <Pressable
            accessibilityRole="switch"
            accessibilityLabel="Developer Mode"
            aria-checked={developerMode}
            onHoverIn={() => setHovered(true)}
            onHoverOut={() => setHovered(false)}
            onFocus={() => setFocused(true)}
            onBlur={() => setFocused(false)}
            onPressIn={() => setTogglePressed(true)}
            onPressOut={() => setTogglePressed(false)}
            onPress={() => {
              setFocused(false);
              setDeveloperMode((enabled) => !enabled);
            }}
            style={[styles.modeToggle, { top: insets.top + (compact ? 18 : 24), right: insets.right + (compact ? 16 : 36) }]}>
            <Animated.View style={[styles.modeTrack, developerMode && styles.modeTrackOn,
              !reducedMotion && { transform: [{ scale: toggleScale }] }]}>
              <Animated.View style={[styles.modeThumb, {
                transform: [{ translateX: reducedMotion ? (developerMode ? 16 : 0) : thumbPosition }],
              }]} />
            </Animated.View>
            {(hovered || focused) && (
              <View pointerEvents="none" style={styles.modeTooltip} accessible={false}>
                <Text style={styles.modeTooltipText}>Developer Mode</Text>
              </View>
            )}
          </Pressable>
          {confirmation && (
            <OrderSuccess key={confirmation.key} kind={confirmation.kind} top={insets.top + 8} onDismiss={dismissConfirmation} />
          )}
        </View>
      </DeveloperModeContext.Provider>
      <AnimatedSplashOverlay />
    </ThemeProvider>
  );
}

function WarningIcon() {
  return (
    <View aria-hidden style={styles.warningIcon}>
      <View style={styles.warningStem} />
      <View style={styles.warningDot} />
    </View>
  );
}

function Notice({ text, warning, alert, shop }: {
  text: string; warning?: boolean; alert?: boolean; shop?: 'demo' | 'live';
}) {
  return (
    <View style={[styles.notice, warning ? styles.warning : styles.shopNotice]}
      accessibilityRole={alert ? 'alert' : undefined}>
      {warning ? (
        <WarningIcon />
      ) : (
        <Image aria-hidden style={styles.shopNoticeIcon} source={shop === 'live'
          ? require('@/assets/images/zepto-z.png')
          : require('@/assets/images/demo-storefront.png')} />
      )}
      <Text style={[styles.noticeText, warning ? styles.warningText : styles.shopNoticeText]}>{text}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  frame: { flex: 1, backgroundColor: shopperColors.paper },
  developerFrame: { backgroundColor: '#0F172A' },
  developerText: { color: '#FFFFFF' },
  topBar: { minHeight: 76, paddingBottom: 15, alignItems: 'flex-start', gap: 14 },
  phoneTopBar: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 10 },
  wordmark: { fontFamily: shopperFont, color: shopperColors.green, fontSize: 40, lineHeight: 46, letterSpacing: -1.5, fontWeight: '700' },
  phoneWordmark: { fontSize: 34, lineHeight: 42, letterSpacing: -1 },
  footer: { paddingTop: 8, gap: 6, flexDirection: 'row', flexWrap: 'wrap', alignItems: 'flex-end' },
  footerNotices: { maxWidth: '100%', flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 6 },
  paymentControl: { marginLeft: 'auto', minHeight: 44, paddingHorizontal: 10, gap: 8 },
  paymentTrackOn: { backgroundColor: '#7D4F13' },
  paymentThumbOn: { alignSelf: 'flex-end' },
  notice: {
    flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 27, maxWidth: '100%',
    paddingHorizontal: 8, paddingVertical: 4, borderRadius: 8,
    borderWidth: 1,
  },
  noticeText: { fontFamily: shopperFont, fontSize: 13, lineHeight: 16, flexShrink: 1 },
  warning: { backgroundColor: '#FFF1D7', borderColor: '#E8CA90' },
  warningIcon: {
    width: 14, height: 14, borderRadius: 7, backgroundColor: '#7D4F13',
    alignItems: 'center', justifyContent: 'center', gap: 1.5,
  },
  warningStem: { width: 2, height: 5, borderRadius: 1, backgroundColor: '#FFFFFF' },
  warningDot: { width: 2, height: 2, borderRadius: 1, backgroundColor: '#FFFFFF' },
  warningText: { color: '#65430F' },
  shopNotice: { backgroundColor: '#EEF0EF', borderColor: '#D2D7D5' },
  shopNoticeText: { color: '#42494C' },
  shopNoticeIcon: { width: 14, height: 14, borderRadius: 3 },
  shopControl: {
    minHeight: 44, justifyContent: 'center', paddingHorizontal: 13, paddingVertical: 8,
    backgroundColor: '#EEF6EF', borderWidth: 1, borderColor: '#B8D1C4', borderRadius: 12,
  },
  changeShopControl: { flexDirection: 'row', alignItems: 'center', gap: 7, backgroundColor: '#EEF0EF', borderColor: '#D2D7D5' },
  phoneShopControl: { paddingHorizontal: 10, gap: 6 },
  changeShopArrow: { color: '#42494C', fontSize: 21, fontWeight: '700' },
  shopLink: { fontFamily: shopperFont, color: shopperColors.green, fontSize: 17, fontWeight: '700' },
  changeShopLabel: { color: '#42494C' },
  phoneShopLink: { fontSize: 16 },
  setup: { flex: 1, backgroundColor: shopperColors.paper },
  page: { flexGrow: 1, alignItems: 'center', justifyContent: 'center', padding: 16, paddingBottom: 32 },
  loading: { width: '100%', maxWidth: 510, padding: 26 },
  tabs: { flex: 1 },
  hidden: { display: 'none' },
  modeToggle: {
    position: 'absolute',
    width: 48,
    height: 44,
    alignItems: 'center',
    justifyContent: 'center',
    zIndex: 10,
  },
  modeTrack: {
    width: 36,
    height: 20,
    borderRadius: 10,
    padding: 3,
    backgroundColor: '#475569',
  },
  modeTrackOn: { backgroundColor: '#6366F1' },
  modeThumb: { width: 14, height: 14, borderRadius: 7, backgroundColor: '#FFFFFF' },
  modeTooltip: {
    position: 'absolute',
    right: 0,
    top: 44,
    width: 124,
    paddingVertical: 6,
    borderRadius: 6,
    backgroundColor: '#334155',
  },
  modeTooltipText: { color: '#FFFFFF', textAlign: 'center', fontSize: 12 },
  pressed: { opacity: 0.72, transform: [{ scale: 0.985 }] },
});
