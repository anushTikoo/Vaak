import { Platform } from 'react-native';
import Constants from 'expo-constants';
import * as LegacyFileSystem from 'expo-file-system/legacy';
import { File, UploadType } from 'expo-file-system';

function getApiBaseUrl(): string {
  // 1. Explicit environment variable if configured
  if (process.env.EXPO_PUBLIC_API_URL) {
    return process.env.EXPO_PUBLIC_API_URL;
  }

  if (Platform.OS === 'web' && process.env.EXPO_PUBLIC_SAME_ORIGIN === 'true') {
    return '';
  }

  // 2. Web browser on development computer
  if (Platform.OS === 'web') {
    return 'http://localhost:8000';
  }

  // 3. Extract the dev server host IP (e.g. from Expo Go / Metro)
  // On a physical iPhone or Android device, hostUri provides the computer's LAN IP
  const hostUri =
    Constants.expoConfig?.hostUri ||
    (Constants as any).manifest2?.extra?.expoClient?.hostUri;
  const host = hostUri?.split(':')[0];
  if (host && host !== 'localhost' && host !== '127.0.0.1') {
    // If host is a numeric LAN IPv4 (e.g., 192.168.x.x)
    if (/^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$/.test(host)) {
      return `http://${host}:8000`;
    }
  }

  // 4. Android Emulator loopback fallback
  if (Platform.OS === 'android') {
    return 'http://10.0.2.2:8000';
  }

  // 5. iOS Simulator / Default loopback
  return 'http://localhost:8000';
}

export const API_BASE_URL = getApiBaseUrl();

export interface ShopStatus {
  sarvam_configured: boolean;
  shop: 'demo' | 'live' | null;
  zepto_available: boolean;
  zepto_connected: boolean;
  cash_on_delivery_enabled: boolean;
  next_demo_phrase?: string;
}

const visitorHeader = 'X-Vaak-Visitor';
const visitorFile = LegacyFileSystem.documentDirectory
  ? `${LegacyFileSystem.documentDirectory}vaak-visitor`
  : undefined;
let nativeVisitor: string | undefined;

async function backendFetch(url: string, options?: RequestInit): Promise<Response> {
  if (Platform.OS === 'web') {
    return fetch(url, { ...options, credentials: 'include' });
  }
  const headers = new Headers(options?.headers);
  headers.set(visitorHeader, nativeVisitor ?? '');
  const response = await fetch(url, { ...options, headers });
  const identifier = response.headers.get(visitorHeader);
  if (identifier && identifier !== nativeVisitor) {
    nativeVisitor = identifier;
    if (visitorFile) await LegacyFileSystem.writeAsStringAsync(visitorFile, identifier);
  }
  return response;
}

async function responseError(response: Response, fallback: string): Promise<Error> {
  const data = await response.json().catch(() => null);
  return new Error(data?.error?.message || (typeof data?.detail === 'string' ? data.detail : fallback));
}

export interface ProductCardData {
  product_id: string;
  name: string;
  price: number;
  pack_size?: string | null;
  image_url?: string | null;
  is_available: boolean;
}

export interface ToolExecutionLog {
  tool_name: string;
  arguments?: Record<string, any>;
  status: 'success' | 'error' | 'guardrail_intercepted';
  execution_time_ms?: number;
  summary?: string;
}

export interface ChatResponse {
  session_id: string;
  reply_text: string;
  spoken_text?: string | null;
  suggested_products: ProductCardData[];
  action_type: string;
  detected_language?: string;
  audio_base64?: string | null;
  order_guardrail_active?: boolean;
  updated_cart?: CartData | null;
  reviewed_cart?: CartData | null;
  demo_order?: CheckoutResponse | null;
  tools_invoked?: string[];
  tool_logs?: ToolExecutionLog[];
  payment_link?: string | null;
  order_id?: string | null;
}

export interface CartItemData {
  id: string;
  product_id: string;
  name: string;
  quantity: number;
  unit_price: number;
  total_price: number;
  image_url?: string | null;
  pack_size?: string | null;
}

export interface CartData {
  items: CartItemData[];
  currency: string;
  subtotal: number;
  total_items: number;
}

export interface CheckoutItemData {
  name: string;
  price: number;
  quantity: number;
  product_id?: string | null;
}

export interface CheckoutResponse {
  is_preview: boolean;
  status: string;
  order_id?: string | null;
  order_code?: string | null;
  payment_method?: 'COD' | 'UPI' | string;
  payment_link?: string | null;
  subtotal: number;
  delivery_fee: number;
  packaging_fee: number;
  to_pay: number;
  total_items: number;
  items: CheckoutItemData[];
  delivery_address?: string | null;
  eta_minutes?: number | null;
  requires_confirmation: boolean;
  message: string;
}

export interface ZeptoToolDefinition {
  name: string;
  category: string;
  description: string;
  parameters: {
    type: string;
    properties: Record<string, { type: string; description: string; default?: any }>;
    required?: string[];
  };
  default_input: Record<string, any>;
}

export interface ZeptoMcpToolsResponse {
  status: string;
  endpoint: string;
  is_authenticated: boolean;
  tools_count: number;
  tools: ZeptoToolDefinition[];
}

export interface ZeptoToolCallResult {
  tool_name: string;
  input_arguments: Record<string, any>;
  raw_rpc_request: {
    jsonrpc: string;
    id: number;
    method: string;
    params: {
      name: string;
      arguments: Record<string, any>;
    };
  };
  status: 'success' | 'error';
  status_code: number;
  source: 'live_mcp' | 'sandbox_mock';
  is_authenticated: boolean;
  endpoint: string;
  execution_time_ms: number;
  response?: any;
  error?: any;
  note?: string;
}

export interface ZeptoAllTestsReport {
  total_tools: number;
  passed_tools: number;
  failed_tools: number;
  total_execution_time_ms: number;
  is_authenticated: boolean;
  endpoint: string;
  results: {
    tool_name: string;
    category?: string;
    status: string;
    source: string;
    execution_time_ms: number;
    input_arguments: Record<string, any>;
    raw_rpc_request: any;
    response_preview: any;
  }[];
}

export interface TranscribeResponse {
  session_id: string;
  transcript: string;
  detected_language?: string | null;
  confidence: number;
  next_demo_phrase?: string | null;
}

// Safe AbortError creator that avoids Hermes/React Native ReferenceError with Web DOMException
export function createAbortError(message: string = 'Aborted'): Error {
  if (typeof DOMException !== 'undefined') {
    return new DOMException(message, 'AbortError');
  }
  const err = new Error(message);
  err.name = 'AbortError';
  return err;
}

class SarvamConfigurationError extends Error {}

export class VaakApi {
  static async loadShop(): Promise<ShopStatus> {
    if (Platform.OS !== 'web' && visitorFile && !nativeVisitor) {
      const info = await LegacyFileSystem.getInfoAsync(visitorFile);
      if (info.exists) nativeVisitor = await LegacyFileSystem.readAsStringAsync(visitorFile);
    }
    const response = await backendFetch(`${API_BASE_URL}/api/v1/shop`);
    if (!response.ok) throw await responseError(response, 'Vaak could not load your shop.');
    return response.json();
  }

  static async selectShop(shop: 'demo' | 'live'): Promise<ShopStatus> {
    const response = await backendFetch(`${API_BASE_URL}/api/v1/shop`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ shop }),
    });
    if (!response.ok) throw await responseError(response, 'Vaak could not open this shop.');
    return response.json();
  }

  static async setCashOnDelivery(enabled: boolean): Promise<ShopStatus> {
    const response = await backendFetch(`${API_BASE_URL}/api/v1/shop/cash-on-delivery`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ enabled }),
    });
    if (!response.ok) throw await responseError(response, 'Vaak could not save your payment setting.');
    return response.json();
  }

  static async zeptoLoginUrl(signal: AbortSignal): Promise<string> {
    const response = await backendFetch(`${API_BASE_URL}/api/v1/auth/zepto/login`, { method: 'POST', signal });
    if (!response.ok) throw await responseError(response, 'Zepto sign-in is unavailable.');
    return (await response.json()).url;
  }

  static async checkHealth(): Promise<{ status: string; environment?: string }> {
    try {
      const response = await backendFetch(`${API_BASE_URL}/health`);
      if (!response.ok) {
        throw new Error(`Health check returned status ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.warn('Backend health check failed:', error);
      throw error;
    }
  }

  static async sendChatMessage(
    message: string,
    sessionId?: string,
    language: string = 'auto',
    signal?: AbortSignal,
    generateAudio: boolean = true,
    reviewCheckout: boolean = false
  ): Promise<ChatResponse> {
    const response = await backendFetch(`${API_BASE_URL}/api/v1/chat/message`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      signal,
      body: JSON.stringify({
        message,
        session_id: sessionId || null,
        language: language || 'auto',
        generate_audio: generateAudio,
        review_checkout: reviewCheckout,
      }),
    });

    if (!response.ok) {
      throw await responseError(response, `Chat request failed (${response.status}).`);
    }

    return await response.json();
  }

  static async textToSpeech(
    text: string,
    language: string = 'en-IN',
    signal?: AbortSignal
  ): Promise<{ audio_base64: string; format: string }> {
    const response = await backendFetch(`${API_BASE_URL}/api/v1/voice/tts`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      signal,
      body: JSON.stringify({
        text,
        language,
      }),
    });

    if (!response.ok) {
      throw new Error(`TTS API error: ${response.statusText}`);
    }

    return await response.json();
  }

  static async getAudioFileSize(audioUri: string): Promise<number | null> {
    try {
      if (Platform.OS === 'web') {
        const res = await fetch(audioUri);
        const blob = await res.blob();
        return blob.size;
      }
      if (typeof LegacyFileSystem?.getInfoAsync === 'function') {
        const info = await LegacyFileSystem.getInfoAsync(audioUri);
        return info.exists && info.size !== undefined ? info.size : null;
      }
    } catch {
      return null;
    }
    return null;
  }

  static async uploadAudio(
    audioUri: string,
    sessionId?: string,
    signal?: AbortSignal,
    language: string = 'auto'
  ): Promise<TranscribeResponse> {
    const params = new URLSearchParams();
    if (sessionId) params.append('session_id', sessionId);
    if (language && language !== 'auto') params.append('language', language);
    const queryString = params.toString() ? `?${params.toString()}` : '';
    const uploadUrl = `${API_BASE_URL}/api/v1/voice/transcribe${queryString}`;

    if (signal?.aborted) {
      throw createAbortError();
    }

    // 0. Pre-validate audio file size on device (empty M4A header is ~258 bytes)
    if (Platform.OS !== 'web' && typeof LegacyFileSystem?.getInfoAsync === 'function') {
      try {
        const info = await LegacyFileSystem.getInfoAsync(audioUri);
        if (!info.exists || (info.size !== undefined && info.size < 300)) {
          console.warn('Recorded audio file is missing or zero duration (< 300 bytes):', info);
          return {
            session_id: sessionId || '',
            transcript: '',
            confidence: 0,
          };
        }
      } catch (checkErr) {
        console.warn('Could not inspect audio file size prior to upload:', checkErr);
      }
    }

    // 1. Try native LegacyFileSystem.uploadAsync (native Android OkHttp stream, bypasses WinterCG FormData)
    if (Platform.OS !== 'web' && typeof LegacyFileSystem?.uploadAsync === 'function') {
      try {
        if (signal?.aborted) throw createAbortError();
        const result = await LegacyFileSystem.uploadAsync(uploadUrl, audioUri, {
          httpMethod: 'POST',
          uploadType: LegacyFileSystem.FileSystemUploadType.MULTIPART,
          fieldName: 'audio',
          mimeType: 'audio/m4a',
          headers: {
            Accept: 'application/json',
            [visitorHeader]: nativeVisitor ?? '',
          },
        });
        if (signal?.aborted) throw createAbortError();

        if (result.status >= 200 && result.status < 300) {
          return JSON.parse(result.body);
        }
        if (result.status === 503) {
          const error = JSON.parse(result.body)?.error?.message;
          if (error) throw new SarvamConfigurationError(error);
        }
        throw new Error(`Voice transcribe failed with status ${result.status}: ${result.body}`);
      } catch (nativeErr: any) {
        if (nativeErr instanceof SarvamConfigurationError || nativeErr?.name === 'AbortError' || signal?.aborted) throw nativeErr;
        console.warn('Legacy uploadAsync failed, falling back to File.upload:', nativeErr);
      }
    }

    // 2. Try modern Expo File.upload
    if (Platform.OS !== 'web' && typeof File !== 'undefined') {
      try {
        if (signal?.aborted) throw createAbortError();
        const file = new File(audioUri);
        const result = await file.upload(uploadUrl, {
          httpMethod: 'POST',
          uploadType: UploadType.MULTIPART,
          fieldName: 'audio',
          mimeType: 'audio/m4a',
          headers: {
            Accept: 'application/json',
            [visitorHeader]: nativeVisitor ?? '',
          },
        });
        if (signal?.aborted) throw createAbortError();

        if (result.status >= 200 && result.status < 300) {
          return JSON.parse(result.body);
        }
        if (result.status === 503) {
          const error = JSON.parse(result.body)?.error?.message;
          if (error) throw new SarvamConfigurationError(error);
        }
        throw new Error(`Voice transcribe failed with status ${result.status}: ${result.body}`);
      } catch (fileErr: any) {
        if (fileErr instanceof SarvamConfigurationError || fileErr?.name === 'AbortError' || signal?.aborted) throw fileErr;
        console.warn('Modern File.upload failed, falling back to fetch:', fileErr);
      }
    }

    // 3. Web fallback
    if (signal?.aborted) throw createAbortError();
    const blobRes = await fetch(audioUri, { signal });
    const blob = await blobRes.blob();
    if (!blob || blob.size < 300) {
      console.warn('Recorded web audio blob is empty or zero duration (< 300 bytes):', blob?.size);
      return {
        session_id: sessionId || '',
        transcript: '',
        confidence: 0,
      };
    }
    const formData = new FormData();
    const isWebm = blob.type ? blob.type.includes('webm') : true;
    const filename = isWebm ? 'recording.webm' : 'recording.m4a';
    formData.append('audio', blob, filename);

    const response = await backendFetch(uploadUrl, {
      method: 'POST',
      body: formData,
      signal,
      headers: {
        Accept: 'application/json',
      },
    });

    if (!response.ok) {
      throw await responseError(response, `Transcription failed (${response.status}).`);
    }

    return await response.json();
  }

  static async getCart(refresh: boolean = false): Promise<CartData> {
    const url = refresh ? `${API_BASE_URL}/api/v1/cart?refresh=true` : `${API_BASE_URL}/api/v1/cart`;
    const response = await backendFetch(url);
    if (!response.ok) {
      throw new Error(`Failed to fetch cart: ${response.statusText}`);
    }
    return await response.json();
  }

  static async isCheckoutPaid(orderId: string): Promise<boolean> {
    const response = await backendFetch(
      `${API_BASE_URL}/api/v1/cart/checkout/${encodeURIComponent(orderId)}/status`
    );
    if (!response.ok) throw await responseError(response, 'Could not check Zepto payment status.');
    return (await response.json()).paid === true;
  }

  static async checkoutOrder(
    confirm: boolean = false,
    paymentMethod: 'COD' | 'UPI' = 'COD',
    riderTip: number = 0
  ): Promise<CheckoutResponse> {
    const response = await backendFetch(`${API_BASE_URL}/api/v1/cart/checkout`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        confirm_order: confirm,
        payment_method: paymentMethod,
        rider_tip: riderTip,
      }),
    });
    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || `Checkout failed: ${response.statusText}`);
    }
    return await response.json();
  }

  static async addCartItem(item: {
    product_id: string;
    name: string;
    quantity: number;
    unit_price: number;
    pack_size?: string | null;
    image_url?: string | null;
  }): Promise<CartData> {
    const response = await backendFetch(`${API_BASE_URL}/api/v1/cart/items`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(item),
    });
    if (!response.ok) {
      throw new Error(`Failed to add item: ${response.statusText}`);
    }
    return await response.json();
  }

  static async updateCartItem(itemId: string, quantity: number): Promise<CartData> {
    const response = await backendFetch(`${API_BASE_URL}/api/v1/cart/items/${itemId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ quantity }),
    });
    if (!response.ok) {
      throw new Error(`Failed to update item: ${response.statusText}`);
    }
    return await response.json();
  }

  static async deleteCartItem(itemId: string): Promise<CartData> {
    const response = await backendFetch(`${API_BASE_URL}/api/v1/cart/items/${itemId}`, {
      method: 'DELETE',
    });
    if (!response.ok) {
      throw new Error(`Failed to delete item: ${response.statusText}`);
    }
    return await response.json();
  }

  static async getZeptoMcpTools(): Promise<ZeptoMcpToolsResponse> {
    const response = await backendFetch(`${API_BASE_URL}/api/v1/zepto/mcp/tools`);
    if (!response.ok) {
      throw new Error(`Failed to fetch Zepto MCP tools: ${response.statusText}`);
    }
    return await response.json();
  }

  static async pingZeptoMcp(): Promise<{
    reachable: boolean;
    status_code?: number;
    latency_ms: number;
    endpoint: string;
    headers?: Record<string, string>;
  }> {
    const response = await backendFetch(`${API_BASE_URL}/api/v1/zepto/mcp/ping`);
    if (!response.ok) {
      throw new Error(`Failed to ping Zepto MCP: ${response.statusText}`);
    }
    return await response.json();
  }

  static async callZeptoMcpTool(
    toolName: string,
    args: Record<string, any>,
    forceUpstream: boolean = false
  ): Promise<ZeptoToolCallResult> {
    const response = await backendFetch(`${API_BASE_URL}/api/v1/zepto/mcp/call`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        tool_name: toolName,
        arguments: args,
        force_upstream: forceUpstream,
      }),
    });
    if (!response.ok) {
      throw new Error(`Zepto MCP tool call failed: ${response.statusText}`);
    }
    return await response.json();
  }

  static async runAllZeptoToolTests(): Promise<ZeptoAllTestsReport> {
    const response = await backendFetch(`${API_BASE_URL}/api/v1/zepto/mcp/run-all-tests`, {
      method: 'POST',
    });
    if (!response.ok) {
      throw new Error(`Failed to run all Zepto tool tests: ${response.statusText}`);
    }
    return await response.json();
  }

  static async getZeptoAuthStatus(): Promise<{ is_authenticated: boolean; endpoint: string }> {
    const response = await backendFetch(`${API_BASE_URL}/api/v1/auth/zepto/status`);
    if (!response.ok) {
      throw new Error(`Failed to get Zepto auth status: ${response.statusText}`);
    }
    return await response.json();
  }
}
