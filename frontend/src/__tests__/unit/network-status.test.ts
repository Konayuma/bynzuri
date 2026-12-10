import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import axios, { AxiosError } from 'axios'
import type { AxiosAdapter } from 'axios'
import { networkStatus, resetNetworkStatus, SLOW_REQUEST_MS, trackSlowRequests, VERY_SLOW_REQUEST_MS } from '@/services/networkStatus'

function client(adapter: AxiosAdapter) {
  const instance = axios.create({ adapter })
  trackSlowRequests(instance)
  return instance
}

function deferred() {
  let resolve!: () => void
  let reject!: (error: Error) => void
  const promise = new Promise<void>((res, rej) => { resolve = res; reject = rej })
  return { promise, resolve, reject }
}

describe('slow request tracking', () => {
  beforeEach(() => { vi.useFakeTimers(); resetNetworkStatus() })
  afterEach(() => vi.useRealTimers())

  it('reports slow, then very slow, then clears when the request finishes', async () => {
    const gate = deferred()
    const http = client(async (config) => { await gate.promise; return { data: {}, status: 200, statusText: 'OK', headers: {}, config } })
    const request = http.get('/products/')
    await vi.advanceTimersByTimeAsync(SLOW_REQUEST_MS - 1)
    expect(networkStatus.level.value).toBe(0)
    await vi.advanceTimersByTimeAsync(1)
    expect(networkStatus.level.value).toBe(1)
    await vi.advanceTimersByTimeAsync(VERY_SLOW_REQUEST_MS - SLOW_REQUEST_MS)
    expect(networkStatus.level.value).toBe(2)
    gate.resolve()
    await request
    expect(networkStatus.level.value).toBe(0)
  })

  it('clears after a network error', async () => {
    const gate = deferred()
    const http = client(async (config) => { await gate.promise.catch(() => undefined); throw new AxiosError('Network Error', 'ERR_NETWORK', config) })
    const request = http.get('/products/').catch(() => undefined)
    await vi.advanceTimersByTimeAsync(SLOW_REQUEST_MS)
    expect(networkStatus.level.value).toBe(1)
    gate.reject(new Error('offline'))
    await request
    expect(networkStatus.level.value).toBe(0)
  })

  it('leaves quiet requests out', async () => {
    const gate = deferred()
    const http = client(async (config) => { await gate.promise; return { data: {}, status: 200, statusText: 'OK', headers: {}, config } })
    const request = http.get('/payments/status/1/', { quiet: true })
    await vi.advanceTimersByTimeAsync(VERY_SLOW_REQUEST_MS)
    expect(networkStatus.level.value).toBe(0)
    gate.resolve()
    await request
  })
})
