<script setup lang="ts">
import { onMounted, ref } from 'vue'

interface GoogleCredentialResponse {
  credential?: string
}

interface GoogleAccountsId {
  initialize: (config: {
    client_id: string
    callback: (response: GoogleCredentialResponse) => void
  }) => void
  renderButton: (
    parent: HTMLElement,
    options: {
      theme?: 'outline' | 'filled_blue' | 'filled_black'
      size?: 'large' | 'medium' | 'small'
      shape?: 'rectangular' | 'pill' | 'circle' | 'square'
      text?: 'signin_with' | 'signup_with' | 'continue_with' | 'signin'
      width?: number
    }
  ) => void
}

declare global {
  interface Window {
    google?: {
      accounts?: {
        id?: GoogleAccountsId
      }
    }
  }
}

const props = withDefaults(defineProps<{
  mode?: 'signin' | 'signup'
  disabled?: boolean
  lastUsed?: boolean
}>(), {
  mode: 'signin',
  disabled: false,
  lastUsed: false,
})

const emit = defineEmits<{
  credential: [string]
  error: [string]
}>()

const clientId = (import.meta.env.VITE_GOOGLE_CLIENT_ID || '').trim()
const buttonContainer = ref<HTMLElement | null>(null)
const ready = ref(false)
const failed = ref(false)
const loading = ref(false)

let scriptPromise: Promise<void> | null = null

function loadGoogleScript(): Promise<void> {
  if (typeof window === 'undefined') return Promise.resolve()
  if (window.google?.accounts?.id) return Promise.resolve()
  if (scriptPromise) return scriptPromise

  const pending = new Promise<void>((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>('script[src="https://accounts.google.com/gsi/client"]')
    const script = existing || document.createElement('script')
    const timer = window.setTimeout(() => fail(), 10000)
    function fail() {
      window.clearTimeout(timer)
      script.remove()
      reject(new Error('Failed to load Google Sign-In'))
    }
    script.src = 'https://accounts.google.com/gsi/client'
    script.async = true
    script.defer = true
    script.addEventListener('load', () => { window.clearTimeout(timer); resolve() }, { once: true })
    script.addEventListener('error', fail, { once: true })
    if (!existing) document.head.appendChild(script)
  }).catch((error) => { scriptPromise = null; throw error })
  scriptPromise = pending
  return pending
}

async function renderGoogleButton() {
  if (!clientId || !buttonContainer.value || loading.value) return
  loading.value = true
  failed.value = false
  try {
    await loadGoogleScript()
    const gsi = window.google?.accounts?.id
    if (!gsi) {
      scriptPromise = null
      document.querySelector('script[src="https://accounts.google.com/gsi/client"]')?.remove()
      throw new Error('Google Sign-In did not initialize')
    }
    if (!buttonContainer.value) return
    gsi.initialize({
      client_id: clientId,
      callback: (response) => {
        if (props.disabled) return
        if (response.credential) {
          emit('credential', response.credential)
        } else {
          emit('error', 'Google sign-in was cancelled or could not be completed.')
        }
      },
    })
    const width = Math.min(Math.max(buttonContainer.value.offsetWidth || 320, 240), 400)
    gsi.renderButton(buttonContainer.value, {
      theme: 'outline',
      size: 'large',
      shape: 'pill',
      text: props.mode === 'signup' ? 'signup_with' : 'signin_with',
      width,
    })
    ready.value = true
  } catch {
    failed.value = true
    emit('error', 'Google sign-in is temporarily unavailable. Use email instead.')
  } finally {
    loading.value = false
  }
}
onMounted(renderGoogleButton)
</script>

<template>
  <p v-if="!clientId" class="text-sm text-muted">Google sign-in is currently unavailable. Please sign in with email.</p>
  <div v-if="clientId" class="space-y-4">
    <div class="relative">
      <span
        v-if="lastUsed"
        class="pointer-events-none absolute -top-2.5 right-2 z-10 rounded-full border border-gold/30 bg-nzuri-blush px-2.5 py-0.5 text-[11px] font-medium text-dark shadow-xs"
      >
        Last used
      </span>
      <div
        ref="buttonContainer"
        class="flex min-h-[44px] w-full items-center justify-center transition-opacity"
        :class="disabled ? 'pointer-events-none opacity-60' : ''"
      />
      <button v-if="failed" type="button" class="w-full text-sm underline" @click="renderGoogleButton">Retry Google sign-in</button>
    </div>
    <div class="relative flex items-center" aria-hidden="true">
      <div class="flex-grow border-t border-primary/50" />
      <span class="mx-3 text-xs uppercase tracking-wider text-muted">or</span>
      <div class="flex-grow border-t border-primary/50" />
    </div>
  </div>
</template>
