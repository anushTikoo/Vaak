import { DarkTheme, DefaultTheme, ThemeProvider } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import * as WebBrowser from 'expo-web-browser';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Platform, Pressable, StyleSheet, View, useColorScheme } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { AnimatedSplashOverlay } from '@/components/animated-icon';
import AppTabs from '@/components/app-tabs';
import { ShopContext } from '@/components/shop-context';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';
import { API_BASE_URL, ShopStatus, VaakApi } from '@/services/api';

SplashScreen.preventAutoHideAsync();

export default function TabLayout() {
  const colorScheme = useColorScheme();
  const [status, setStatus] = useState<ShopStatus>();
  const [choosing, setChoosing] = useState(false);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState('');
  const activeLogin = useRef<ReturnType<typeof setInterval> | undefined>(undefined);
  const loginPopup = useRef<Window | null>(null);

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
      <AnimatedSplashOverlay />
      {!status || choosing || !status.shop ? (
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
                {!status.zepto_available && (
                  <ThemedText>Zepto sign-in is currently unavailable.</ThemedText>
                )}
                <Pressable
                  accessibilityRole="button"
                  style={styles.button}
                  disabled={working}
                  onPress={() => openShop('demo')}>
                  <ThemedText style={styles.buttonText}>Continue without Zepto (simulated order)</ThemedText>
                </Pressable>
                <ThemedText>Use a demo shop. No payment or delivery takes place.</ThemedText>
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
      ) : (
        <ShopContext.Provider value={status}>
          <View style={styles.tabs}>
            {status.sarvam_configured && (
              <ThemedView style={styles.shopControl}>
                <Pressable accessibilityRole="button" onPress={() => { setError(''); setChoosing(true); }}>
                  <ThemedText type="link">Switch shop</ThemedText>
                </Pressable>
              </ThemedView>
            )}
            <AppTabs key={status.shop} />
          </View>
        </ShopContext.Provider>
      )}
    </ThemeProvider>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 },
  sheet: { width: '100%', maxWidth: 440, gap: 16 },
  tabs: { flex: 1 },
  button: { backgroundColor: '#205bb7', borderRadius: 12, paddingHorizontal: 18, paddingVertical: 13 },
  buttonText: { color: '#fff', fontWeight: '700' },
  unavailable: { opacity: 0.55 },
  shopControl: { alignItems: 'center', padding: 8 },
});
