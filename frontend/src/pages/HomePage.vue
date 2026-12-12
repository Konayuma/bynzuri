<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowRight, RotateCcw, ShieldCheck, Truck } from '@lucide/vue'
import { useProductStore } from '@/stores/product'
import { analyticsService } from '@/services/analytics.service'
import type { Product } from '@/types'
import ProductCard from '@/components/product/ProductCard.vue'
import ProductGridSkeleton from '@/components/product/ProductGridSkeleton.vue'
import ProductStoryHero from '@/components/home/ProductStoryHero.vue'
import SaleBanner from '@/components/home/SaleBanner.vue'
import CustomerTestimonials from '@/components/home/CustomerTestimonials.vue'
const productStore = useProductStore()
const productsError = ref(false)
const personalizedOrder = ref<Product[]>([])
async function loadProducts() {
  productsError.value = false
  try {
    await productStore.fetchProducts()
    if (import.meta.env.MODE !== 'test') {
      analyticsService.getRecommendations({ limit: 8 }, productStore.products).then(recs => {
        if (recs.length > 0) personalizedOrder.value = recs
      }).catch(() => {})
    }
  } catch { productsError.value = true }
}
// Available products lead the grid, ranked by Thompson Sampling + personal clicks when available.
const featuredProducts = computed(() => {
  if (personalizedOrder.value.length > 0 && productStore.products.length > 0) {
    const byId = new Map(productStore.products.map(p => [p.id, p]))
    const ordered: Product[] = []
    const seen = new Set<string>()
    for (const rec of personalizedOrder.value) {
      const match = byId.get(rec.id) || rec
      if (!seen.has(match.id)) {
        seen.add(match.id)
        ordered.push(match)
      }
    }
    for (const p of productStore.products) {
      if (!seen.has(p.id)) ordered.push(p)
    }
    return ordered.sort((a, b) => Number(b.is_in_stock) - Number(a.is_in_stock)).slice(0, 8)
  }
  return [...productStore.products].sort((a, b) => Number(b.is_in_stock) - Number(a.is_in_stock)).slice(0, 8)
})
onMounted(loadProducts)
</script>

<template>
<div class="stitch-landing">


<!-- 1. HERO SECTION WITH MINIMALIST HEADER & WARM AMBIENT GLOW -->
<!-- ============================================== -->
<SaleBanner />
<ProductStoryHero />
<ul class="trust-strip" aria-label="Shopping with By Nzuri">
  <li><Truck aria-hidden="true" /><span><strong>Nationwide delivery</strong> in 1–5 business days</span></li>
  <li><RotateCcw aria-hidden="true" /><span><strong>Returns</strong> within 7 days</span></li>
  <li><ShieldCheck aria-hidden="true" /><span><strong>Secure payments</strong> at checkout</span></li>
</ul>
<!-- ============================================== -->
<!-- 2. PRODUCT COLLECTION -->
<!-- ============================================== -->
<section id="sellers" class="w-full bg-[#fbf9f8] py-14 sm:py-24" aria-labelledby="collection-title">
  <div class="max-w-7xl mx-auto px-5 sm:px-12">
    <div class="flex flex-wrap items-end justify-between gap-4 mb-8 sm:mb-10">
      <div><span class="text-xs font-felix tracking-[0.16em] uppercase text-stone-600 block mb-2">The Nzuri Shop</span><h2 id="collection-title" class="text-3xl sm:text-4xl font-felix text-stone-900">Our <span class="font-sinfonietta text-4xl sm:text-5xl">Signature</span> Collection</h2></div>
      <router-link to="/catalog" class="inline-flex min-h-11 items-center text-xs font-felix uppercase tracking-wider underline underline-offset-4">Shop all products</router-link>
    </div>
    <ProductGridSkeleton v-if="productStore.loading" message="Loading the collection…" />
    <div v-else-if="productsError" role="alert" class="text-sm text-muted"><p>Products are temporarily unavailable.</p><button type="button" class="mt-3 min-h-11 underline text-dark" @click="loadProducts">Try again</button></div>
    <p v-else-if="!productStore.products.length" class="text-sm text-muted">There are no products available yet.</p>
    <div v-else class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-x-4 gap-y-8 sm:gap-x-6 sm:gap-y-10"><ProductCard v-for="product in featuredProducts" :key="product.id" :product="product" /></div>
  </div>
</section>
<!-- ============================================== -->
<!-- 3. MISSION / STATEMENT CALLOUT SECTION (WARM SAND / CLAY) -->
<!-- ============================================== -->
<section class="relative w-full bg-[#dcbec3] py-16 sm:py-28 overflow-hidden text-center" id="about" aria-labelledby="about-title"><div class="pointer-events-none absolute inset-x-0 bottom-4 text-center z-0 select-none opacity-20 overflow-hidden"><span class="text-[18vw] font-felix font-bold uppercase tracking-[0.2em] text-white block">NZURI</span></div><div class="relative z-10 max-w-4xl mx-auto px-6 sm:px-12 flex flex-col items-center"><div class="inline-block px-4 py-1.5 rounded-full bg-white/70 border border-white text-xs font-felix font-semibold uppercase tracking-[0.16em] text-stone-800 mb-6">Our Brand Story • Founded 2018</div><h2 id="about-title" class="text-2xl sm:text-4xl lg:text-5xl font-felix font-normal text-stone-900 leading-tight max-w-3xl mb-6">Hair and Skincare by Nzuri is dedicated to <span class="font-sinfonietta text-4xl sm:text-5xl lg:text-6xl text-stone-950 block mt-1">Safe Organic Formulations</span></h2><p class="text-base text-stone-800 max-w-2xl leading-relaxed mb-10">We create beauty essentials crafted from raw, natural ingredients with the aim of ensuring your hair and skin are completely free from toxic chemicals such as sulphates, parabens, and mineral oils.</p><div class="grid grid-cols-2 sm:grid-cols-4 gap-4 w-full max-w-2xl"><div class="p-3 bg-white/80 rounded-xl shadow-sm border border-white/60"><span class="text-xs font-felix font-bold text-stone-900 block">SULPHATE-FREE</span><span class="text-xs text-stone-700">Gentle cleansing</span></div><div class="p-3 bg-white/80 rounded-xl shadow-sm border border-white/60"><span class="text-xs font-felix font-bold text-stone-900 block">PARABEN-FREE</span><span class="text-xs text-stone-700">Zero toxins</span></div><div class="p-3 bg-white/80 rounded-xl shadow-sm border border-white/60"><span class="text-xs font-felix font-bold text-stone-900 block">NO MINERAL OIL</span><span class="text-xs text-stone-700">Pure botanicals</span></div><div class="p-3 bg-white/80 rounded-xl shadow-sm border border-white/60"><span class="text-xs font-felix font-bold text-stone-900 block">100% ORGANIC</span><span class="text-xs text-stone-700">Sustainably crafted</span></div></div></div></section>
<!-- ============================================== -->
<!-- 4. "OUR KEY ADVANTAGES" TRUST ROW -->
<!-- ============================================== -->
<section class="w-full bg-[#fcf9f9] py-12 sm:py-24" aria-labelledby="routine-title"><div class="max-w-7xl mx-auto px-5 sm:px-12"><div class="rounded-3xl overflow-hidden grid grid-cols-1 lg:grid-cols-12 shadow-xl border border-stone-200/80"><div class="lg:col-span-6 relative min-h-[300px] sm:min-h-[460px] lg:min-h-full"><img loading="lazy" decoding="async" alt="By Nzuri Shampoo Bar in its floral box" class="absolute inset-0 w-full h-full object-cover" src="/images/products/shampoobar.webp"/></div><div class="lg:col-span-6 bg-[#dcbec3] p-8 sm:p-14 text-stone-900 flex flex-col justify-center"><div class="mb-8"><span class="text-xs font-felix tracking-[0.16em] uppercase font-bold text-stone-800 block mb-2">Pure Hair &amp; Skin Wellness</span><h2 id="routine-title" class="text-3xl sm:text-4xl font-felix font-normal text-stone-900 leading-tight">It's Time to <span class="font-sinfonietta text-4xl sm:text-5xl text-stone-950 block mt-1">Upgrade Your Routine</span></h2><p class="text-sm text-stone-800 mt-3 leading-relaxed">Handcrafted with certified organic botanical oils, soothing hydrators, and nutrient-dense raw butters to give lasting radiance.</p></div><div class="space-y-3.5"><div class="bg-white rounded-2xl p-6 text-stone-900 shadow-md border border-white"><h3 class="text-sm font-felix font-bold mb-2 uppercase tracking-wide">Organic &amp; Toxic-Free Ingredients</h3><p class="text-sm text-stone-700 leading-relaxed mb-4">Formulated free from parabens, harsh sulphates, and synthetic fillers for healthy scalp stimulation and hydrated, supple skin.</p><router-link class="inline-flex min-h-11 items-center text-xs font-felix font-bold text-stone-900 underline underline-offset-4 hover:text-stone-700 tracking-wider uppercase" to="/catalog">Explore all formulations&nbsp;<span aria-hidden="true">→</span></router-link></div><p class="pt-2 text-xs font-felix font-semibold uppercase tracking-[0.14em] text-stone-800">Shop by need</p><router-link to="/catalog?category=hair-growth" class="bg-white/60 backdrop-blur rounded-2xl px-6 py-4 min-h-14 flex items-center justify-between gap-4 text-xs font-felix font-semibold text-stone-900 hover:bg-white/85 transition-all border border-white/60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-dark"><span class="tracking-wide uppercase">Scalp &amp; Hair Growth</span><ArrowRight class="w-4 h-4 shrink-0" aria-hidden="true" /></router-link><router-link to="/catalog?category=oils" class="bg-white/60 backdrop-blur rounded-2xl px-6 py-4 min-h-14 flex items-center justify-between gap-4 text-xs font-felix font-semibold text-stone-900 hover:bg-white/85 transition-all border border-white/60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-dark"><span class="tracking-wide uppercase">Botanical Hair Oils</span><ArrowRight class="w-4 h-4 shrink-0" aria-hidden="true" /></router-link><router-link to="/catalog?category=beauty-essentials" class="bg-white/60 backdrop-blur rounded-2xl px-6 py-4 min-h-14 flex items-center justify-between gap-4 text-xs font-felix font-semibold text-stone-900 hover:bg-white/85 transition-all border border-white/60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-dark"><span class="tracking-wide uppercase">Skin &amp; Beauty Essentials</span><ArrowRight class="w-4 h-4 shrink-0" aria-hidden="true" /></router-link></div></div></div></div></section>
<!-- ============================================== -->
<!-- Customer stories -->
<CustomerTestimonials />
<!-- ============================================== -->
<!-- 6. CLOSING CALL TO ACTION -->
<!-- ============================================== -->
<section class="final-cta" aria-labelledby="cta-title"><div class="cta-inner"><div class="cta-copy"><p class="cta-eyebrow">A little care, every day</p><h2 id="cta-title">Your care journey<br/><em>starts here.</em></h2><p class="cta-description">Give your hair and skin the attention they deserve. Discover your next everyday essential with By Nzuri.</p><router-link to="/catalog" class="cta-button">Explore the collection <span aria-hidden="true">→</span></router-link></div><div class="cta-visual" aria-hidden="true"><div class="cta-halo"></div><span class="cta-watermark">NZURI</span><img src="/images/products/sheabutter.webp" alt="" loading="lazy" decoding="async"/><span class="cta-caption">Made for your<br/>everyday routine</span></div></div></section>

</div>
</template>

<style scoped>
.stitch-landing { font-family: 'Public Sans Variable', sans-serif; background: white; color: #1d1b20; }
.font-felix { font-family: 'Cinzel Variable', serif; letter-spacing: .08em; }
.font-sinfonietta { font-family: 'Great Vibes', cursive; font-weight: 400; letter-spacing: .02em; }
.font-headline { font-family: 'Public Sans Variable', sans-serif; }

.trust-strip { display: grid; grid-template-columns: repeat(3, auto); justify-content: center; gap: 12px 48px; margin: 0; padding: 16px 24px; list-style: none; background: #2a1d20; color: #fff7f3; font-size: 14px; line-height: 1.4; }
.trust-strip li { display: flex; align-items: center; gap: 10px; }
.trust-strip svg { width: 18px; height: 18px; flex: none; color: #e6bab9; }
.trust-strip strong { font-weight: 600; }
@media (max-width: 860px) { .trust-strip { grid-template-columns: 1fr; justify-content: start; padding: 16px 20px; } }

.final-cta{background:#e8d2d4;overflow:hidden}.cta-inner{max-width:1280px;margin:auto;min-height:480px;padding:72px 48px;display:grid;grid-template-columns:1fr 1fr;align-items:center;gap:40px}.cta-copy{position:relative;z-index:1}.cta-eyebrow{display:flex;align-items:center;gap:10px;margin-bottom:24px;font:600 12px Cinzel,serif;letter-spacing:.14em;text-transform:uppercase}.cta-eyebrow:before{content:"";width:30px;height:1px;background:#292121}.final-cta h2{margin:0;color:#211d1c;font:400 clamp(2.8rem,5vw,4.8rem)/1.08 Cinzel,serif;letter-spacing:-.035em}.final-cta h2 em{font:400 1.35em/.9 'Great Vibes',cursive;letter-spacing:0}.cta-description{max-width:360px;margin:24px 0 30px;color:#5d5050;font-size:15px;line-height:1.7}.cta-button{display:inline-flex;align-items:center;gap:18px;min-height:48px;padding:16px 26px;border-radius:999px;background:#171414;color:white;font:600 12px Cinzel,serif;letter-spacing:.1em;text-transform:uppercase;transition:background .2s,transform .2s}.cta-button:hover{background:#403334;transform:translateY(-2px)}.cta-button:focus-visible{outline:3px solid #6a4045;outline-offset:4px}.cta-button span{font:18px sans-serif}.cta-visual{min-height:350px;position:relative;display:grid;place-items:center}.cta-halo{position:absolute;width:min(90%,370px);aspect-ratio:1;border:1px solid rgba(80,49,50,.25);border-radius:50%;background:rgba(255,255,255,.2)}.cta-visual img{position:relative;z-index:1;height:350px;max-width:90%;object-fit:contain;filter:drop-shadow(0 18px 20px rgba(62,38,40,.15))}.cta-watermark{position:absolute;color:rgba(255,255,255,.35);font:600 clamp(4rem,10vw,9rem) Cinzel,serif;letter-spacing:.08em}.cta-caption{position:absolute;z-index:2;right:0;bottom:14%;color:#554044;font:400 12px/1.5 Cinzel,serif;letter-spacing:.09em;text-transform:uppercase}@media(max-width:700px){.cta-inner{grid-template-columns:1fr;padding:64px 24px 40px;gap:10px}.cta-visual{min-height:280px}.cta-visual img{height:280px}.cta-caption{right:2%}}@media(prefers-reduced-motion:reduce){.cta-button{transition:none}}

.final-cta { background: #f4eee6; }
.cta-watermark { color: rgba(138, 113, 95, .12); }

@media (max-width: 700px) {
  .cta-inner { min-height: 0; padding: 48px 24px 36px; gap: 24px; }
  .cta-eyebrow { margin-bottom: 18px; }
  .final-cta h2 { font-size: clamp(2.1rem, 9vw, 2.7rem); line-height: 1.1; }
  .cta-description { margin: 18px 0 22px; font-size: .9375rem; line-height: 1.65; }
  .cta-button { gap: 16px; }
  .cta-visual { min-height: 280px; padding-bottom: 28px; }
  .cta-halo { width: min(78%, 250px); top: 0; }
  .cta-visual img { height: 240px; }
  .cta-watermark { font-size: clamp(4rem, 18vw, 6rem); top: 25%; }
  .cta-caption { right: 0; bottom: 0; }
}
</style>
