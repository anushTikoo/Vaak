import { useState, useEffect, useCallback, useContext } from 'react';
import {
  StyleSheet,
  View,
  Text,
  TouchableOpacity,
  ScrollView,
  ActivityIndicator,
} from 'react-native';
import { useRouter } from 'expo-router';
import { SafeAreaView } from 'react-native-safe-area-context';
import { DemoOrderContext, useShop } from '@/components/shop-context';
import { VaakApi, CartData } from '@/services/api';

export default function CartScreen() {
  const router = useRouter();
  const shop = useShop();
  const demoOrder = useContext(DemoOrderContext)?.order;
  const [cart, setCart] = useState<CartData>({
    items: [],
    currency: 'INR',
    subtotal: 0,
    total_items: 0,
  });
  const [loading, setLoading] = useState<boolean>(true);
  const fetchCart = useCallback(async (refresh: boolean = false) => {
    try {
      setLoading(true);
      const data = await VaakApi.getCart(refresh);
      setCart(data);
    } catch (err) {
      console.error('Failed to load cart:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // Fetch cached cart on mount (does not spam Zepto MCP)
    // eslint-disable-next-line react-hooks/set-state-in-effect
    fetchCart(false);
  }, [fetchCart]);

  const handleUpdateQuantity = async (item: { id: string }, newQty: number) => {
    try {
      const updated = await VaakApi.updateCartItem(item.id, newQty);
      setCart(updated);
    } catch (err) {
      console.error('Failed to update quantity:', err);
    }
  };

  const handleRemove = async (item: { id: string }) => {
    try {
      const updated = await VaakApi.deleteCartItem(item.id);
      setCart(updated);
    } catch (err) {
      console.error('Failed to remove item:', err);
    }
  };

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>Your Grocery Cart</Text>
        <TouchableOpacity onPress={() => fetchCart(true)} style={styles.refreshButton}>
          <Text style={styles.refreshText}>↻ Refresh</Text>
        </TouchableOpacity>
      </View>

      {loading ? (
        <View style={styles.centerContainer}>
          <ActivityIndicator size="large" color="#6366F1" />
          <Text style={styles.loadingText}>Fetching cart from Vaak engine...</Text>
        </View>
      ) : cart.items.length === 0 ? (
        <View style={styles.centerContainer}>
          <Text style={styles.emptyCartIcon}>🛒</Text>
          <Text accessibilityLiveRegion="polite" style={styles.emptyTitle}>
            Your cart is empty
          </Text>
          {demoOrder && shop?.shop !== 'live' ? (
            <View style={styles.receipt}>
              <Text style={styles.billTitle}>Last simulated order</Text>
              {demoOrder.items.map((item) => (
                <Text key={item.product_id ?? item.name} style={styles.billLabel}>{item.quantity} × {item.name}</Text>
              ))}
              <Text style={styles.billValue}>Simulated total ₹{demoOrder.to_pay.toFixed(2)}</Text>
            </View>
          ) : (
            <Text style={styles.emptySubtitle}>
              Go to the Voice tab and speak: "I need milk, eggs, and bread"
            </Text>
          )}
        </View>
      ) : (
        <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
          {cart.items.map((item) => (
            <View key={item.id} style={styles.itemCard}>
              <View style={styles.itemHeader}>
                <View style={styles.itemMain}>
                  <Text style={styles.itemName}>{item.name}</Text>
                  {item.pack_size && <Text style={styles.itemPack}>{item.pack_size}</Text>}
                  <Text style={styles.itemPrice}>₹{item.unit_price.toFixed(2)} / unit</Text>
                </View>
                <TouchableOpacity onPress={() => handleRemove(item)} style={styles.deleteButton}>
                  <Text style={styles.deleteText}>✕</Text>
                </TouchableOpacity>
              </View>

              <View style={styles.itemFooter}>
                <View style={styles.quantityControls}>
                  <TouchableOpacity
                    style={styles.qtyButton}
                    onPress={() => handleUpdateQuantity(item, item.quantity - 1)}
                  >
                    <Text style={styles.qtyButtonText}>-</Text>
                  </TouchableOpacity>
                  <Text style={styles.qtyText}>{item.quantity}</Text>
                  <TouchableOpacity
                    style={styles.qtyButton}
                    onPress={() => handleUpdateQuantity(item, item.quantity + 1)}
                  >
                    <Text style={styles.qtyButtonText}>+</Text>
                  </TouchableOpacity>
                </View>
                <Text style={styles.totalPrice}>₹{(item.quantity * item.unit_price).toFixed(2)}</Text>
              </View>
            </View>
          ))}

          {/* Bill Summary */}
          <View style={styles.billCard}>
            <Text style={styles.billTitle}>Bill Summary</Text>
            <View style={styles.billRow}>
              <Text style={styles.billLabel}>Item Total</Text>
              <Text style={styles.billValue}>₹{cart.subtotal.toFixed(2)}</Text>
            </View>
            <View style={styles.billRow}>
              <Text style={styles.billLabel}>Delivery Fee</Text>
              <Text style={[styles.billValue, { color: '#10B981' }]}>FREE</Text>
            </View>
            <View style={styles.divider} />
            <View style={styles.billRow}>
              <Text style={styles.grandTotalLabel}>To Pay</Text>
              <Text style={styles.grandTotalValue}>₹{cart.subtotal.toFixed(2)}</Text>
            </View>
          </View>

          <TouchableOpacity style={styles.checkoutButton} onPress={() => router.push('/')}>
            <Text style={styles.checkoutButtonText}>Check out by voice</Text>
          </TouchableOpacity>
        </ScrollView>
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0F172A',
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 20,
    paddingVertical: 14,
    borderBottomWidth: 1,
    borderBottomColor: '#1E293B',
  },
  title: {
    fontSize: 20,
    fontWeight: '800',
    color: '#F8FAFC',
  },
  refreshButton: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    backgroundColor: '#1E293B',
    borderRadius: 8,
  },
  refreshText: {
    color: '#94A3B8',
    fontSize: 12,
  },
  scrollContent: {
    padding: 20,
    paddingBottom: 40,
  },
  centerContainer: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    padding: 24,
  },
  loadingText: {
    marginTop: 12,
    color: '#94A3B8',
    fontSize: 14,
  },
  emptyCartIcon: {
    fontSize: 54,
    marginBottom: 16,
  },
  emptyTitle: {
    fontSize: 18,
    fontWeight: '700',
    color: '#F8FAFC',
    marginBottom: 6,
  },
  emptySubtitle: {
    fontSize: 13,
    color: '#94A3B8',
    textAlign: 'center',
    lineHeight: 20,
  },
  itemCard: {
    backgroundColor: '#1E293B',
    borderRadius: 12,
    padding: 16,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: '#334155',
  },
  itemHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
  },
  itemMain: {
    flex: 1,
    marginRight: 10,
  },
  itemName: {
    fontSize: 15,
    fontWeight: '700',
    color: '#F8FAFC',
  },
  itemPack: {
    fontSize: 12,
    color: '#94A3B8',
    marginTop: 2,
  },
  itemPrice: {
    fontSize: 13,
    color: '#CBD5E1',
    marginTop: 4,
  },
  deleteButton: {
    padding: 6,
  },
  deleteText: {
    fontSize: 14,
    color: '#94A3B8',
  },
  itemFooter: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: 14,
    paddingTop: 10,
    borderTopWidth: 1,
    borderTopColor: '#334155',
  },
  quantityControls: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#0F172A',
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#334155',
  },
  qtyButton: {
    paddingHorizontal: 12,
    paddingVertical: 6,
  },
  qtyButtonText: {
    color: '#F8FAFC',
    fontSize: 16,
    fontWeight: '700',
  },
  qtyText: {
    color: '#F8FAFC',
    fontSize: 14,
    fontWeight: '700',
    paddingHorizontal: 8,
  },
  totalPrice: {
    fontSize: 16,
    fontWeight: '800',
    color: '#10B981',
  },
  billCard: {
    backgroundColor: '#1E293B',
    borderRadius: 14,
    padding: 16,
    marginTop: 12,
    borderWidth: 1,
    borderColor: '#334155',
  },
  billTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: '#F8FAFC',
    marginBottom: 12,
    textTransform: 'uppercase',
  },
  billRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginBottom: 8,
  },
  billLabel: {
    fontSize: 13,
    color: '#94A3B8',
  },
  billValue: {
    fontSize: 13,
    fontWeight: '600',
    color: '#F8FAFC',
  },
  divider: {
    height: 1,
    backgroundColor: '#334155',
    marginVertical: 10,
  },
  grandTotalLabel: {
    fontSize: 16,
    fontWeight: '800',
    color: '#F8FAFC',
  },
  grandTotalValue: {
    fontSize: 18,
    fontWeight: '800',
    color: '#10B981',
  },
  receipt: { gap: 6, padding: 16 },
  checkoutButton: {
    backgroundColor: '#4F46E5',
    padding: 16,
    borderRadius: 12,
    alignItems: 'center',
  },
  checkoutButtonText: { color: '#FFFFFF', fontWeight: '700' },
});
