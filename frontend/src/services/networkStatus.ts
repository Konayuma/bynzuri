import { computed, reactive } from 'vue'
import type { AxiosError, AxiosInstance, AxiosResponse, InternalAxiosRequestConfig } from 'axios'

/** After this long a request counts as slow and the shop says it is still working. */
export const SLOW_REQUEST_MS = 5000
/** After this long the message changes to reassure customers it has not stalled. */
export const VERY_SLOW_REQUEST_MS = 15000

declare module 'axios' {
  interface AxiosRequestConfig {
    /** Leave this request out of the slow-connection notice (background polling). */
    quiet?: boolean
  }
}

type Level = 0 | 1 | 2
interface Tracked { timers: ReturnType<typeof setTimeout>[]; level: Level }

const state = reactive({ slow: 0, verySlow: 0 })
const tracked = new WeakMap<InternalAxiosRequestConfig, Tracked>()

export const networkStatus = {
  /** 0: normal, 1: a request is slow, 2: a request is very slow. */
  level: computed<Level>(() => (state.verySlow > 0 ? 2 : state.slow > 0 ? 1 : 0)),
}

function raise(entry: Tracked, level: Level) {
  if (level === 1) state.slow++
  else state.verySlow++
  entry.level = level
}

// Idempotent: a retried request reuses its config and may be settled twice.
function settle(config?: InternalAxiosRequestConfig) {
  const entry = config && tracked.get(config)
  if (!entry || !config) return
  entry.timers.forEach(clearTimeout)
  if (entry.level >= 1) state.slow--
  if (entry.level === 2) state.verySlow--
  tracked.delete(config)
}

export function trackSlowRequests(instance: AxiosInstance) {
  instance.interceptors.request.use((config) => {
    settle(config)
    if (config.quiet) return config
    const entry: Tracked = { timers: [], level: 0 }
    entry.timers.push(
      setTimeout(() => raise(entry, 1), SLOW_REQUEST_MS),
      setTimeout(() => raise(entry, 2), VERY_SLOW_REQUEST_MS),
    )
    tracked.set(config, entry)
    return config
  })
  instance.interceptors.response.use(
    (response: AxiosResponse) => { settle(response.config); return response },
    (error: AxiosError) => { settle(error.config); return Promise.reject(error) },
  )
}

/** For tests. */
export function resetNetworkStatus() {
  state.slow = 0
  state.verySlow = 0
}
