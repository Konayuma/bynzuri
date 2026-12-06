<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { CheckCircle2, Loader2, Smartphone, XCircle, CircleHelp } from '@lucide/vue'
import BaseButton from '@/components/base/BaseButton.vue'
import BaseInput from '@/components/base/BaseInput.vue'
import { useDialogFocus } from '@/composables/useDialogFocus'
import { isZambianMobileMoneyPhone } from '@/utils/formValidation'

const props = defineProps<{
  status: 'processing' | 'success' | 'failed' | 'unknown'
  message: string
  method: string
  phone: string
  canRetry: boolean
  busy: boolean
}>()
const emit = defineEmits<{
  retry: [payload: { method: string; phone: string }]
  check: []
  'view-order': []
}>()

const networks = [
  { value: 'mtn_momo', label: 'MTN' },
  { value: 'airtel_money', label: 'Airtel' },
]

const root = ref<HTMLElement | null>(null)
const retryMethod = ref(props.method)
const retryPhone = ref(props.phone)
const phoneError = ref('')

watch(() => props.method, value => { retryMethod.value = value })
watch(() => props.phone, value => { retryPhone.value = value })
watch(retryPhone, () => { phoneError.value = '' })

useDialogFocus(() => true, root, () => {})
watch(() => props.status, async () => {
  await nextTick()
  root.value?.focus()
})

function submitRetry() {
  if (props.busy) return
  if (!isZambianMobileMoneyPhone(retryPhone.value)) {
    phoneError.value = 'Enter a valid Zambian mobile number, for example 0971234567 or +260971234567.'
    return
  }
  emit('retry', { method: retryMethod.value, phone: retryPhone.value.trim() })
}
</script>

<template>
  <div
    ref="root"
    tabindex="-1"
    role="dialog"
    aria-modal="true"
    aria-label="Payment status"
    class="fixed inset-0 z-50 overflow-y-auto overscroll-contain bg-white/95 backdrop-blur-sm focus:outline-none"
  >
    <div class="flex min-h-full items-center justify-center px-4 py-8">
      <div class="w-full max-w-sm text-center">
        <div role="status" aria-live="polite" class="sr-only">{{ message }}</div>

        <div v-if="status === 'processing'" class="space-y-4">
          <Loader2 class="mx-auto h-12 w-12 animate-spin text-gold motion-reduce:animate-none" aria-hidden="true" />
          <h2 class="font-heading text-xl font-semibold text-dark">Processing Payment</h2>
          <p class="text-sm text-muted break-words">{{ message }}</p>
          <div class="flex items-center justify-center gap-2 text-xs text-muted">
            <Smartphone class="h-4 w-4" aria-hidden="true" />
            <span>Keep this page open while you approve the prompt</span>
          </div>
          <button type="button" class="mx-auto block min-h-11 px-3 text-sm text-dark underline underline-offset-4" @click="emit('view-order')">View order status</button>
        </div>

        <div v-else-if="status === 'success'" class="space-y-4">
          <CheckCircle2 class="mx-auto h-12 w-12 text-green-600" aria-hidden="true" />
          <h2 class="font-heading text-xl font-semibold text-dark">Payment Confirmed</h2>
          <p class="text-sm text-muted">{{ message }}</p>
        </div>

        <div v-else-if="status === 'unknown'" class="space-y-4">
          <CircleHelp class="mx-auto h-12 w-12 text-amber-600" aria-hidden="true" />
          <h2 class="font-heading text-xl font-semibold text-dark">We couldn't confirm your payment</h2>
          <p class="text-sm text-muted break-words">{{ message }}</p>
          <BaseButton variant="secondary" full-width :loading="busy" @click="emit('check')">
            {{ busy ? 'Checking…' : 'Check again' }}
          </BaseButton>
          <button type="button" class="mx-auto block min-h-11 px-3 text-sm text-dark underline underline-offset-4" @click="emit('view-order')">View order</button>
        </div>

        <div v-else class="space-y-4">
          <XCircle class="mx-auto h-12 w-12 text-red-600" aria-hidden="true" />
          <h2 class="font-heading text-xl font-semibold text-dark">Payment not completed</h2>
          <p class="text-sm text-muted break-words">{{ message }}</p>

          <form v-if="canRetry" novalidate class="space-y-4 rounded-[16px] border border-primary/40 bg-white p-4 text-left" @submit.prevent="submitRetry">
            <fieldset>
              <legend class="mb-1.5 block text-sm font-semibold text-dark">Network</legend>
              <div class="grid grid-cols-2 gap-2">
                <label
                  v-for="network in networks"
                  :key="network.value"
                  class="flex min-h-12 cursor-pointer items-center justify-center rounded-[14px] border text-sm font-medium text-dark transition-colors focus-within:ring-2 focus-within:ring-gold/50"
                  :class="retryMethod === network.value ? 'border-gold bg-gold/10' : 'border-primary/40 hover:border-primary'"
                >
                  <input v-model="retryMethod" type="radio" name="retry_payment_method" :value="network.value" class="sr-only" />
                  {{ network.label }}
                </label>
              </div>
            </fieldset>
            <BaseInput
              id="retry_payment_phone"
              v-model="retryPhone"
              label="Mobile money number"
              type="tel"
              inputmode="tel"
              autocomplete="tel"
              required
              :error="phoneError"
              placeholder="260xxxxxxxxx"
            />
            <BaseButton type="submit" variant="secondary" full-width :loading="busy">
              {{ busy ? 'Sending…' : 'Send prompt again' }}
            </BaseButton>
          </form>

          <BaseButton v-if="!canRetry" variant="secondary" full-width @click="emit('view-order')">View order</BaseButton>
          <button v-else type="button" class="mx-auto block min-h-11 px-3 text-sm text-dark underline underline-offset-4" @click="emit('view-order')">View order</button>
        </div>
      </div>
    </div>
  </div>
</template>
