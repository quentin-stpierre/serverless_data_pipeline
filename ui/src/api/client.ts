import type {
  ExecutionStatusResponse,
  ExecutionTriggerResponse,
  ItineraryRecord,
  LocationOption,
  TrackingCard,
  TrackingCreateInput,
  TrackingDetailResponse,
  TrackingDocument,
  TrackingUpdateInput,
  UserInfo,
} from '../types';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.detail === 'string') {
        detail = body.detail;
      } else if (Array.isArray(body.detail)) {
        detail = body.detail.map((d: { msg?: string }) => d.msg ?? JSON.stringify(d)).join('; ');
      }
    } catch {
      // ignore non-JSON error bodies
    }
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  getAuthConfig: () => request<{ google_client_id: string }>('/api/auth/config'),

  signInWithGoogle: (credential: string) =>
    request<UserInfo>('/api/auth/google', {
      method: 'POST',
      body: JSON.stringify({ credential }),
    }),

  logout: () =>
    request<{ status: string }>('/api/auth/logout', {
      method: 'POST',
    }),

  getMe: () => request<UserInfo>('/api/me'),

  searchLocations: (q: string, limit = 15) =>
    request<LocationOption[]>(
      `/api/locations?q=${encodeURIComponent(q)}&limit=${limit}`
    ),

  listTrackings: (status: 'active' | 'paused' | 'all' = 'all', owner?: string) => {
    const params = new URLSearchParams({ status });
    if (owner) params.set('owner', owner);
    return request<TrackingCard[]>(`/api/trackings?${params.toString()}`);
  },

  createTracking: (payload: TrackingCreateInput) =>
    request<TrackingCard>('/api/trackings', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getTrackingDetail: (searchName: string) =>
    request<TrackingDetailResponse>(`/api/trackings/${encodeURIComponent(searchName)}`),

  getItinerariesByDate: (searchName: string, date: string) =>
    request<ItineraryRecord[]>(
      `/api/trackings/${encodeURIComponent(searchName)}/itineraries?date=${encodeURIComponent(date)}`
    ),

  updateTracking: (searchName: string, payload: TrackingUpdateInput) =>
    request<TrackingDocument>(`/api/trackings/${encodeURIComponent(searchName)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteTracking: (searchName: string) =>
    request<void>(`/api/trackings/${encodeURIComponent(searchName)}`, {
      method: 'DELETE',
    }),

  runTrackingNow: (searchName: string) =>
    request<ExecutionTriggerResponse>(
      `/api/trackings/${encodeURIComponent(searchName)}/run`,
      { method: 'POST' }
    ),

  getExecutionStatus: (executionId: string, searchName?: string) => {
    const query = searchName ? `?search_name=${encodeURIComponent(searchName)}` : '';
    return request<ExecutionStatusResponse>(
      `/api/executions/${encodeURIComponent(executionId)}${query}`
    );
  },
};
