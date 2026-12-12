import { beforeEach, describe, expect, it } from 'vitest'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ProductCard from '@/components/product/ProductCard.vue'
import { useCartStore } from '@/stores/cart'
import { extractColorOptions, inferColorHex } from '@/utils/productColors'
import type { Product } from '@/types'

const bonnetProduct: Product = {
  id: 'bonnet-1',
  category: 'cat-acc',
  category_name: 'Accessories',
  title: 'Satin Bonnet',
  slug: 'satin-bonnet',
  description: 'Luxury double-lined satin bonnet',
  price: '120.00',
  stock: 5,
  is_in_stock: true,
  images: [
    { id: 'img-teal', image: '/teal.webp', alt_text: 'Satin Bonnet — Teal', color_name: 'Teal', color_hex: '#1f6885', is_primary: true },
    { id: 'img-fuchsia', image: '/fuchsia.webp', alt_text: 'Satin Bonnet — Fuchsia', color_name: 'Fuchsia', color_hex: '#d82c6e', is_primary: false },
    { id: 'img-bronze', image: '/bronze.webp', alt_text: 'Satin Bonnet — Bronze', color_name: 'Bronze', color_hex: '#c2987e', is_primary: false },
  ],
  rating: 5,
  review_count: 4,
  created_at: '2026-12-01T00:00:00Z',
}

describe('Colour variations & cycling', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
  })

  it('infers swatch hex values including common fuschia/fuchsia spelling', () => {
    expect(inferColorHex('fuschia')).toBe('#d82c6e')
    expect(inferColorHex('Teal')).toBe('#1f6885')
    expect(inferColorHex('Bronze')).toBe('#c2987e')
    expect(extractColorOptions(bonnetProduct.images).map(o => o.name)).toEqual(['Teal', 'Fuchsia', 'Bronze'])
  })

  it('cycles product card photos cleanly and adds separate colour lines to guest cart', async () => {
    const wrapper = mount(ProductCard, {
      props: { product: bonnetProduct },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })

    // Keep action/swatch buttons outside the image frame
    expect(wrapper.get('div.aspect-\\[3\\/4\\]').findAll('button')).toHaveLength(0)

    // Defaults to first colour (Teal)
    const imgs = wrapper.findAll('img.card-variant-img')
    expect(imgs).toHaveLength(3)
    expect(imgs[0]?.classes()).toContain('is-selected')
    expect(wrapper.getComponent(RouterLinkStub).props('to')).toBe('/product/satin-bonnet?color=Teal')

    const cartStore = useCartStore()
    await wrapper.get('button[aria-label="Add Satin Bonnet to cart"]').trigger('click')
    await flushPromises()
    expect(cartStore.items).toHaveLength(1)
    expect(cartStore.items[0]?.selected_color).toBe('Teal')

    // Switch swatch to Fuchsia -> transitions active image and adds distinct cart line
    await wrapper.get('button[role="radio"][aria-label="Fuchsia"]').trigger('click')
    expect(imgs[1]?.classes()).toContain('is-selected')
    expect(imgs[0]?.classes()).toContain('is-hidden')
    expect(wrapper.getComponent(RouterLinkStub).props('to')).toBe('/product/satin-bonnet?color=Fuchsia')

    await wrapper.get('button[aria-label="Add Satin Bonnet to cart"]').trigger('click')
    await flushPromises()
    expect(cartStore.items).toHaveLength(2)
    expect(cartStore.items.map(i => i.selected_color)).toEqual(['Teal', 'Fuchsia'])
  })
})
