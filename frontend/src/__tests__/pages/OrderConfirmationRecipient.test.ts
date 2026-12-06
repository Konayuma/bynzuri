import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import OrderConfirmationPage from '@/pages/order/OrderConfirmationPage.vue'
import { orderService } from '@/services/order.service'

vi.mock('@/services/order.service', () => ({ orderService: { getOrder: vi.fn() } }))
vi.mock('@/services/payment.service', () => ({ paymentService: {
  getPaymentStatus: vi.fn().mockRejectedValue({ response: { status: 404 } }),
  initiatePayment: vi.fn(),
} }))

const baseOrder = {
  id: 'order-12345678', user: 'u-1', items: [], total_amount: '100.00', delivery_fee: '20.00', grand_total: '120.00',
  status: 'paid' as const, province: 'Lusaka', town: 'Lusaka', delivery_method: 'standard', payment_method: 'mtn_momo',
  created_at: '2026-11-20T10:00:00Z',
}

async function mountWith(recipient_name: string) {
  vi.mocked(orderService.getOrder).mockResolvedValue({ ...baseOrder, recipient_name })
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/order/confirmation/:id', component: OrderConfirmationPage }] })
  await router.push('/order/confirmation/order-12345678')
  await router.isReady()
  const wrapper = mount(OrderConfirmationPage, { global: { plugins: [router] } })
  await flushPromises()
  return wrapper
}

describe('order confirmation recipient', () => {
  it('shows who the order is for when a recipient was given', async () => {
    const wrapper = await mountWith('Mutale Banda')
    expect(wrapper.text()).toContain('Order for')
    expect(wrapper.text()).toContain('Mutale Banda')
  })
  it('shows no recipient row when the order is for the account holder', async () => {
    const wrapper = await mountWith('')
    expect(wrapper.text()).not.toContain('Order for')
  })
})
