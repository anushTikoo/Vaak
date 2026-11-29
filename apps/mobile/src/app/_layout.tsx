import { DarkTheme, DefaultTheme, ThemeProvider, usePathname, useRootNavigationState, useRouter } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import * as WebBrowser from 'expo-web-browser';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Platform, Pressable, StyleSheet, Text, View, useColorScheme } from 'react-native';
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';

import { AnimatedSplashOverlay } from '@/components/animated-icon';
import AppTabs from '@/components/app-tabs';
import { DeveloperModeContext } from '@/components/developer-mode';
import { DemoOrderContext, ShopContext } from '@/components/shop-context';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';
import { API_BASE_URL, CheckoutResponse, ShopStatus, VaakApi } from '@/services/api';

SplashScreen.preventAutoHideAsync();

const cashOnDeliveryNotice = "Cash on delivery is disabled. Zepto orders require UPI payment.";

export default function TabLayout() {
  const colorScheme = useColorScheme();
  const router = useRouter();
  const pathname = usePathname();
  const navigationReady = Boolean(useRootNavigationState()?.key);
  const insets = useSafeAreaInsets();
  const [developerMode, setDeveloperMode] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const [demoOrder, setDemoOrder] = useState<CheckoutResponse>();
  const [status, setStatus] = useState<ShopStatus>();
  const [choosing, setChoosing] = useState<boolean | null>(null);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState('');
  const activeLogin = useRef<ReturnType<typeof setInterval> | undefined>(undefined);
  const loginPopup = useRef<Window | null>(null);
  const showShopPicker = choosing ?? (developerMode && !status?.shop);
  const returningToMic = !developerMode && pathname !== '/';

  useEffect(() => {
    if (returningToMic && navigationReady) router.replace('/');
  }, [navigationReady, returningToMic, router]);

  function stopLoginCheck() {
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
    setError('');
    const deadline = Date.now() + 10 * 60 * 1000;
    let checking = false;

    try {
      if (Platform.OS === 'web') {
        loginPopup.current = window.open(`${API_BASE_URL}/api/v1/auth/zepto/login`, 'vaak-zepto-sign-in');
        if (!loginPopup.current) {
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
            setStatus(latest);
            setChoosing(false);
          } else if (loginPopup.current?.closed || Date.now() > deadline) {
            stopLoginCheck();
            setError('Zepto sign-in did not finish. Try again or continue with the demo shop.');
          }
        } catch {
          if (activeLogin.current !== timer) return;
          stopLoginCheck();
          setError('Could not check your Zepto connection.');
        } finally {
          checking = false;
        }
      }, 1200);
      activeLogin.current = timer;

      if (Platform.OS !== 'web') {
        await WebBrowser.openBrowserAsync(await VaakApi.zeptoLoginUrl());
      }
    } catch (cause) {
      stopLoginCheck();
      setError((cause as Error).message);
    }
  }

  return (
    <ThemeProvider value={colorScheme === 'dark' ? DarkTheme : DefaultTheme}>
      <DeveloperModeContext.Provider value={developerMode}>
        <View style={styles.frame}>
          <View style={[styles.topBar, {
            paddingTop: insets.top + 6,
            paddingLeft: insets.left + 12,
            paddingRight: insets.right + 64,
          }]}>
            {status && !showShopPicker && (
              <>
                <View style={styles.notices}>
                  {!status.sarvam_configured && (
                    <Text style={styles.notice}>Sarvam API key missing. The mic plays scripted replies.</Text>
                  )}
                  {status.shop === 'live' ? (
                    <Text style={styles.notice}>{cashOnDeliveryNotice}</Text>
                  ) : (
                    <Text style={styles.notice}>Using the demo shop.</Text>
                  )}
                </View>
                <Pressable accessibilityRole="button" onPress={() => { setError(''); setChoosing(true); }}>
                  <Text style={styles.shopLink}>{status.shop === 'live' ? 'Use demo shop' : 'Use Zepto OAuth'}</Text>
                </Pressable>
              </>
            )}
          </View>
          <ShopContext.Provider value={status ?? null}>
            <DemoOrderContext.Provider value={{ order: demoOrder, setOrder: setDemoOrder }}>
              <View style={[styles.tabs, (showShopPicker || returningToMic) && styles.hidden]}>
                <AppTabs key={status?.shop ?? 'demo'} developerMode={developerMode} />
              </View>
            </DemoOrderContext.Provider>
          </ShopContext.Provider>
          {showShopPicker && (
            <ThemedView style={styles.page}>
              <SafeAreaView style={styles.sheet}>
                <ThemedText type="title">Vaak (वाक्)</ThemedText>
                {status ? (
                  <>
                    <ThemedText type="subtitle">Choose your shop</ThemedText>
                    <Pressable
                      accessibilityRole="button"
                      style={[styles.button, !status.zepto_available && styles.unavailable]}
                      disabled={working || !status.zepto_available}
                      onPress={connect}>
                      <ThemedText style={styles.buttonText}>Connect Zepto</ThemedText>
                    </Pressable>
                    {status.shop === 'live' && <ThemedText>{cashOnDeliveryNotice}</ThemedText>}
                    {!status.zepto_available && (
                      <ThemedText>
                        {!status.sarvam_configured
                          ? 'Sarvam is disabled. Real Zepto orders require a Sarvam API key.'
                          : 'Zepto sign-in is currently unavailable.'}
                      </ThemedText>
                    )}
                    <Pressable
                      accessibilityRole="button"
                      style={styles.button}
                      disabled={working}
                      onPress={() => openShop('demo')}>
                      <ThemedText style={styles.buttonText}>Continue without Zepto (simulated order)</ThemedText>
                    </Pressable>
                  </>
                ) : error ? (
                  <Pressable accessibilityRole="button" onPress={async () => {
                    setError('');
                    try {
                      setStatus(await VaakApi.loadShop());
                    } catch {
                      setError('Could not reach Vaak. Try again in a moment.');
                    }
                  }}>
                    <ThemedText type="link">Try again</ThemedText>
                  </Pressable>
                ) : <ActivityIndicator accessibilityLabel="Loading your shop" />}
                {error ? <ThemedText accessibilityRole="alert">{error}</ThemedText> : null}
              </SafeAreaView>
            </ThemedView>
          )}
          <Pressable
            accessibilityRole="switch"
            accessibilityLabel="Developer Mode"
            aria-checked={developerMode}
            onHoverIn={() => setHovered(true)}
            onHoverOut={() => setHovered(false)}
            onFocus={() => setFocused(true)}
            onBlur={() => setFocused(false)}
            onPress={() => {
              setFocused(false);
              setDeveloperMode((enabled) => !enabled);
            }}
            style={[styles.modeToggle, { top: insets.top + 6, right: insets.right + 12 }]}>
            <View style={[styles.modeTrack, developerMode && styles.modeTrackOn]}>
              <View style={styles.modeThumb} />
            </View>
            {(hovered || focused) && (
              <View pointerEvents="none" style={styles.modeTooltip} accessible={false}>
                <Text style={styles.modeTooltipText}>Developer Mode</Text>
              </View>
            )}
          </Pressable>
        </View>
      </DeveloperModeContext.Provider>
      <AnimatedSplashOverlay />
    </ThemeProvider>
  );
}

const styles = StyleSheet.create({
  frame: { flex: 1, backgroundColor: '#0F172A' },
  topBar: { minHeight: 50, paddingBottom: 6, alignItems: 'flex-start' },
  notices: { flexDirection: 'row', flexWrap: 'wrap', columnGap: 12, rowGap: 2 },
  notice: { flexShrink: 1, color: '#CBD5E1', fontSize: 12, lineHeight: 17 },
  shopLink: { color: '#A5B4FC', fontSize: 12, paddingVertical: 6, textDecorationLine: 'underline' },
  page: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 },
  sheet: { width: '100%', maxWidth: 440, gap: 16 },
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
  modeTrackOn: { alignItems: 'flex-end', backgroundColor: '#6366F1' },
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
  button: { backgroundColor: '#205bb7', borderRadius: 12, paddingHorizontal: 18, paddingVertical: 13 },
  buttonText: { color: '#fff', fontWeight: '700' },
  unavailable: { opacity: 0.55 },
});
