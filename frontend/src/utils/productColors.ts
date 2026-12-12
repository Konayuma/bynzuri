import type { Product, ProductImage } from '@/types'

export interface ColorPreset {
  name: string
  hex: string
  aliases?: string[]
}

export interface ProductColorOption {
  name: string
  hex: string
  imageIndex: number
  image: ProductImage
}

export const COLOR_PRESETS: ColorPreset[] = [
  { name: 'Teal', hex: '#1f6885', aliases: ['turquoise', 'ocean'] },
  { name: 'Fuchsia', hex: '#d82c6e', aliases: ['fuschia', 'hot pink', 'magenta'] },
  { name: 'Bronze', hex: '#c2987e', aliases: ['copper', 'warm bronze', 'tan'] },
  { name: 'Champagne', hex: '#e8d5c4', aliases: ['beige', 'nude', 'cream'] },
  { name: 'Rose', hex: '#c98992', aliases: ['blush', 'pink', 'dusty rose'] },
  { name: 'Gold', hex: '#c59b47', aliases: ['golden', 'amber'] },
  { name: 'Burgundy', hex: '#6d213c', aliases: ['wine', 'maroon', 'plum'] },
  { name: 'Emerald', hex: '#1e6b52', aliases: ['green', 'forest'] },
  { name: 'Navy', hex: '#223354', aliases: ['dark blue', 'blue'] },
  { name: 'Lavender', hex: '#b59ec9', aliases: ['lilac', 'purple'] },
  { name: 'Black', hex: '#1f1c1d', aliases: ['onyx', 'midnight'] },
  { name: 'Ivory', hex: '#f6f1ea', aliases: ['white', 'pearl'] },
]

const HEX_RE = /^#[0-9a-fA-F]{6}$/

export function inferColorHex(colorName?: string | null, explicitHex?: string | null): string {
  const trimmedHex = (explicitHex || '').trim()
  if (HEX_RE.test(trimmedHex)) return trimmedHex.toLowerCase()

  const normalized = (colorName || '').trim().toLowerCase()
  if (!normalized) return '#9b666f'

  for (const preset of COLOR_PRESETS) {
    if (
      preset.name.toLowerCase() === normalized ||
      preset.aliases?.some(alias => normalized.includes(alias)) ||
      normalized.includes(preset.name.toLowerCase())
    ) {
      return preset.hex
    }
  }
  return '#9b666f'
}

export function extractColorOptions(images?: ProductImage[] | null): ProductColorOption[] {
  if (!images?.length) return []
  const options: ProductColorOption[] = []
  const seen = new Set<string>()
  images.forEach((img, index) => {
    const name = (img.color_name || '').trim()
    if (!name) return
    const key = name.toLowerCase()
    if (seen.has(key)) return
    seen.add(key)
    options.push({
      name,
      hex: inferColorHex(name, img.color_hex),
      imageIndex: index,
      image: img,
    })
  })
  return options
}

export function imageForColor(product: Product, colorName?: string | null): ProductImage | undefined {
  const target = (colorName || '').trim().toLowerCase()
  if (target && product.images?.length) {
    const matched = product.images.find(img => (img.color_name || '').trim().toLowerCase() === target)
    if (matched) return matched
  }
  return product.images?.[0]
}
