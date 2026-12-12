import api, { getAccessToken, publicApi } from './api'
import type { AnalyticsEventType, Product, SessionInsight } from '@/types'

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api').replace(/\/+$/, '')
const SESSION_STORAGE_KEY = 'bynzuri_analytics_sid'
const MAX_BATCH_SIZE = 10
const FLUSH_DELAY_MS = 3500

export interface QueuedAnalyticsEvent {
  event_type: AnalyticsEventType
  product_id?: string
  product_slug?: string
  metadata?: Record<string, string | number | boolean | null>
}

let memorySessionId = ''
let eventQueue: QueuedAnalyticsEvent[] = []
let flushTimer: ReturnType<typeof setTimeout> | null = null
let listenersAttached = false

function generateFallbackId(): string {
  try {
    if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
      return crypto.randomUUID().replace(/-/g, '')
    }
  } catch {
    // Fallback when Web Crypto randomUUID is restricted or unavailable
  }
  return `s_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 12)}`
}

export function getAnalyticsSessionId(): string {
  try {
    const existing = localStorage.getItem(SESSION_STORAGE_KEY)
    if (existing && existing.length >= 8) {
      memorySessionId = existing
      return existing
    }
    const created = memorySessionId || generateFallbackId()
    memorySessionId = created
    localStorage.setItem(SESSION_STORAGE_KEY, created)
    return created
  } catch {
    if (!memorySessionId) memorySessionId = generateFallbackId()
    return memorySessionId
  }
}

function attachLifecycleFlush() {
  if (listenersAttached || typeof window === 'undefined' || import.meta.env.MODE === 'test') return
  listenersAttached = true
  window.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') {
      void flushAnalyticsEvents(true)
    }
  })
  window.addEventListener('pagehide', () => {
    void flushAnalyticsEvents(true)
  })
}

export async function flushAnalyticsEvents(preferBeacon = false): Promise<number> {
  if (flushTimer) {
    clearTimeout(flushTimer)
    flushTimer = null
  }
  if (eventQueue.length === 0) return 0

  const batch = eventQueue.splice(0, MAX_BATCH_SIZE * 2)
  const payload = JSON.stringify({
    session_id: getAnalyticsSessionId(),
    events: batch,
  })
  const endpoint = `${API_BASE_URL}/analytics/events/`
  const token = getAccessToken()

  if (preferBeacon && !token && typeof navigator !== 'undefined' && typeof navigator.sendBeacon === 'function') {
    try {
      const sent = navigator.sendBeacon(endpoint, new Blob([payload], { type: 'application/json' }))
      if (sent) return batch.length
    } catch {
      // Fall through to keepalive fetch
    }
  }

  try {
    if (typeof fetch === 'function') {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' }
      if (token) headers.Authorization = `Bearer ${token}`
      await fetch(endpoint, {
        method: 'POST',
        headers,
        body: payload,
        keepalive: true,
      })
      return batch.length
    }
  } catch {
    // Analytics must never interrupt user shopping flows
  }
  return 0
}

export function trackEvent(
  event_type: AnalyticsEventType,
  options?: {
    product_id?: string
    product_slug?: string
    metadata?: Record<string, string | number | boolean | null>
  },
): void {
  attachLifecycleFlush()
  eventQueue.push({
    event_type,
    ...(options?.product_id ? { product_id: options.product_id } : {}),
    ...(options?.product_slug ? { product_slug: options.product_slug } : {}),
    ...(options?.metadata ? { metadata: options.metadata } : {}),
  })

  if (import.meta.env.MODE === 'test') {
    if (eventQueue.length > 50) eventQueue = eventQueue.slice(-50)
    return
  }

  if (eventQueue.length >= MAX_BATCH_SIZE) {
    void flushAnalyticsEvents(false)
    return
  }
  if (!flushTimer) {
    flushTimer = setTimeout(() => {
      flushTimer = null
      void flushAnalyticsEvents(false)
    }, FLUSH_DELAY_MS)
  }
}

export function getQueuedEvents(): QueuedAnalyticsEvent[] {
  return [...eventQueue]
}

export function clearQueuedEvents(): void {
  if (flushTimer) {
    clearTimeout(flushTimer)
    flushTimer = null
  }
  eventQueue = []
}

export const analyticsService = {
  getSessionId: getAnalyticsSessionId,
  trackEvent,
  flushEvents: flushAnalyticsEvents,

  async getRecommendations(params?: { product?: string; limit?: number }, knownProducts?: Product[]): Promise<Product[]> {
    const client = getAccessToken() ? api : publicApi
    const response = await client.get<{ ids?: string[]; results: Product[] }>('/analytics/recommendations/', {
      params: {
        ...params,
        known: knownProducts?.slice(0, 12).map(product => product.id).join(','),
        session_id: getAnalyticsSessionId(),
      },
    })
    const products = response.data?.results || []
    if (!response.data?.ids || !knownProducts) return products
    const byId = new Map([...knownProducts, ...products].map(product => [product.id, product]))
    return response.data.ids.flatMap(id => byId.get(id) ?? [])
  },

  async getSessionInsight(): Promise<SessionInsight> {
    const client = getAccessToken() ? api : publicApi
    const response = await client.get<SessionInsight>('/analytics/session-insight/', {
      params: { session_id: getAnalyticsSessionId() },
    })
    return response.data
  },

  async retrainModels(): Promise<Record<string, unknown>> {
    const response = await api.post('/analytics/retrain/')
    return response.data
  },
}
