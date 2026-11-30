import { createContext, useContext } from 'react';

import { CheckoutResponse, ShopStatus } from '@/services/api';

export const ShopContext = createContext<ShopStatus | null>(null);

export function useShop() {
  return useContext(ShopContext);
}


export type OrderConfirmationKind = 'demo' | 'live' | 'cod';

export const DemoOrderContext = createContext<{
  order?: CheckoutResponse;
  setOrder: (order: CheckoutResponse) => void;
  showConfirmation: (kind: OrderConfirmationKind) => void;
} | null>(null);
