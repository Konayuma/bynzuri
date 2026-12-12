<script setup lang="ts">
import { ref, watch } from 'vue'
import type { ProductImage } from '@/types'
import { ChevronLeft, ChevronRight, ZoomIn, ZoomOut } from '@lucide/vue'
import { PRODUCT_DETAIL_SIZES, thumbnailUrl } from '@/utils/productImage'
import { inferColorHex } from '@/utils/productColors'

const props = defineProps<{
  images: ProductImage[]
  activeIndex?: number
}>()

const emit = defineEmits<{
  'update:activeIndex': [index: number]
}>()

const currentIndex = ref(props.activeIndex ?? 0)
const isZooming = ref(false)
const zoomX = ref(50)
const zoomY = ref(50)
const imgRef = ref<HTMLElement | null>(null)
let touchStartX = 0
let touchStartY = 0

watch(
  () => props.activeIndex,
  (nextIdx) => {
    if (typeof nextIdx === 'number' && nextIdx >= 0 && nextIdx < props.images.length && nextIdx !== currentIndex.value) {
      isZooming.value = false
      currentIndex.value = nextIdx
    }
  },
)

function setIndex(index: number) {
  isZooming.value = false
  currentIndex.value = index
  emit('update:activeIndex', index)
}

function previous() {
  const nextIdx = currentIndex.value > 0 ? currentIndex.value - 1 : props.images.length - 1
  setIndex(nextIdx)
}

function next() {
  const nextIdx = currentIndex.value < props.images.length - 1 ? currentIndex.value + 1 : 0
  setIndex(nextIdx)
}

function updateZoomFromPoint(clientX: number, clientY: number) {
  const rect = imgRef.value?.getBoundingClientRect()
  if (!rect) return
  zoomX.value = Math.max(0, Math.min(100, ((clientX - rect.left) / rect.width) * 100))
  zoomY.value = Math.max(0, Math.min(100, ((clientY - rect.top) / rect.height) * 100))
}

function handleMouseMove(e: MouseEvent) {
  if (!isZooming.value) return
  updateZoomFromPoint(e.clientX, e.clientY)
}

function handleTouchStart(e: TouchEvent) {
  const touch = e.touches[0]
  if (!touch) return
  touchStartX = touch.clientX
  touchStartY = touch.clientY
  if (isZooming.value) {
    updateZoomFromPoint(touch.clientX, touch.clientY)
  }
}

function handleTouchMove(e: TouchEvent) {
  if (!isZooming.value) return
  const touch = e.touches[0]
  if (!touch) return
  e.preventDefault()
  updateZoomFromPoint(touch.clientX, touch.clientY)
}

function handleTouchEnd(e: TouchEvent) {
  if (isZooming.value || props.images.length <= 1) return
  const touch = e.changedTouches[0]
  if (!touch) return
  const dx = touch.clientX - touchStartX
  const dy = touch.clientY - touchStartY
  if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy)) {
    if (dx < 0) next()
    else previous()
  }
}
</script>

<template>
  <div class="space-y-3">
    <div
      ref="imgRef"
      class="relative aspect-square rounded-[20px] overflow-hidden bg-primary/20"
      :class="isZooming ? 'cursor-crosshair touch-none' : 'touch-pan-y'"
      @mousemove="handleMouseMove"
      @touchstart.passive="handleTouchStart"
      @touchmove="handleTouchMove"
      @touchend.passive="handleTouchEnd"
    >
      <picture v-for="(img, index) in images" :key="img.id" class="contents">
        <source v-if="img.srcset_avif" type="image/avif" :srcset="img.srcset_avif" :sizes="PRODUCT_DETAIL_SIZES" />
        <img
          v-show="!isZooming"
          :src="img.image"
          :srcset="img.srcset || undefined"
          :sizes="img.srcset ? PRODUCT_DETAIL_SIZES : undefined"
          :width="img.width || undefined"
          :height="img.height || undefined"
          :alt="img.alt_text"
          class="gallery-slide absolute inset-0 w-full h-full object-contain"
          :class="index === currentIndex ? 'is-active' : 'is-inactive'"
          :loading="index === currentIndex ? 'eager' : 'lazy'"
          :fetchpriority="index === currentIndex ? 'high' : 'low'"
        />
      </picture>

      <div
        v-if="isZooming && images[currentIndex]"
        class="absolute inset-0 pointer-events-none"
        role="img"
        :aria-label="images[currentIndex]?.alt_text"
        :style="{
          backgroundImage: `url(${images[currentIndex]?.image})`,
          backgroundPosition: `${zoomX}% ${zoomY}%`,
          backgroundSize: '200%',
          backgroundRepeat: 'no-repeat'
        }"
      />

      <span
        v-if="images[currentIndex]?.color_name"
        class="pointer-events-none absolute left-3 top-3 inline-flex items-center gap-1.5 rounded-full bg-white/90 px-3 py-1 text-xs font-medium text-dark shadow-xs backdrop-blur-xs"
      >
        <span
          class="h-2.5 w-2.5 rounded-full border border-black/15"
          :style="{ backgroundColor: inferColorHex(images[currentIndex]?.color_name, images[currentIndex]?.color_hex) }"
        />
        {{ images[currentIndex]?.color_name }}
      </span>

      <button
        v-if="images[currentIndex]"
        type="button"
        class="press-btn absolute right-3 top-3 grid h-11 w-11 place-items-center rounded-full bg-white/95 text-dark shadow-sm hover:bg-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold"
        :aria-label="isZooming ? 'Zoom out of product image' : 'Zoom in on product image'"
        :aria-pressed="isZooming"
        @click="isZooming = !isZooming; zoomX = 50; zoomY = 50"
      >
        <ZoomOut v-if="isZooming" class="h-5 w-5" />
        <ZoomIn v-else class="h-5 w-5" />
      </button>

      <button
        v-if="images.length > 1"
        type="button"
        class="press-btn absolute left-3 top-1/2 -translate-y-1/2 w-10 h-10 rounded-full bg-background/90 backdrop-blur-sm flex items-center justify-center hover:bg-background shadow-sm"
        aria-label="Previous image"
        @click="previous"
      >
        <ChevronLeft class="w-4 h-4" />
      </button>
      <button
        v-if="images.length > 1"
        type="button"
        class="press-btn absolute right-3 top-1/2 -translate-y-1/2 w-10 h-10 rounded-full bg-background/90 backdrop-blur-sm flex items-center justify-center hover:bg-background shadow-sm"
        aria-label="Next image"
        @click="next"
      >
        <ChevronRight class="w-4 h-4" />
      </button>

      <div v-if="images.length > 1" class="absolute bottom-3 left-1/2 -translate-x-1/2 flex gap-1.5">
        <button
          v-for="(_, index) in images"
          :key="index"
          type="button"
          class="h-2 w-2 rounded-full dot-indicator"
          :class="index === currentIndex ? 'bg-dark is-active-dot' : 'bg-dark/30'"
          :aria-label="`Go to image ${index + 1}`"
          @click="setIndex(index)"
        />
      </div>
    </div>

    <div v-if="images.length > 1" class="flex gap-2 overflow-x-auto pb-1">
      <button
        v-for="(img, index) in images"
        :key="img.id"
        type="button"
        class="thumb-btn relative w-16 h-20 rounded-[10px] overflow-hidden shrink-0 border-2"
        :class="index === currentIndex ? 'border-gold opacity-100' : 'border-transparent opacity-60 hover:opacity-100'"
        :aria-label="img.color_name ? `Show ${img.color_name}` : `Show image ${index + 1}`"
        @click="setIndex(index)"
      >
        <img :src="thumbnailUrl(img)" :alt="img.alt_text" class="w-full h-full object-cover" loading="lazy" decoding="async" />
      </button>
    </div>
  </div>
</template>

<style scoped>
.gallery-slide {
  transition:
    opacity 220ms cubic-bezier(0.23, 1, 0.32, 1),
    transform 220ms cubic-bezier(0.23, 1, 0.32, 1);
}
.gallery-slide.is-active {
  opacity: 1;
  transform: scale(1);
}
.gallery-slide.is-inactive {
  opacity: 0;
  transform: scale(0.985);
  pointer-events: none;
}
.press-btn {
  transition:
    transform 140ms cubic-bezier(0.23, 1, 0.32, 1),
    background-color 150ms ease;
}
.press-btn:active {
  transform: scale(0.96);
}
.press-btn.-translate-y-1\/2:active {
  transform: translateY(-50%) scale(0.96);
}
.dot-indicator {
  transition:
    transform 180ms cubic-bezier(0.23, 1, 0.32, 1),
    background-color 180ms ease;
}
.dot-indicator.is-active-dot {
  transform: scaleX(1.6);
}
.thumb-btn {
  transition:
    opacity 180ms cubic-bezier(0.23, 1, 0.32, 1),
    border-color 180ms ease,
    transform 140ms cubic-bezier(0.23, 1, 0.32, 1);
}
.thumb-btn:active {
  transform: scale(0.96);
}
@media (prefers-reduced-motion: reduce) {
  .gallery-slide {
    transition: opacity 160ms ease;
  }
  .gallery-slide.is-active,
  .gallery-slide.is-inactive {
    transform: none;
  }
  .press-btn,
  .dot-indicator,
  .thumb-btn {
    transition: opacity 150ms ease, background-color 150ms ease, border-color 150ms ease;
  }
}
</style>
