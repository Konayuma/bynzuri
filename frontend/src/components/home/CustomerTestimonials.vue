<script setup lang="ts">
import { nextTick, ref } from 'vue'
import { X } from '@lucide/vue'

interface Story {
  image: string
  title: string
  description: string
  alt: string
  quote?: string
  author?: string
  product?: { label: string; to: string }
}

const stories: Story[] = [
  {
    image: 'lukundo-shea-butter-review.jpeg',
    title: 'A little love for shea butter',
    description: '',
    quote: 'The whipped shea butter works wonders on my face. I use it more on my skin than my hair.',
    author: 'Lukundo',
    alt: 'Lukundo’s customer review of whipped shea butter',
    product: { label: 'Shop Whipped Shea Butter', to: '/product/mini-whipped-shea-butter-60g' },
  },
  { image: 'hair-progress-one-month.jpeg', title: 'One month of progress', description: 'A customer shares her hair journey, one month apart.', alt: 'Customer’s before and after hair photos, labelled one month of progress' },
  { image: 'hair-progress-one-year.jpeg', title: 'One year of progress', description: 'A look back at a customer’s hair journey over a year.', alt: 'Customer’s before and after hair photos, labelled one year of progress' },
  { image: 'hair-progress-two-weeks.jpeg', title: 'Two weeks of progress', description: 'A customer shares her before and after photos.', alt: 'Customer’s before and after hair photos, labelled two weeks of progress' },
  { image: 'hair-progress-three-weeks.jpeg', title: 'Three weeks of progress', description: 'A customer shares an update from her hair journey.', alt: 'Customer’s before and after hair photos, labelled three weeks of progress' },
  { image: 'customer-product-review-collage.jpeg', title: 'Shared by our community', description: 'Moments and product reviews from a customer’s routine.', alt: 'Collage of customer product review photos' },
]

// Photos open in an in-page viewer so nobody is sent away from the shop.
const viewer = ref<HTMLDialogElement | null>(null)
const openStory = ref<Story | null>(null)

async function open(story: Story) {
  openStory.value = story
  await nextTick()
  viewer.value?.showModal()
}

function close() {
  viewer.value?.close()
}

function onBackdropClick(event: MouseEvent) {
  if (event.target === viewer.value) close()
}
</script>

<template>
  <section class="testimonials" aria-labelledby="testimonials-title">
    <div class="testimonials-inner">
      <div class="testimonials-heading">
        <div><p class="eyebrow">Your stories, our inspiration</p><h2 id="testimonials-title">What our <em>community</em> says</h2></div>
        <p class="intro">Real stories and progress shared by the people who make By Nzuri special.</p>
      </div>
      <ul class="story-grid">
        <li v-for="story in stories" :key="story.image" class="story-card">
          <button type="button" class="story-image" :aria-label="`View photo: ${story.title}`" @click="open(story)">
            <img :src="`/images/testimonials/${story.image}`" :alt="story.alt" loading="lazy" decoding="async" />
          </button>
          <div class="story-copy">
            <h3>{{ story.title }}</h3>
            <blockquote v-if="story.quote"><p>“{{ story.quote }}”</p><footer>— {{ story.author }}</footer></blockquote>
            <p v-else>{{ story.description }}</p>
            <RouterLink v-if="story.product" :to="story.product.to" class="story-link">{{ story.product.label }} <span aria-hidden="true">→</span></RouterLink>
          </div>
        </li>
      </ul>
      <p class="testimonials-footer">Thank you for sharing with us <span aria-hidden="true">♡</span></p>
    </div>

    <dialog ref="viewer" class="story-viewer" :aria-label="openStory?.title" @click="onBackdropClick" @close="openStory = null">
      <template v-if="openStory">
        <img :src="`/images/testimonials/${openStory.image}`" :alt="openStory.alt" />
        <button type="button" class="story-viewer-close" aria-label="Close photo" @click="close"><X aria-hidden="true" /></button>
      </template>
    </dialog>
  </section>
</template>

<style scoped>
.testimonials { background: #e5cbd0; padding: 88px 24px; color: #292022; }
.testimonials-inner { max-width: 1280px; margin: auto; }
.testimonials-heading { display: flex; align-items: end; justify-content: space-between; gap: 32px; margin-bottom: 36px; }
.eyebrow { margin: 0 0 12px; color: #5f484d; font: 600 12px/1.4 'Cinzel Variable', serif; letter-spacing: .14em; text-transform: uppercase; }
.testimonials h2 { font: 400 clamp(1.8rem, 3vw, 2.8rem)/1.2 'Cinzel Variable', serif; margin: 0; letter-spacing: -.02em; }
.testimonials h2 em { font: 400 1.35em/.9 'Great Vibes', cursive; }
.intro { max-width: 320px; margin: 0; color: #55423f; font-size: 15px; line-height: 1.6; }

.story-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 20px; margin: 0; padding: 0; list-style: none; }
.story-card { display: flex; flex-direction: column; background: #faf6f2; border: 1px solid rgba(94, 62, 68, .1); border-radius: 16px; padding: 10px; }
.story-image { display: block; width: 100%; aspect-ratio: 4 / 5; border-radius: 10px; overflow: hidden; background: #f4e5e8; cursor: zoom-in; }
.story-image img { display: block; width: 100%; height: 100%; object-fit: contain; transition: transform 200ms ease; }
.story-copy { display: flex; flex: 1; flex-direction: column; align-items: start; padding: 16px 8px 10px; }
.story-copy h3 { font: 600 16px/1.35 'Cinzel Variable', serif; margin: 0 0 8px; }
.story-copy p { font-size: 14px; line-height: 1.6; color: #5c4d4d; margin: 0; }
.story-copy blockquote { margin: 0; }
.story-copy blockquote p { color: #33282a; font-size: 15px; }
.story-copy blockquote footer { margin-top: 6px; font-size: 13px; font-weight: 600; color: #5c4d4d; }
.story-link { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; margin-top: auto; padding-top: 8px; font-size: 14px; font-weight: 600; text-decoration: underline; text-underline-offset: 4px; }
.story-image:focus-visible, .story-link:focus-visible, .story-viewer-close:focus-visible { outline: 3px solid #80505b; outline-offset: 3px; }
.testimonials-footer { margin: 30px 0 0; padding-top: 18px; border-top: 1px solid rgba(86, 57, 63, .25); color: #5f484d; font: 600 12px/1.4 'Cinzel Variable', serif; letter-spacing: .12em; text-transform: uppercase; text-align: right; }

.story-viewer { position: fixed; inset: 0; margin: auto; padding: 0; border: 0; border-radius: 14px; background: #faf6f2; max-width: min(92vw, 720px); max-height: 90dvh; overflow: visible; }
.story-viewer::backdrop { background: rgba(31, 21, 23, .78); }
.story-viewer img { display: block; max-width: min(92vw, 720px); max-height: 90dvh; width: auto; height: auto; border-radius: 14px; }
.story-viewer-close { position: absolute; top: 10px; right: 10px; display: grid; place-items: center; width: 44px; height: 44px; border-radius: 50%; background: rgba(255, 252, 251, .95); color: #292022; box-shadow: 0 2px 10px rgba(31, 21, 23, .25); }
.story-viewer-close svg { width: 20px; height: 20px; }

@media (hover: hover) and (pointer: fine) {
  .story-image:hover img { transform: scale(1.025); }
}
@media (max-width: 1000px) {
  .story-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
/* On phones the stories become a swipeable row instead of a very long stack. */
@media (max-width: 700px) {
  .testimonials { padding: 56px 0; }
  .testimonials-heading { display: block; padding: 0 20px; margin-bottom: 24px; }
  .intro { margin-top: 14px; }
  .story-grid { display: flex; gap: 14px; overflow-x: auto; padding: 4px 20px 16px; scroll-snap-type: x mandatory; scroll-padding-inline: 20px; overscroll-behavior-x: contain; -webkit-overflow-scrolling: touch; }
  .story-card { flex: 0 0 min(78vw, 300px); scroll-snap-align: start; }
  .testimonials-footer { margin: 14px 20px 0; text-align: left; }
}
@media (prefers-reduced-motion: reduce) {
  .story-image img { transition: none; }
  .story-image:hover img { transform: none; }
}
</style>
