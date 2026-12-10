import type { ProductImage } from '@/types'

const signatureImages: Record<string, string> = {
  'growth-elixir': 'growthelixir.webp',
  'nourishing-oil-mix': 'nourishingoilmix.webp',
  'mini-whipped-shea-butter-60g': 'sheabutter.webp',
  'shampoo-bar': 'shampoobar.webp',
  'deep-conditioner': 'deepconditioner.webp',
  'leave-in-conditioner': 'leaveinconditioner.webp',
  'herbal-hair-mist': 'herbalhairmist.webp',
  'exfoliating-toner': 'exfoliatingtoner.webp',
}

export function signatureImage(slug: string): string | undefined {
  const filename = signatureImages[slug]
  return filename ? `/images/products/${filename}` : undefined
}

/** The smallest copy of an uploaded image, for thumbnails in the cart, search and checkout. */
export function thumbnailUrl(image?: Pick<ProductImage, 'image' | 'thumbnail'> | null): string | undefined {
  return image?.thumbnail || image?.image || undefined
}

/** `sizes` for a product card in the storefront grids (2 columns on phones, up to 4 on desktop). */
export const PRODUCT_CARD_SIZES = '(min-width: 1024px) 25vw, (min-width: 768px) 33vw, 50vw'
/** `sizes` for the main image on a product page. */
export const PRODUCT_DETAIL_SIZES = '(min-width: 1024px) 50vw, 100vw'
