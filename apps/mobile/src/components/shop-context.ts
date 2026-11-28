import { createContext, useContext } from 'react';

import { ShopStatus } from '@/services/api';

export const ShopContext = createContext<ShopStatus | null>(null);

export function useShop() {
  return useContext(ShopContext);
}
