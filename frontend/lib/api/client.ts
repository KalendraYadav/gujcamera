// ==============================================================================
// Centralized REST API Client
// Gujarat Police Innovation Challenge 2026
// Source of Truth: master_architecture.md (Section 8: API Contract Conventions)
// ==============================================================================

import { ApiError, ApiErrorPayload, RequestOptions } from '@/types/api';
import { tokenStorage } from '@/lib/auth/session';

export function getApiBaseUrl(): string {
  const envApiUrl = process.env.NEXT_PUBLIC_API_URL;
  if (envApiUrl && envApiUrl.trim() !== '') {
    const trimmed = envApiUrl.trim().replace(/\/+$/, '');
    return trimmed.endsWith('/api/v1') ? trimmed : `${trimmed}/api/v1`;
  }
  // When running in the browser on Vercel or external HTTPS without NEXT_PUBLIC_API_URL:
  if (typeof window !== 'undefined') {
    if (
      window.location.hostname.endsWith('.vercel.app') ||
      (window.location.protocol === 'https:' &&
        window.location.hostname !== 'localhost' &&
        window.location.hostname !== '127.0.0.1')
    ) {
      return 'https://netravaha-backend.onrender.com/api/v1';
    }
  }
  return 'http://localhost:4000/api/v1';
}

// Generate lightweight client-side correlation UUID if none provided
function generateRequestId(): string {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return 'req-' + Math.random().toString(36).substring(2, 11) + '-' + Date.now();
}

let isRefreshing = false;
let refreshSubscribers: Array<{
  resolve: (token: string) => void;
  reject: (err: unknown) => void;
}> = [];

function onTokenRefreshed(newToken: string) {
  const subs = refreshSubscribers;
  refreshSubscribers = [];
  subs.forEach(({ resolve }) => resolve(newToken));
}

function onTokenRefreshFailed(err: unknown) {
  const subs = refreshSubscribers;
  refreshSubscribers = [];
  subs.forEach(({ reject }) => reject(err));
}

function addRefreshSubscriber(
  resolve: (token: string) => void,
  reject: (err: unknown) => void,
) {
  refreshSubscribers.push({ resolve, reject });
}

async function performRefreshToken(requestId: string): Promise<string> {
  const refreshToken = tokenStorage.getRefreshToken();
  const refreshRes = await fetch(`${getApiBaseUrl()}/auth/refresh`, {
    method: 'POST',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      'X-Request-Id': generateRequestId(),
    },
    body: JSON.stringify(refreshToken ? { refreshToken } : {}),
  });

  if (!refreshRes.ok) {
    tokenStorage.clearTokens();
    const errPayload: ApiErrorPayload = await refreshRes.json().catch(() => ({
      error_code: 'SESSION_EXPIRED',
      message: 'Session expired. Please sign in again.',
      request_id: requestId,
    }));
    throw new ApiError(errPayload, refreshRes.status);
  }

  const refreshData = await refreshRes.json();
  tokenStorage.setTokens(refreshData.access_token, refreshData.refresh_token);
  return refreshData.access_token;
}

async function fetchWithAuthRetry(
  url: string,
  options: RequestOptions,
  headers: Headers,
  requiresAuth: boolean,
  endpoint: string,
  requestId: string,
): Promise<Response> {
  const response = await fetch(url, {
    ...options,
    credentials: options.credentials || 'include',
    headers,
  });

  if (
    response.status === 401 &&
    requiresAuth &&
    !endpoint.includes('/auth/login') &&
    !endpoint.includes('/auth/refresh')
  ) {
    const hasRefreshCandidate = Boolean(tokenStorage.getRefreshToken());
    if (!hasRefreshCandidate) {
      return response;
    }

    if (!isRefreshing) {
      isRefreshing = true;
      try {
        const newAccessToken = await performRefreshToken(requestId);
        isRefreshing = false;
        onTokenRefreshed(newAccessToken);
        headers.set('Authorization', `Bearer ${newAccessToken}`);
        return await fetch(url, {
          ...options,
          credentials: options.credentials || 'include',
          headers,
        });
      } catch (refreshErr) {
        isRefreshing = false;
        tokenStorage.clearTokens();
        onTokenRefreshFailed(refreshErr);
        throw refreshErr;
      }
    } else {
      const newToken = await new Promise<string>((resolve, reject) => {
        addRefreshSubscriber(resolve, reject);
      });
      headers.set('Authorization', `Bearer ${newToken}`);
      return await fetch(url, {
        ...options,
        credentials: options.credentials || 'include',
        headers,
      });
    }
  }

  return response;
}

async function request<T = any>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const baseUrl = getApiBaseUrl();
  const url = endpoint.startsWith('http') ? endpoint : `${baseUrl}${endpoint.startsWith('/') ? '' : '/'}${endpoint}`;
  const requiresAuth = options.requiresAuth !== false;
  const requestId = options.requestId || generateRequestId();

  const headers = new Headers(options.headers || {});
  if (!headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  headers.set('X-Request-Id', requestId);

  if (requiresAuth) {
    const accessToken = tokenStorage.getAccessToken();
    if (accessToken) {
      headers.set('Authorization', `Bearer ${accessToken}`);
    }
  }

  try {
    const response = await fetchWithAuthRetry(
      url,
      options,
      headers,
      requiresAuth,
      endpoint,
      requestId,
    );

    if (response.ok) {
      if (response.status === 204) {
        return {} as T;
      }
      return (await response.json()) as T;
    }

    // Extract standardized error envelope
    let errorPayload: ApiErrorPayload;
    try {
      errorPayload = await response.json();
    } catch {
      errorPayload = {
        error_code: `HTTP_${response.status}`,
        message: response.statusText || 'Request failed',
        request_id: response.headers.get('x-request-id') || requestId,
      };
    }

    throw new ApiError(errorPayload, response.status);
  } catch (error: any) {
    if (error instanceof ApiError) {
      throw error;
    }
    throw new ApiError(
      {
        error_code: 'NETWORK_ERROR',
        message: error.message || 'Unable to connect to police intelligence backend. Please verify network or server status.',
        request_id: requestId,
      },
      0,
    );
  }
}

export async function fetchAuthenticatedBlob(
  endpoint: string,
): Promise<{ blob: Blob; headers: Headers }> {
  const baseUrl = getApiBaseUrl();
  const url = endpoint.startsWith('http') ? endpoint : `${baseUrl}${endpoint.startsWith('/') ? '' : '/'}${endpoint}`;
  const requestId = generateRequestId();
  const headers = new Headers({ 'X-Request-Id': requestId });
  const accessToken = tokenStorage.getAccessToken();
  if (accessToken) {
    headers.set('Authorization', `Bearer ${accessToken}`);
  }

  const response = await fetchWithAuthRetry(
    url,
    { method: 'GET' },
    headers,
    true,
    endpoint,
    requestId,
  );

  if (!response.ok) {
    let errorPayload: ApiErrorPayload;
    try {
      errorPayload = await response.json();
    } catch {
      errorPayload = {
        error_code: `HTTP_${response.status}`,
        message: response.statusText || `Request failed (${response.status})`,
        request_id: requestId,
      };
    }
    throw new ApiError(errorPayload, response.status);
  }

  return { blob: await response.blob(), headers: response.headers };
}

export const apiClient = {
  get: <T = any>(endpoint: string, options?: RequestOptions) => request<T>(endpoint, { ...options, method: 'GET' }),
  post: <T = any>(endpoint: string, body?: any, options?: RequestOptions) =>
    request<T>(endpoint, { ...options, method: 'POST', body: body ? JSON.stringify(body) : undefined }),
  put: <T = any>(endpoint: string, body?: any, options?: RequestOptions) =>
    request<T>(endpoint, { ...options, method: 'PUT', body: body ? JSON.stringify(body) : undefined }),
  patch: <T = any>(endpoint: string, body?: any, options?: RequestOptions) =>
    request<T>(endpoint, { ...options, method: 'PATCH', body: body ? JSON.stringify(body) : undefined }),
  delete: <T = any>(endpoint: string, options?: RequestOptions) => request<T>(endpoint, { ...options, method: 'DELETE' }),
};
