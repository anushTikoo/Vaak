import { createContext, useContext } from 'react';

import { CheckoutResponse, ShopStatus } from '@/services/api';

export const ShopContext = createContext<ShopStatus | null>(null);

export function useShop() {
  return useContext(ShopContext);
}


export const DemoOrderContext = createContext<{
  order?: CheckoutResponse;
  setOrder: (order: CheckoutResponse) => void;
  showConfirmation: (kind: 'demo' | 'live') => void;
} | null>(null);
