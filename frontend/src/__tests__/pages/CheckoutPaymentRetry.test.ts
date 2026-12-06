import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import CheckoutPage from '@/pages/checkout/CheckoutPage.vue'
import { useCartStore } from '@/stores/cart'
import { useUserStore } from '@/stores/user'
import { orderService } from '@/services/order.service'
import { paymentService, type Payment } from '@/services/payment.service'

vi.mock('@/services/order.service', () => ({ orderService: {
  getProvinces: vi.fn().mockResolvedValue([{ id: 'p1', name: 'Lusaka' }]),
  getTowns: vi.fn().mockResolvedValue([{ id: 't1', name: 'Lusaka' }]),
  getDeliveryMethods: vi.fn().mockResolvedValue([{ id: 'd1', name: 'Delivery', price: '10', estimated_days: '2 days' }]),
  createOrder: vi.fn(),
  getOrder: vi.fn(),
} }))
vi.mock('@/services/payment.service', () => ({ paymentService: {
  initiatePayment: vi.fn(),
  getPaymentStatus: vi.fn(),
  pollPaymentStatus: vi.fn(),
} }))
vi.mock('@/services/address.service', () => ({ addressService: { getAddresses: vi.fn().mockResolvedValue([]), createAddress: vi.fn() } }))

const order = { id: 'o1', user: 'u', items: [], total_amount: '100.00', delivery_fee: '10.00', grand_total: '110.00', status: 'awaiting_payment' as const, province: 'p1', town: 't1', delivery_method: 'd1', payment_method: 'mtn_momo', created_at: '' }
const payment = (overrides: Partial<Payment>): Payment => ({ id: 'pay', order: 'o1', method: 'mtn_momo', operator: 'mtn', amount: '110.00', currency: 'ZMW', status: 'processing', transaction_reference: '', lenco_reference: '', phone: '260971234567', fee: null, account_name: '', created_at: '', ...overrides })

describe('checkout payment retry', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    sessionStorage.clear()
    document.body.innerHTML = ''
    document.body.style.overflow = ''
    vi.mocked(orderService.createOrder).mockReset().mockResolvedValue(order)
    vi.mocked(orderService.getOrder).mockReset().mockResolvedValue(order)
    vi.mocked(paymentService.initiatePayment).mockReset()
    vi.mocked(paymentService.getPaymentStatus).mockReset()
    vi.mocked(paymentService.pollPaymentStatus).mockReset()
  })

  function mountCheckout() {
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: CheckoutPage }, { path: '/order/confirmation/:id', component: { template: '<div />' } }] })
    return mount(CheckoutPage, { attachTo: document.body, global: { plugins: [router] } })
  }
  const button = (wrapper: ReturnType<typeof mount>, text: string) => wrapper.findAll('button').find(b => b.text().includes(text))
  async function selectDropdownOption(wrapper: ReturnType<typeof mount>, triggerId: string, label: string) {
    await wrapper.get(triggerId).trigger('click')
    Array.from(document.body.querySelectorAll<HTMLButtonElement>('[role="option"]')).find(el => el.textContent?.trim() === label)!.click()
    await flushPromises()
  }
  async function reachPaymentAndSubmit() {
    const cart = useCartStore()
    cart.cart = { id: 'cart', items: [{ id: 'line', quantity: 1, total_price: '100.00', product: { id: 'p', title: 'Oil', slug: 'oil', category: 'c', category_name: 'Care', description: '', price: '100.00', stock: 2, is_in_stock: true, images: [], rating: 0, review_count: 0, created_at: '' } }], subtotal: '100.00', total: '100.00', item_count: 1 }
    vi.spyOn(cart, 'fetchCart').mockResolvedValue()
    const wrapper = mountCheckout()
    await flushPromises()
    await wrapper.get('#phone').setValue('0971234567')
    await selectDropdownOption(wrapper, '#province', 'Lusaka')
    await selectDropdownOption(wrapper, '#town', 'Lusaka')
    await wrapper.get('#street_address').setValue('123 Main Street')
    await button(wrapper, 'Continue')!.trigger('click')
    await flushPromises()
    await wrapper.get('input[name=delivery_method]').setValue()
    await button(wrapper, 'Continue')!.trigger('click')
    await flushPromises()
    await wrapper.get('input[name=payment_method][value=mtn_momo]').setValue()
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    return wrapper
  }

  it('retries in place after a failed payment', async () => {
    vi.mocked(paymentService.initiatePayment).mockResolvedValueOnce(payment({ status: 'failed' })).mockResolvedValueOnce(payment({ status: 'success' }))
    const wrapper = await reachPaymentAndSubmit()
    expect(wrapper.text()).toContain('Payment not completed')
    expect((wrapper.get('#retry_payment_phone').element as HTMLInputElement).value).toBe('0971234567')
    await button(wrapper, 'Send prompt again')!.trigger('click')
    await flushPromises()
    expect(orderService.createOrder).toHaveBeenCalledTimes(1)
    expect(paymentService.initiatePayment).toHaveBeenCalledTimes(2)
    expect(paymentService.initiatePayment).toHaveBeenLastCalledWith('o1', 'mtn_momo', '260971234567')
    expect(wrapper.text()).toContain('Payment Confirmed')
    wrapper.unmount()
  })

  it('retries with the network and number chosen on the retry screen', async () => {
    vi.mocked(paymentService.initiatePayment).mockResolvedValueOnce(payment({ status: 'failed' })).mockResolvedValueOnce(payment({ status: 'success' }))
    const wrapper = await reachPaymentAndSubmit()
    await wrapper.get('input[name=retry_payment_method][value=airtel_money]').setValue()
    await wrapper.get('#retry_payment_phone').setValue('0977654321')
    await button(wrapper, 'Send prompt again')!.trigger('click')
    await flushPromises()
    expect(paymentService.initiatePayment).toHaveBeenLastCalledWith('o1', 'airtel_money', '260977654321')
    wrapper.unmount()
  })

  it('sends one request when Send prompt again is double-tapped', async () => {
    vi.mocked(paymentService.initiatePayment).mockResolvedValueOnce(payment({ status: 'failed' })).mockReturnValueOnce(new Promise(() => {}))
    const wrapper = await reachPaymentAndSubmit()
    const retry = button(wrapper, 'Send prompt again')!
    retry.element.click()
    retry.element.click()
    await flushPromises()
    expect(paymentService.initiatePayment).toHaveBeenCalledTimes(2)
    wrapper.unmount()
  })

  it('polls instead of failing when retry returns the existing processing payment', async () => {
    vi.mocked(paymentService.initiatePayment).mockResolvedValueOnce(payment({ status: 'failed' })).mockResolvedValueOnce(payment({ status: 'processing' }))
    vi.mocked(paymentService.pollPaymentStatus).mockResolvedValue(payment({ status: 'success' }))
    const wrapper = await reachPaymentAndSubmit()
    await button(wrapper, 'Send prompt again')!.trigger('click')
    await flushPromises()
    expect(paymentService.pollPaymentStatus).toHaveBeenCalledWith('o1')
    expect(wrapper.text()).toContain('Payment Confirmed')
    wrapper.unmount()
  })

  it('offers no retry when the provider denied access', async () => {
    vi.mocked(paymentService.initiatePayment).mockResolvedValueOnce(payment({ status: 'failed', failure_reason: 'provider_access_denied' }))
    const wrapper = await reachPaymentAndSubmit()
    expect(wrapper.text()).toContain('Payment not completed')
    expect(wrapper.text()).not.toContain('Send prompt again')
    expect(button(wrapper, 'View order')).toBeTruthy()
    wrapper.unmount()
  })

  it('Check again moves an unknown payment to failed with retry', async () => {
    vi.mocked(paymentService.initiatePayment).mockResolvedValueOnce(payment({ status: 'processing' }))
    vi.mocked(paymentService.pollPaymentStatus).mockRejectedValueOnce(new Error('Payment timeout'))
    vi.mocked(paymentService.getPaymentStatus).mockResolvedValueOnce(payment({ status: 'failed' }))
    const wrapper = await reachPaymentAndSubmit()
    expect(wrapper.text()).toContain("We couldn't confirm your payment")
    expect(wrapper.text()).not.toContain('Send prompt again')
    await button(wrapper, 'Check again')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Send prompt again')
    wrapper.unmount()
  })

  it('Check again keeps the unknown state when the status still cannot be read', async () => {
    vi.mocked(paymentService.initiatePayment).mockRejectedValueOnce(new Error('network'))
    vi.mocked(paymentService.getPaymentStatus).mockRejectedValueOnce(new Error('network'))
    const wrapper = await reachPaymentAndSubmit()
    await button(wrapper, 'Check again')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain("We couldn't confirm your payment")
    expect(wrapper.text()).not.toContain('Send prompt again')
    wrapper.unmount()
  })

  it('opens the retry screen when returning to an order with no payment', async () => {
    const user = useUserStore()
    user.user = { id: 'user-1', email: 'ada@example.com', first_name: 'Ada', last_name: 'Banda', phone: '260971234567', role: 'customer', is_staff: false }
    sessionStorage.setItem('bynzuri_checkout_attempt', JSON.stringify({ key: 'k1', orderId: 'o1', userId: 'user-1' }))
    vi.mocked(paymentService.getPaymentStatus).mockRejectedValueOnce({ response: { status: 404 } })
    const wrapper = mountCheckout()
    await flushPromises()
    expect(wrapper.text()).toContain('Send prompt again')
    expect((wrapper.get('#retry_payment_phone').element as HTMLInputElement).value).toBe('260971234567')
    wrapper.unmount()
  })

  it('resumes a returning customer into the retry screen prefilled from the failed payment', async () => {
    const user = useUserStore()
    user.user = { id: 'user-1', email: 'ada@example.com', first_name: 'Ada', last_name: 'Banda', phone: '260971234567', role: 'customer', is_staff: false }
    sessionStorage.setItem('bynzuri_checkout_attempt', JSON.stringify({ key: 'k1', orderId: 'o1', userId: 'user-1' }))
    vi.mocked(paymentService.getPaymentStatus).mockResolvedValueOnce(payment({ status: 'failed', method: 'airtel_money', phone: '260977654321' }))
    const wrapper = mountCheckout()
    await flushPromises()
    expect((wrapper.get('#retry_payment_phone').element as HTMLInputElement).value).toBe('260977654321')
    expect((wrapper.get('input[name=retry_payment_method][value=airtel_money]').element as HTMLInputElement).checked).toBe(true)
    wrapper.unmount()
  })

  it('shows a definite failure, not "unknown", when the server rejects the payment request', async () => {
    vi.mocked(paymentService.initiatePayment).mockRejectedValueOnce({ response: { status: 400, data: { detail: 'Order is not awaiting payment.' } } })
    const wrapper = await reachPaymentAndSubmit()
    expect(wrapper.text()).toContain('Payment not completed')
    expect(wrapper.text()).toContain('Order is not awaiting payment.')
    expect(wrapper.text()).toContain('No payment prompt was sent')
    expect(wrapper.text()).not.toContain("We couldn't confirm your payment")
    expect(wrapper.text()).not.toContain('Send prompt again')
    expect(button(wrapper, 'View order')).toBeTruthy()
    wrapper.unmount()
  })

  it('keeps the retry form when the server rejects the number without a reason', async () => {
    vi.mocked(paymentService.initiatePayment).mockRejectedValueOnce({ response: { status: 400, data: { phone: ['Invalid'] } } })
    const wrapper = await reachPaymentAndSubmit()
    expect(wrapper.text()).toContain('Payment not completed')
    expect(wrapper.text()).toContain('Send prompt again')
    wrapper.unmount()
  })

  function restoreAttempt() {
    const user = useUserStore()
    user.user = { id: 'user-1', email: 'ada@example.com', first_name: 'Ada', last_name: 'Banda', phone: '260971234567', role: 'customer', is_staff: false }
    sessionStorage.setItem('bynzuri_checkout_attempt', JSON.stringify({ key: 'k1', orderId: 'o1', userId: 'user-1' }))
  }

  it('returns to a normal checkout when the restored order was cancelled', async () => {
    restoreAttempt()
    vi.mocked(orderService.getOrder).mockResolvedValue({ ...order, status: 'cancelled' })
    const fetchCart = vi.spyOn(useCartStore(), 'fetchCart').mockResolvedValue()
    const wrapper = mountCheckout()
    await flushPromises()
    expect(wrapper.find('[role=dialog]').exists()).toBe(false)
    expect(paymentService.getPaymentStatus).not.toHaveBeenCalled()
    expect(sessionStorage.getItem('bynzuri_checkout_attempt')).toBeNull()
    expect(fetchCart).toHaveBeenCalled()
    expect(wrapper.text()).toContain('previous order was cancelled')
    expect(wrapper.find('#phone').exists()).toBe(true)
    wrapper.unmount()
  })

  it('goes to the order page without touching the cart when the restored order is already paid', async () => {
    restoreAttempt()
    vi.mocked(orderService.getOrder).mockResolvedValue({ ...order, status: 'paid' })
    const cart = useCartStore()
    const clearCart = vi.spyOn(cart, 'clearCart')
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: CheckoutPage }, { path: '/order/confirmation/:id', component: { template: '<div />' } }] })
    const wrapper = mount(CheckoutPage, { attachTo: document.body, global: { plugins: [router] } })
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/order/confirmation/o1')
    expect(wrapper.find('[role=dialog]').exists()).toBe(false)
    expect(clearCart).not.toHaveBeenCalled()
    expect(sessionStorage.getItem('bynzuri_checkout_attempt')).toBeNull()
    wrapper.unmount()
  })
})
