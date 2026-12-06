import { afterEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import PaymentOverlay from '@/components/checkout/PaymentOverlay.vue'

const base = { status: 'failed' as const, message: 'It did not go through.', method: 'mtn_momo' as const, phone: '260971234567', canRetry: true, busy: false }
const button = (wrapper: ReturnType<typeof mount>, text: string) => wrapper.findAll('button').find(b => b.text().includes(text))

describe('PaymentOverlay', () => {
  afterEach(() => { document.body.innerHTML = ''; document.body.style.overflow = '' })

  it('offers retry with editable network and number when failed and canRetry', async () => {
    const wrapper = mount(PaymentOverlay, { props: base, attachTo: document.body })
    expect((wrapper.get('#retry_payment_phone').element as HTMLInputElement).value).toBe('260971234567')
    await wrapper.get('input[name=retry_payment_method][value=airtel_money]').setValue()
    await wrapper.get('#retry_payment_phone').setValue('0977654321')
    await button(wrapper, 'Send prompt again')!.trigger('click')
    expect(wrapper.emitted('retry')![0]).toEqual([{ method: 'airtel_money', phone: '0977654321' }])
    wrapper.unmount()
  })

  it('does not emit retry for an invalid number and shows the phone error', async () => {
    const wrapper = mount(PaymentOverlay, { props: base, attachTo: document.body })
    await wrapper.get('#retry_payment_phone').setValue('12345')
    await button(wrapper, 'Send prompt again')!.trigger('click')
    expect(wrapper.emitted('retry')).toBeUndefined()
    expect(wrapper.text()).toContain('Enter a valid Zambian mobile number')
    wrapper.unmount()
  })

  it('shows only View order when failed and canRetry is false', async () => {
    const wrapper = mount(PaymentOverlay, { props: { ...base, canRetry: false }, attachTo: document.body })
    expect(wrapper.text()).not.toContain('Send prompt again')
    expect(wrapper.find('#retry_payment_phone').exists()).toBe(false)
    await button(wrapper, 'View order')!.trigger('click')
    expect(wrapper.emitted('view-order')).toHaveLength(1)
    wrapper.unmount()
  })

  it('shows Check again and no retry form when unknown', async () => {
    const wrapper = mount(PaymentOverlay, { props: { ...base, status: 'unknown' }, attachTo: document.body })
    expect(wrapper.find('#retry_payment_phone').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('Send prompt again')
    await button(wrapper, 'Check again')!.trigger('click')
    expect(wrapper.emitted('check')).toHaveLength(1)
    wrapper.unmount()
  })

  it('disables the primary button while busy', () => {
    const failed = mount(PaymentOverlay, { props: { ...base, busy: true }, attachTo: document.body })
    const send = failed.get('button[type=submit]')
    expect(send.text()).toContain('Sending')
    expect(send.attributes('disabled')).toBeDefined()
    failed.unmount()
    const unknown = mount(PaymentOverlay, { props: { ...base, status: 'unknown', busy: true }, attachTo: document.body })
    expect(button(unknown, 'Checking')!.attributes('disabled')).toBeDefined()
    unknown.unmount()
  })

  it('is a labelled modal dialog that announces its message', () => {
    const wrapper = mount(PaymentOverlay, { props: { ...base, status: 'processing', message: 'Check 260971234567 for the MTN prompt.' }, attachTo: document.body })
    const dialog = wrapper.get('[role=dialog]')
    expect(dialog.attributes('aria-modal')).toBe('true')
    expect(wrapper.get('[role=status]').text()).toContain('Check 260971234567')
    wrapper.unmount()
  })
})
