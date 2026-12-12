<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { Pause, Play } from '@lucide/vue'
import { useProductStore } from '@/stores/product'

interface HeroStep {
  number: string
  kicker: string
  title: string
  description: string
  ctaLabel: string
  slug: string
  image: string
  imageAlt: string
  tabLabel: string
}

const steps: HeroStep[] = [
  {
    number: '01',
    kicker: 'Growth Elixir',
    title: 'Root & scalp revival',
    description: 'A herbal hair oil created to nourish your scalp and support your hair care routine from the roots.',
    ctaLabel: 'Shop Elixir',
    slug: 'growth-elixir',
    image: '/images/products/growthelixir.webp',
    imageAlt: 'By Nzuri Growth Elixir herbal hair oil',
    tabLabel: 'Growth Elixir',
  },
  {
    number: '02',
    kicker: 'Nourishing Oil Mix',
    title: 'Length & softening care',
    description: 'Give your lengths some love with a nourishing oil mix made for a softer-feeling finish.',
    ctaLabel: 'Shop Nourishing Oil',
    slug: 'nourishing-oil-mix',
    image: '/images/products/nourishingoilmix.webp',
    imageAlt: 'By Nzuri Nourishing Oil Mix',
    tabLabel: 'Nourishing Oil',
  },
  {
    number: '03',
    kicker: 'Deep Conditioner',
    title: 'Moisture & strength repair',
    description: 'Rich botanical hydration crafted to restore softness, detangle gently, and strengthen dry curls.',
    ctaLabel: 'Shop Conditioner',
    slug: 'deep-conditioner',
    image: '/images/products/deepconditioner.webp',
    imageAlt: 'By Nzuri Deep Conditioner',
    tabLabel: 'Deep Conditioner',
  },
]

const CYCLE_MS = 5500
const activeStep = ref(0)
// `hovering` is a temporary hold (pointer or focus inside the hero); `stopped`
// is the visitor's explicit choice and is never undone automatically.
const hovering = ref(false)
const stopped = ref(false)
const reducedMotion = ref(false)
const current = computed(() => steps[activeStep.value]!)
const productStore = useProductStore()
// Only treat a step as sold out once the catalogue has confirmed it.
const soldOut = computed(() => productStore.products.find((p) => p.slug === current.value.slug)?.is_in_stock === false)
let cycleTimer: ReturnType<typeof setInterval> | undefined
let reducedMotionMedia: MediaQueryList | undefined

function stopCycle() {
  if (cycleTimer) {
    clearInterval(cycleTimer)
    cycleTimer = undefined
  }
}

function startCycle() {
  stopCycle()
  if (reducedMotion.value || hovering.value || stopped.value) return
  cycleTimer = setInterval(() => {
    activeStep.value = (activeStep.value + 1) % steps.length
  }, CYCLE_MS)
}

// Choosing a step is a clear signal the visitor wants to read it, so the
// rotation stays off until they press play again.
function selectStep(index: number) {
  activeStep.value = index
  stopped.value = true
  stopCycle()
}

function toggleStopped() {
  stopped.value = !stopped.value
  startCycle()
}

function setHovering(value: boolean) {
  hovering.value = value
  startCycle()
}

function onMotionPreferenceChange() {
  reducedMotion.value = Boolean(reducedMotionMedia?.matches)
  startCycle()
}

onMounted(() => {
  reducedMotionMedia = window.matchMedia('(prefers-reduced-motion: reduce)')
  reducedMotionMedia.addEventListener('change', onMotionPreferenceChange)
  onMotionPreferenceChange()
})

onUnmounted(() => {
  stopCycle()
  reducedMotionMedia?.removeEventListener('change', onMotionPreferenceChange)
})
</script>

<template>
  <section
    class="product-story"
    aria-labelledby="hero-title"
    @mouseenter="setHovering(true)"
    @mouseleave="setHovering(false)"
    @focusin="setHovering(true)"
    @focusout="setHovering(false)"
  >
    <div class="story-stage" :class="{ 'is-second': activeStep === 1, 'is-third': activeStep === 2 }">
      <div class="story-layout">
        <div class="story-copy">
          <p class="story-eyebrow">Hair &amp; Skincare by Nzuri</p>
          <h1 id="hero-title">Natural care for<br /><em>hair &amp; skin</em></h1>
          <p class="story-lede">Handcrafted from raw, natural ingredients and delivered across Zambia.</p>

          <div class="story-step">
            <Transition name="hero-copy" mode="out-in">
              <div :key="current.number">
                <p class="story-kicker"><span>{{ current.number }}</span> {{ current.kicker }}</p>
                <p class="story-step-title">{{ current.title }}</p>
                <p class="story-description">{{ current.description }}</p>
                <div class="story-actions">
                  <RouterLink :to="`/product/${current.slug}`" class="story-button">
                    {{ soldOut ? 'View product' : current.ctaLabel }} <span aria-hidden="true">→</span>
                  </RouterLink>
                  <RouterLink to="/catalog" class="story-secondary">
                    Shop all
                  </RouterLink>
                  <span v-if="soldOut" class="story-stock">Currently sold out</span>
                </div>
              </div>
            </Transition>
          </div>
        </div>

        <div class="story-product">
          <div class="story-orbit" aria-hidden="true"></div>
          <span class="story-watermark" aria-hidden="true">NZURI</span>
          <Transition name="hero-img" mode="out-in">
            <img
              :key="current.image"
              class="product-image"
              :src="current.image"
              :alt="current.imageAlt"
              fetchpriority="high"
              decoding="async"
            />
          </Transition>
        </div>
      </div>

      <div class="story-footer" role="group" aria-label="A three-step hair care routine">
        <div class="story-tabs">
          <button
            v-for="(step, idx) in steps"
            :key="step.number"
            type="button"
            class="story-tab"
            :class="{ 'is-active': activeStep === idx }"
            :aria-pressed="activeStep === idx"
            @click="selectStep(idx)"
          >
            <span class="story-tab-num">{{ step.number }}</span>
            <span>{{ step.tabLabel }}</span>
          </button>
        </div>
        <span class="story-rule" aria-hidden="true"></span>
        <button
          v-if="!reducedMotion"
          type="button"
          class="story-toggle"
          :aria-label="stopped ? 'Play product rotation' : 'Pause product rotation'"
          @click="toggleStopped"
        >
          <Play v-if="stopped" aria-hidden="true" />
          <Pause v-else aria-hidden="true" />
        </button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.product-story {
  position: relative;
  background: #f4e8e5;
}
.story-stage {
  position: relative;
  overflow: hidden;
  background: radial-gradient(ellipse at 70% 48%, #fffaf6 0%, #f3e4e1 48%, #e7d0d2 100%);
  transition: background 0.35s ease;
}
.story-stage.is-second {
  background: radial-gradient(ellipse at 70% 45%, #fffaf5 0%, #f5e8e2 48%, #ead4cf 100%);
}
.story-stage.is-third {
  background: radial-gradient(ellipse at 70% 48%, #fffaf7 0%, #f2e4e6 48%, #e4cbd0 100%);
}
.story-layout {
  position: relative;
  z-index: 1;
  max-width: 1280px;
  margin: auto;
  padding: 56px 48px 36px;
  display: grid;
  grid-template-columns: 1fr 1fr;
  align-items: center;
  gap: 32px;
  min-height: min(74svh, 580px);
  color: #302324;
}
.story-copy {
  max-width: 520px;
}
.story-eyebrow {
  font: 600 12px 'Cinzel Variable', serif;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  margin-bottom: 18px;
}
.story-lede {
  font-size: 16px;
  line-height: 1.65;
  max-width: 420px;
  opacity: 0.85;
  margin: 18px 0 0;
}
.story-step {
  margin-top: 28px;
  padding-top: 24px;
  border-top: 1px solid rgba(48, 35, 36, 0.16);
  /* Reserve room for the longest step so the layout holds still on rotate. */
  min-height: 212px;
}
.story-kicker {
  font: 600 12px 'Cinzel Variable', serif;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
}
.story-step-title {
  font: 500 20px/1.3 'Cinzel Variable', serif;
  letter-spacing: 0.01em;
  margin: 0;
}
.story-stock {
  font-size: 13px;
  opacity: 0.75;
}
.story-kicker span {
  border: 1px solid currentColor;
  border-radius: 50%;
  height: 32px;
  width: 32px;
  display: grid;
  place-items: center;
  letter-spacing: 0;
}
.story-copy h1 {
  font: 400 clamp(2.2rem, 4vw, 4rem)/1.13 'Cinzel Variable', serif;
  letter-spacing: -0.025em;
  margin: 0;
}
.story-copy em {
  display: block;
  font: 400 1.3em/1 'Great Vibes', cursive;
  letter-spacing: 0;
  margin-top: 8px;
}
.story-description {
  font-size: 15px;
  line-height: 1.65;
  max-width: 400px;
  opacity: 0.82;
  margin: 8px 0 20px;
}
.story-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 20px;
}
.story-button {
  display: inline-flex;
  align-items: center;
  gap: 18px;
  min-height: 48px;
  border-radius: 99px;
  background: #302324;
  color: #fff9f5;
  padding: 14px 24px;
  font: 600 12px 'Cinzel Variable', serif;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), background 0.2s;
}
.story-button span {
  font: 18px sans-serif;
}
.story-button:focus-visible,
.story-secondary:focus-visible,
.story-toggle:focus-visible,
.story-tab:focus-visible {
  outline: 3px solid #87575d;
  outline-offset: 3px;
}
.story-secondary {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  font: 600 12px 'Cinzel Variable', serif;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: #302324;
  text-decoration: underline;
  text-underline-offset: 5px;
}
.story-product {
  height: min(56vh, 460px);
  position: relative;
  display: grid;
  place-items: center;
  overflow: hidden;
}
.story-orbit {
  position: absolute;
  width: min(88%, 410px);
  aspect-ratio: 1;
  border: 1px solid currentColor;
  opacity: 0.16;
  border-radius: 50%;
}
.story-watermark {
  position: absolute;
  font: 600 clamp(4.5rem, 10vw, 9rem) 'Cinzel Variable', serif;
  letter-spacing: 0.1em;
  opacity: 0.09;
}
.product-image {
  position: absolute;
  inset: 0;
  z-index: 1;
  width: 100%;
  height: 100%;
  object-fit: contain;
  filter: drop-shadow(0 26px 26px rgba(0, 0, 0, 0.2));
  pointer-events: none;
}
.story-footer {
  position: relative;
  z-index: 2;
  max-width: 1280px;
  margin: auto;
  padding: 8px 48px 28px;
  display: flex;
  align-items: center;
  gap: 18px;
  color: #473438;
}
.story-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.story-tab {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 44px;
  padding: 6px 16px;
  border-radius: 999px;
  border: 1px solid rgba(48, 35, 36, 0.2);
  background: rgba(255, 255, 255, 0.45);
  color: #473438;
  font: 600 12px 'Cinzel Variable', serif;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  transition: background 0.18s, border-color 0.18s, color 0.18s;
}
.story-tab:hover {
  background: rgba(255, 255, 255, 0.8);
}
.story-tab.is-active {
  background: #302324;
  border-color: #302324;
  color: #fff9f5;
}
.story-tab-num {
  opacity: 0.7;
}
.story-rule {
  height: 1px;
  background: currentColor;
  opacity: 0.25;
  flex: 1;
}
.story-toggle {
  display: grid;
  place-items: center;
  flex: none;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  border: 1px solid rgba(48, 35, 36, 0.2);
  background: rgba(255, 255, 255, 0.45);
  color: #473438;
  transition: background 0.18s;
}
.story-toggle:hover {
  background: rgba(255, 255, 255, 0.8);
}
.story-toggle svg {
  width: 16px;
  height: 16px;
}
.hero-copy-enter-active,
.hero-copy-leave-active,
.hero-img-enter-active,
.hero-img-leave-active {
  transition: opacity 0.22s ease, transform 0.22s ease;
}
.hero-copy-enter-from,
.hero-copy-leave-to {
  opacity: 0;
  transform: translateY(6px);
}
.hero-img-enter-from,
.hero-img-leave-to {
  opacity: 0;
  transform: scale(0.97);
}

@media (hover: hover) and (pointer: fine) {
  .story-button:hover {
    transform: translateY(-2px);
    background: #584044;
  }
}

@media (prefers-reduced-motion: reduce) {
  .story-stage,
  .story-button,
  .story-tab,
  .story-toggle,
  .hero-copy-enter-active,
  .hero-copy-leave-active,
  .hero-img-enter-active,
  .hero-img-leave-active {
    transition: none;
  }
}

@media (max-width: 768px) {
  .story-layout {
    grid-template-columns: 1fr;
    padding: 28px 20px 20px;
    gap: 16px;
    min-height: 0;
  }
  .story-eyebrow {
    margin-bottom: 12px;
  }
  .story-copy h1 {
    font-size: clamp(1.9rem, 8vw, 2.5rem);
  }
  .story-lede {
    margin-top: 12px;
    font-size: 0.9375rem;
  }
  .story-step {
    margin-top: 20px;
    padding-top: 18px;
    min-height: 236px;
  }
  .story-description {
    font-size: 0.9375rem;
    line-height: 1.55;
  }
  .story-product {
    height: min(32svh, 250px);
  }
  .story-orbit {
    width: min(68%, 220px);
  }
  .story-footer {
    padding: 4px 20px 24px;
    gap: 12px;
    align-items: flex-end;
  }
  .story-rule {
    visibility: hidden;
  }
}
</style>
