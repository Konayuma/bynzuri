<script setup lang="ts">
import type { Product } from '@/types'
import { useCartStore } from '@/stores/cart'
import { useWishlistStore } from '@/stores/wishlist'
import { useUIStore } from '@/stores/ui'
import { Check, Heart, ShoppingBag } from '@lucide/vue'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { PRODUCT_CARD_SIZES, signatureImage } from '@/utils/productImage'
import { extractColorOptions } from '@/utils/productColors'
import { trackEvent } from '@/services/analytics.service'

const props = defineProps<{
  product: Product
}>()

const cartStore = useCartStore()
const uiStore = useUIStore()
const cartError = ref('')
const adding = ref(false)
const added = ref(false)
let addedTimer: ReturnType<typeof setTimeout> | undefined
const wishlistStore = useWishlistStore()
const imageFailed = ref(false)
const fallbackFailed = ref(false)
const imageLoading = ref(true)

const colorOptions = computed(() => extractColorOptions(props.product.images))
const selectedColor = ref(colorOptions.value[0]?.name || '')
const activeImageIndex = computed(() => {
  if (selectedColor.value && colorOptions.value.length > 0) {
    const found = colorOptions.value.find(c => c.name === selectedColor.value)
    if (found) return found.imageIndex
  }
  return 0
})

const productLink = computed(() =>
  selectedColor.value && colorOptions.value.length > 0
    ? `/product/${props.product.slug}?color=${encodeURIComponent(selectedColor.value)}`
    : `/product/${props.product.slug}`,
)

// Sized copies apply only while the uploaded image is shown, not the packaged fallback.
const uploadedImage = computed(() => imageFailed.value ? undefined : props.product.images?.[activeImageIndex.value] ?? props.product.images?.[0])
const localProductImage = computed(() => !imageFailed.value && uploadedImage.value?.image || (!fallbackFailed.value && signatureImage(props.product.slug)) || undefined)

watch(
  () => props.product,
  () => {
    imageFailed.value = false
    fallbackFailed.value = false
    imageLoading.value = true
    selectedColor.value = extractColorOptions(props.product.images)[0]?.name || ''
  },
)
onBeforeUnmount(() => { if (addedTimer) clearTimeout(addedTimer) })

function selectColor(name: string) {
  if (selectedColor.value === name) return
  selectedColor.value = name
  trackEvent('product_click', {
    product_id: props.product.id,
    product_slug: props.product.slug,
    metadata: { color: name },
  })
}

function handleImageError() {
  if (!imageFailed.value && uploadedImage.value?.image) imageFailed.value = true
  else fallbackFailed.value = true
  imageLoading.value = Boolean(localProductImage.value)
}

function onVariantLoad(colorName: string) {
  if (colorName === selectedColor.value) imageLoading.value = false
}

function onVariantError(colorName: string) {
  if (colorName === selectedColor.value) handleImageError()
}

async function handleAddToCart(e: Event) {
  e.stopPropagation()
  if (adding.value || !props.product.is_in_stock) return
  adding.value = true
  cartError.value = ''
  const chosenColor = colorOptions.value.length > 0 ? (selectedColor.value || colorOptions.value[0]?.name || '') : ''
  try {
    await cartStore.addToCart(props.product, 1, chosenColor)
    added.value = true
    const label = chosenColor ? `${props.product.title} (${chosenColor})` : props.product.title
    uiStore.showToast(`Added ${label} to your bag`, {
      actionLabel: 'View bag',
      onAction: () => uiStore.openCart(),
    })
    if (addedTimer) clearTimeout(addedTimer)
    addedTimer = setTimeout(() => { added.value = false }, 1500)
  } catch {
    cartError.value = cartStore.error
  } finally {
    adding.value = false
  }
}

function handleToggleWishlist(e: Event) {
  e.stopPropagation()
  const removing = wishlistStore.isWishlisted(props.product.id)
  wishlistStore.toggle(props.product)
  if (!removing) {
    trackEvent('wishlist_add', { product_id: props.product.id, product_slug: props.product.slug })
  }
  uiStore.showToast(removing ? 'Removed from your wishlist.' : 'Added to your wishlist.')
}

function handleProductClick() {
  trackEvent('product_click', { product_id: props.product.id, product_slug: props.product.slug })
}
</script>

<template>
  <div class="group flex flex-col h-full">
    <div class="relative aspect-[3/4] rounded-[20px] overflow-hidden bg-primary/20 mb-2.5 sm:mb-3">
      <router-link :to="productLink" :aria-label="`View ${product.title}`" class="block w-full h-full focus-visible:outline-2 focus-visible:outline-offset-[-3px] focus-visible:outline-gold" @click="handleProductClick">
        <div v-if="localProductImage && imageLoading" class="absolute inset-0 bg-primary/30 motion-safe:animate-pulse pointer-events-none" aria-hidden="true" />

        <!-- Multi-colour crossfade stack when colour variations exist -->
        <template v-if="colorOptions.length > 1 && !imageFailed">
          <picture v-for="opt in colorOptions" :key="opt.image.id" class="contents">
            <source v-if="opt.image.srcset_avif" type="image/avif" :srcset="opt.image.srcset_avif" :sizes="PRODUCT_CARD_SIZES" />
            <img
              :src="opt.image.image"
              :srcset="opt.image.srcset || undefined"
              :sizes="opt.image.srcset ? PRODUCT_CARD_SIZES : undefined"
              :width="opt.image.width || undefined"
              :height="opt.image.height || undefined"
              :alt="opt.image.alt_text || `${product.title} — ${opt.name}`"
              class="card-variant-img absolute inset-0 w-full h-full object-cover"
              :class="[
                opt.name === selectedColor ? 'is-selected' : 'is-hidden',
                { 'opacity-0': imageLoading && opt.name === selectedColor, 'is-out-of-stock': !imageLoading && !product.is_in_stock && opt.name === selectedColor },
              ]"
              loading="lazy"
              decoding="async"
              @load="onVariantLoad(opt.name)"
              @error="onVariantError(opt.name)"
            />
          </picture>
        </template>

        <!-- Standard single-image path -->
        <picture v-else-if="localProductImage" class="contents">
          <source v-if="uploadedImage?.srcset_avif" type="image/avif" :srcset="uploadedImage.srcset_avif" :sizes="PRODUCT_CARD_SIZES" />
          <img
            :src="localProductImage"
            :srcset="uploadedImage?.srcset || undefined"
            :sizes="uploadedImage?.srcset ? PRODUCT_CARD_SIZES : undefined"
            :width="uploadedImage?.width || undefined"
            :height="uploadedImage?.height || undefined"
            :alt="product.title"
            class="card-single-img relative w-full h-full object-cover"
            :class="{ 'opacity-0': imageLoading, 'opacity-70': !imageLoading && !product.is_in_stock }"
            loading="lazy"
            decoding="async"
            @load="imageLoading = false"
            @error="handleImageError"
          />
        </picture>
        <div v-else class="w-full h-full flex items-center justify-center text-muted">
          <svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><rect width="18" height="18" x="3" y="3" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/></svg>
        </div>
      </router-link>
    </div>

    <div class="flex items-start justify-between gap-1.5 mb-0.5">
      <p class="text-[11px] sm:text-xs text-muted uppercase tracking-wider truncate pt-1">
        {{ product.category_name }}
      </p>
      <button
        type="button"
        class="shrink-0 -mt-1 -mr-1.5 w-11 h-11 rounded-full flex items-center justify-center hover:bg-primary/25 transition-colors motion-safe:active:scale-[0.96] focus-visible:outline-2 focus-visible:outline-gold"
        :aria-label="wishlistStore.isWishlisted(product.id) ? 'Remove from wishlist' : 'Add to wishlist'"
        :aria-pressed="wishlistStore.isWishlisted(product.id)"
        @click="handleToggleWishlist"
      >
        <Heart
          class="w-4 h-4 motion-safe:transition-transform motion-safe:duration-200"
          :class="wishlistStore.isWishlisted(product.id) ? 'text-red-500 fill-red-500 scale-110' : 'text-dark'"
        />
      </button>
    </div>

    <h3 class="text-sm font-medium text-dark leading-snug mb-1 line-clamp-2">
      <router-link :to="productLink" class="hover:text-gold transition-colors focus-visible:outline-2 focus-visible:outline-gold" @click="handleProductClick">
        {{ product.title }}
      </router-link>
    </h3>
    <p class="text-sm font-bold text-dark tabular-nums">
      <span v-if="Number(product.effective_discount_percent ?? product.discount_percent) > 0" class="mr-1.5 font-normal text-muted line-through">K{{ product.price }}</span>K{{ product.sale_price ?? product.price }}
    </p>

    <!-- Interactive colour swatches when product has colour variations -->
    <div
      v-if="colorOptions.length > 0"
      class="mt-2 flex flex-wrap items-center gap-1"
      role="radiogroup"
      :aria-label="`Choose colour for ${product.title}`"
    >
      <button
        v-for="opt in colorOptions"
        :key="opt.name"
        type="button"
        role="radio"
        :aria-checked="selectedColor === opt.name"
        :aria-label="opt.name"
        :title="opt.name"
        class="swatch-hit relative grid h-8 w-8 place-items-center rounded-full focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-gold"
        @click="selectColor(opt.name)"
      >
        <span
          class="swatch-dot block h-4 w-4 rounded-full"
          :class="selectedColor === opt.name ? 'ring-2 ring-dark ring-offset-2 ring-offset-background' : ''"
          :style="{ backgroundColor: opt.hex }"
        />
      </button>
      <span class="ml-1 text-xs text-muted truncate">{{ selectedColor }}</span>
    </div>

    <div class="mt-auto pt-3">
      <button
        type="button"
        class="cart-btn w-full min-h-10 sm:min-h-11 px-3 rounded-full text-xs sm:text-sm font-semibold tracking-wide flex items-center justify-center gap-2 disabled:cursor-not-allowed focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold"
        :class="!product.is_in_stock
          ? 'bg-stone-200 text-stone-700'
          : added
            ? 'bg-success text-white'
            : 'bg-dark text-background hover:bg-dark/90 disabled:opacity-60'"
        :disabled="adding || !product.is_in_stock"
        :aria-busy="adding || undefined"
        :aria-label="!product.is_in_stock ? `${product.title} is out of stock` : `Add ${product.title} to cart`"
        @click="handleAddToCart"
      >
        <Check v-if="added" class="w-4 h-4 shrink-0 motion-safe:animate-[cart-confirm_220ms_cubic-bezier(0.23,1,0.32,1)]" aria-hidden="true" />
        <ShoppingBag v-else-if="product.is_in_stock" class="w-4 h-4 shrink-0" aria-hidden="true" />
        <span class="truncate">{{ !product.is_in_stock ? 'Out of Stock' : adding ? 'Adding…' : added ? 'Added to Cart' : 'Add to Cart' }}</span>
      </button>
    </div>

    <span class="sr-only" aria-live="polite">{{ added ? `${product.title} added to cart` : '' }}</span>
    <p v-if="cartError" role="alert" class="mt-1.5 text-xs sm:text-sm text-red-700">{{ cartError }}</p>
  </div>
</template>

<style scoped>
.card-single-img {
  transition:
    transform 420ms cubic-bezier(0.23, 1, 0.32, 1),
    opacity 200ms ease;
}
.card-variant-img {
  transition:
    opacity 220ms cubic-bezier(0.23, 1, 0.32, 1),
    transform 220ms cubic-bezier(0.23, 1, 0.32, 1);
}
.card-variant-img.is-selected {
  opacity: 1;
  transform: scale(1);
}
.card-variant-img.is-selected.is-out-of-stock {
  opacity: 0.7;
}
.card-variant-img.is-hidden {
  opacity: 0;
  transform: scale(0.985);
  pointer-events: none;
}
.swatch-dot {
  box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.14);
  transition: transform 140ms cubic-bezier(0.23, 1, 0.32, 1);
}
.swatch-hit:active .swatch-dot {
  transform: scale(0.95);
}
.cart-btn {
  transition:
    transform 140ms cubic-bezier(0.23, 1, 0.32, 1),
    background-color 160ms ease,
    color 160ms ease;
}
.cart-btn:not(:disabled):active {
  transform: scale(0.96);
}
@media (hover: hover) and (pointer: fine) {
  .group:hover .card-single-img,
  .group:hover .card-variant-img.is-selected {
    transform: scale(1.03);
  }
  .swatch-hit:hover .swatch-dot {
    transform: scale(1.12);
  }
}
@media (prefers-reduced-motion: reduce) {
  .card-single-img,
  .card-variant-img,
  .swatch-dot,
  .cart-btn {
    transition: opacity 160ms ease, background-color 160ms ease;
  }
  .card-variant-img.is-selected,
  .card-variant-img.is-hidden {
    transform: none;
  }
}
@keyframes cart-confirm {
  from { opacity: 0; transform: scale(0.85); }
  to { opacity: 1; transform: scale(1); }
}
</style>
