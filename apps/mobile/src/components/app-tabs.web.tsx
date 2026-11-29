import {
  Tabs,
  TabList,
  TabTrigger,
  TabSlot,
  TabTriggerSlotProps,
} from 'expo-router/ui';
import { Pressable, StyleSheet } from 'react-native';

import { Spacing } from '@/constants/theme';

import { useShop } from './shop-context';
import { ThemedText } from './themed-text';
import { ThemedView } from './themed-view';

export default function AppTabs({ developerMode }: { developerMode: boolean }) {
  const shop = useShop();
  return (
    <Tabs>
      <TabList asChild>
        <ThemedView type="backgroundElement" role="navigation" style={StyleSheet.flatten([styles.header, !developerMode && styles.hidden])}>
          <TabTrigger name="home" href="/" asChild>
            <TabButton>Voice</TabButton>
          </TabTrigger>
          <TabTrigger name="explore" href="/explore" asChild>
            <TabButton>Cart</TabButton>
          </TabTrigger>
          {shop?.shop === 'live' && (
            <TabTrigger name="zepto" href={'/zepto' as any} asChild>
              <TabButton>⚡ Zepto MCP</TabButton>
            </TabTrigger>
          )}
        </ThemedView>
      </TabList>
      <TabSlot style={styles.content} />
    </Tabs>
  );
}

export function TabButton({ children, isFocused, ...props }: TabTriggerSlotProps) {
  return (
    <Pressable {...(props as any)} style={({ pressed }) => pressed && styles.pressed}>
      <ThemedView
        type={isFocused ? 'backgroundSelected' : 'backgroundElement'}
        style={styles.tabButtonView}>
        <ThemedText type="small" themeColor={isFocused ? 'text' : 'textSecondary'}>
          {children}
        </ThemedText>
      </ThemedView>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  hidden: { display: 'none' },
  header: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'center',
    alignItems: 'center',
    paddingVertical: Spacing.two,
    paddingHorizontal: Spacing.three,
    gap: Spacing.two,
  },
  content: {
    flex: 1,
    minHeight: 0,
  },
  pressed: {
    opacity: 0.7,
  },
  tabButtonView: {
    paddingVertical: Spacing.one,
    paddingHorizontal: Spacing.three,
    borderRadius: Spacing.three,
  },
});
