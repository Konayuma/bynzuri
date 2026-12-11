import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  clearQueuedEvents,
  flushAnalyticsEvents,
  getAnalyticsSessionId,
  getQueuedEvents,
  trackEvent,
} from '@/services/analytics.service'

describe('analytics.service', () => {
  beforeEach(() => {
    localStorage.clear()
    clearQueuedEvents()
    vi.restoreAllMocks()
  })

  it('persists session id and falls back gracefully if randomUUID throws', () => {
    const spy = vi.spyOn(crypto, 'randomUUID').mockImplementation(() => {
      throw new Error('blocked')
    })
    const sid1 = getAnalyticsSessionId()
    const sid2 = getAnalyticsSessionId()
    expect(sid1.length).toBeGreaterThanOrEqual(8)
    expect(sid1).toBe(sid2)
    spy.mockRestore()
  })

  it('queues behavioral events and flushes via sendBeacon or fetch', async () => {
    trackEvent('product_click', { product_id: 'p-1', product_slug: 'growth-elixir' })
    trackEvent('search', { metadata: { query: 'chebe' } })
    expect(getQueuedEvents()).toHaveLength(2)

    const beaconMock = vi.fn(() => true)
    Object.defineProperty(navigator, 'sendBeacon', {
      value: beaconMock,
      configurable: true,
      writable: true,
    })

    const sent = await flushAnalyticsEvents(true)
    expect(sent).toBe(2)
    expect(beaconMock).toHaveBeenCalledTimes(1)
    expect(getQueuedEvents()).toHaveLength(0)
  })
})
