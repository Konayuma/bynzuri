import { afterEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

afterEach(() => {
  document.querySelector('script[src="https://accounts.google.com/gsi/client"]')?.remove()
  delete window.google
  vi.unstubAllEnvs()
  vi.resetModules()
})

it('offers a retry when Google fails to load and renders after recovery', async () => {
  vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'test-client')
  const { default: Button } = await import('@/components/auth/GoogleSignInButton.vue')
  let script: HTMLScriptElement
  const append = vi.spyOn(document.head, 'appendChild').mockImplementation((node) => { script = node as HTMLScriptElement; return node })
  const wrapper = mount(Button)
  script!.dispatchEvent(new Event('error'))
  await flushPromises()
  expect(wrapper.text()).toContain('Retry Google sign-in')
  await wrapper.get('button').trigger('click')
  const initialize = vi.fn()
  const renderButton = vi.fn()
  window.google = { accounts: { id: { initialize, renderButton } } }
  script!.dispatchEvent(new Event('load'))
  await flushPromises()
  expect(renderButton).toHaveBeenCalledOnce()
  expect(wrapper.text()).not.toContain('Retry Google sign-in')
  wrapper.unmount()
  append.mockRestore()
})
