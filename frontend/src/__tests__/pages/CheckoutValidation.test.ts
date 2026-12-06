import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import CheckoutPage from '@/pages/checkout/CheckoutPage.vue'
import { useCartStore } from '@/stores/cart'
import { useUserStore } from '@/stores/user'
import { addressService } from '@/services/address.service'
import { orderService } from '@/services/order.service'
import type { Address } from '@/types'

vi.mock('@/services/order.service', () => ({ orderService: {
  getProvinces: vi.fn().mockResolvedValue([{ id: 'p1', name: 'Lusaka' }]),
  getTowns: vi.fn().mockResolvedValue([{ id: 't1', name: 'Lusaka' }]),
  getDeliveryMethods: vi.fn().mockResolvedValue([{ id: 'd1', name: 'Delivery', price: '10', estimated_days: '2 days' }]),
  createOrder: vi.fn(),
} }))
vi.mock('@/services/payment.service', () => ({ paymentService: {
  initiatePayment: vi.fn().mockResolvedValue({ status: 'success' }),
  getPaymentStatus: vi.fn(),
  pollPaymentStatus: vi.fn(),
} }))

describe('checkout validation', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    sessionStorage.clear()
    vi.mocked(orderService.createOrder).mockReset()
  })

  function mountCheckout() {
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: CheckoutPage }, { path: '/order/confirmation/:id', component: { template: '<div />' } }] })
    return mount(CheckoutPage, { attachTo: document.body, global: { plugins: [router] } })
  }
  const continueButton = (wrapper: ReturnType<typeof mount>) => wrapper.findAll('button').find(button => button.text().includes('Continue'))!
  function withCart() {
    const cart = useCartStore()
    cart.cart = { id: 'cart', items: [{ id: 'line', quantity: 1, total_price: '100.00', product: { id: 'p', title: 'Oil', slug: 'oil', category: 'c', category_name: 'Care', description: '', price: '100.00', stock: 2, is_in_stock: true, images: [], rating: 0, review_count: 0, created_at: '' } }], subtotal: '100.00', total: '100.00', item_count: 1 }
    vi.spyOn(cart, 'fetchCart').mockResolvedValue()
  }
  async function fillAddress(wrapper: ReturnType<typeof mount>) {
    await wrapper.get('#phone').setValue('0971234567')
    await selectDropdownOption(wrapper, '#province', 'Lusaka')
    await selectDropdownOption(wrapper, '#town', 'Lusaka')
    await wrapper.get('#street_address').setValue('123 Main Street')
  }
  async function placeOrder(wrapper: ReturnType<typeof mount>) {
    vi.mocked(orderService.createOrder).mockResolvedValue({ id: 'o1', user: 'u', items: [], total_amount: '100.00', delivery_fee: '10.00', grand_total: '110.00', status: 'awaiting_payment', province: 'p1', town: 't1', delivery_method: 'd1', payment_method: 'mtn_momo', created_at: '' })
    await continueButton(wrapper).trigger('click')
    await flushPromises()
    await wrapper.get('input[name=delivery_method]').setValue()
    await continueButton(wrapper).trigger('click')
    await flushPromises()
    await wrapper.get('input[name=payment_method]').setValue()
    await wrapper.get('form').trigger('submit')
    await flushPromises()
  }

  async function selectDropdownOption(wrapper: ReturnType<typeof mount>, triggerId: string, label: string) {
    await wrapper.get(triggerId).trigger('click')
    const option = Array.from(document.body.querySelectorAll<HTMLButtonElement>('[role="option"]'))
      .find(el => el.textContent?.trim() === label)
    expect(option).toBeTruthy()
    option!.click()
    await flushPromises()
  }

  it('does not advance without valid details and delivery selections', async () => {
    vi.spyOn(useCartStore(), 'fetchCart').mockResolvedValue()
    const wrapper = mountCheckout()
    await flushPromises()
    await continueButton(wrapper).trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Enter a Zambian number')
    expect(wrapper.text()).toContain('Select a province.')
    expect(wrapper.text()).toContain('Step 1 of 3')
    expect(wrapper.find('#first_name').exists()).toBe(false)
    expect(wrapper.find('#last_name').exists()).toBe(false)
    expect(wrapper.find('#email').exists()).toBe(false)
    await fillAddress(wrapper)
    await continueButton(wrapper).trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Step 2 of 3')
    await continueButton(wrapper).trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Select a delivery method.')
    await wrapper.get('input[name=delivery_method]').setValue()
    await continueButton(wrapper).trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Step 3 of 3')
    expect(wrapper.text()).toContain('Delivery details')
    expect(wrapper.text()).toContain('123 Main Street')
    wrapper.unmount()
  })

  it('shows the actual cart subtotal and selected delivery price in the total', async () => {
    withCart()
    const wrapper = mountCheckout()
    await flushPromises()
    await fillAddress(wrapper)
    await continueButton(wrapper).trigger('click')
    await flushPromises()
    await wrapper.get('input[name=delivery_method]').setValue()
    await continueButton(wrapper).trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('K100.00')
    expect(wrapper.text()).toContain('K110.00')
    expect(wrapper.text()).not.toContain('Your cart is empty')
    wrapper.unmount()
  })

  it('shows "Chosen at step 2" for delivery until a method is picked', async () => {
    withCart()
    const wrapper = mountCheckout()
    await flushPromises()
    expect(wrapper.text()).toContain('Chosen at step 2')
    expect(wrapper.text()).not.toContain('K0.00')
    await fillAddress(wrapper)
    await continueButton(wrapper).trigger('click')
    await flushPromises()
    await wrapper.get('input[name=delivery_method]').setValue()
    expect(wrapper.text()).not.toContain('Chosen at step 2')
    wrapper.unmount()
  })

  it('requires a recipient name only when ordering for someone else', async () => {
    withCart()
    const wrapper = mountCheckout()
    await flushPromises()
    expect(wrapper.find('#recipient_name').exists()).toBe(false)
    await fillAddress(wrapper)
    await wrapper.get('#for_someone_else').setValue(true)
    await continueButton(wrapper).trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain("Enter the recipient's name.")
    expect(wrapper.text()).toContain('Step 1 of 3')
    await wrapper.get('#recipient_name').setValue('Mutale Banda')
    await placeOrder(wrapper)
    expect(wrapper.text()).toContain('For: Mutale Banda')
    expect(orderService.createOrder).toHaveBeenCalledWith(expect.objectContaining({ recipient_name: 'Mutale Banda', phone: '0971234567' }))
    wrapper.unmount()
  })

  it('does not send a recipient name after the toggle is switched off', async () => {
    withCart()
    const wrapper = mountCheckout()
    await flushPromises()
    await fillAddress(wrapper)
    await wrapper.get('#for_someone_else').setValue(true)
    await wrapper.get('#recipient_name').setValue('Mutale Banda')
    await wrapper.get('#for_someone_else').setValue(false)
    await placeOrder(wrapper)
    expect(orderService.createOrder).toHaveBeenCalledTimes(1)
    expect(vi.mocked(orderService.createOrder).mock.calls[0]![0].recipient_name).toBeUndefined()
    wrapper.unmount()
  })

  it('focuses the first invalid field when Continue fails', async () => {
    vi.spyOn(useCartStore(), 'fetchCart').mockResolvedValue()
    const wrapper = mountCheckout()
    await flushPromises()
    await continueButton(wrapper).trigger('click')
    await flushPromises()
    expect(document.activeElement?.id).toBe('phone')
    wrapper.unmount()
  })

  it('moves focus to the step heading on step change', async () => {
    vi.spyOn(useCartStore(), 'fetchCart').mockResolvedValue()
    const wrapper = mountCheckout()
    await flushPromises()
    await fillAddress(wrapper)
    await continueButton(wrapper).trigger('click')
    await flushPromises()
    expect(document.activeElement?.tagName).toBe('H2')
    expect(document.activeElement?.textContent).toContain('Delivery method')
    wrapper.unmount()
  })

  it('keeps a typed phone when the default address loads, replaces it when a saved address is tapped', async () => {
    const user = useUserStore()
    user.user = { id: 'user-1', email: 'ada@example.com', first_name: 'Ada', last_name: 'Banda', phone: '260970000000', role: 'customer', is_staff: false }
    vi.spyOn(useCartStore(), 'fetchCart').mockResolvedValue()
    const address: Address = { id: 'a1', province: 'p1', province_name: 'Lusaka', town: 't1', town_name: 'Lusaka', street_address: '9 Saved Road', phone: '260971111111', is_default: true }
    let resolveAddresses!: (value: Address[]) => void
    const list = vi.spyOn(addressService, 'getAddresses').mockReturnValue(new Promise(resolve => { resolveAddresses = resolve }))
    const wrapper = mountCheckout()
    await flushPromises()
    expect(wrapper.text()).toContain('Ordering as Ada Banda')
    await wrapper.get('#phone').setValue('0972222222')
    resolveAddresses([address])
    await flushPromises()
    expect((wrapper.get('#street_address').element as HTMLInputElement).value).toBe('9 Saved Road')
    expect((wrapper.get('#phone').element as HTMLInputElement).value).toBe('0972222222')
    await wrapper.findAll('button').find(button => button.text().includes('9 Saved Road'))!.trigger('click')
    await flushPromises()
    expect((wrapper.get('#phone').element as HTMLInputElement).value).toBe('260971111111')
    wrapper.unmount(); list.mockRestore()
  })

  it('saves an address for the signed-in customer and reuses the default on a later checkout', async () => {
    const user = useUserStore()
    user.user = { id: 'user-1', email: 'ada@example.com', first_name: 'Ada', last_name: 'Banda', phone: '0971234567', role: 'customer', is_staff: false }
    vi.spyOn(useCartStore(), 'fetchCart').mockResolvedValue()
    const address = { id: 'a1', province: 'p1', province_name: 'Lusaka', town: 't1', town_name: 'Lusaka', street_address: '123 Main Street', phone: '0971234567', is_default: true }
    const list = vi.spyOn(addressService, 'getAddresses').mockResolvedValue([])
    const create = vi.spyOn(addressService, 'createAddress').mockRejectedValueOnce(new Error('offline')).mockResolvedValue(address)
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: CheckoutPage }] })
    const wrapper = mount(CheckoutPage, { attachTo: document.body, global: { plugins: [router] } })
    await flushPromises()
    await selectDropdownOption(wrapper, '#province', 'Lusaka')
    await selectDropdownOption(wrapper, '#town', 'Lusaka')
    await wrapper.get('#street_address').setValue('123 Main Street')
    await wrapper.findAll('button').find(button => button.text() === 'Save address')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('could not confirm whether the address was saved')
    expect((wrapper.get('#street_address').element as HTMLInputElement).value).toBe('123 Main Street')
    await wrapper.findAll('button').find(button => button.text() === 'Save address')!.trigger('click')
    await flushPromises()
    expect(create).toHaveBeenCalledWith({ province: 'p1', town: 't1', street_address: '123 Main Street', phone: '0971234567', is_default: true })
    expect(wrapper.text()).toContain('Delivery address saved')
    wrapper.unmount()
    list.mockResolvedValue([address])
    const next = mount(CheckoutPage, { attachTo: document.body, global: { plugins: [router] } })
    await flushPromises()
    expect((next.get('#street_address').element as HTMLInputElement).value).toBe('123 Main Street')
    expect(next.text()).toContain('Lusaka')
    next.unmount(); list.mockRestore(); create.mockRestore()
  })

})
