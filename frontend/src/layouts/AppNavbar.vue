<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ShoppingBag, User, Search, Menu, X, Heart, ChevronRight, Package, MapPin, LogOut, LogIn, UserPlus, LayoutDashboard, HelpCircle } from '@lucide/vue'
import { useCartStore } from '@/stores/cart'
import { useUserStore } from '@/stores/user'
import { useUIStore } from '@/stores/ui'
import { useWishlistStore } from '@/stores/wishlist'
import ProductSearch from '@/components/search/ProductSearch.vue'

const router = useRouter()
const route = useRoute()
const cartStore = useCartStore()
const userStore = useUserStore()
const uiStore = useUIStore()
const wishlistStore = useWishlistStore()

interface NavLink { label: string; to: string; category?: string; path?: string }
const navLinks: NavLink[] = [
  { label: 'Shop All', to: '/catalog' },
  { label: 'Hair Care', to: '/catalog?category=hair-care', category: 'hair-care' },
  { label: 'Hair Growth', to: '/catalog?category=hair-growth', category: 'hair-growth' },
  { label: 'Oils', to: '/catalog?category=oils', category: 'oils' },
  { label: 'Skincare', to: '/catalog?category=beauty-essentials', category: 'beauty-essentials' },
  { label: 'Help & Support', to: '/help', path: '/help' },
]

function isLinkActive(link: NavLink) {
  if (link.path) return route.path === link.path
  if (route.path !== '/catalog') return false
  const current = typeof route.query.category === 'string' ? route.query.category : ''
  return link.category ? current === link.category : !current
}
const activeIndex = computed(() => navLinks.findIndex(isLinkActive))

// Sliding highlight: follows the hovered or focused link and rests on the
// current page's link, so the nav always shows where you are.
const desktopNav = ref<HTMLElement | null>(null)
const hoverIndex = ref(-1)
const pill = ref({ left: 0, width: 0, visible: false, instant: true })

function movePill() {
  const index = hoverIndex.value >= 0 ? hoverIndex.value : activeIndex.value
  const el = desktopNav.value?.querySelectorAll<HTMLElement>('[data-nav-link]')[index]
  if (!el || !el.offsetWidth) {
    pill.value = { ...pill.value, visible: false }
    return
  }
  // Appear in place rather than sliding in from the left edge.
  pill.value = { left: el.offsetLeft, width: el.offsetWidth, visible: true, instant: !pill.value.visible }
}
function setHover(index: number) {
  hoverIndex.value = index
  movePill()
}

const searchQuery = ref('')
const mobileSearchOpen = ref(false)
const scrolled = ref(false)
// Away from the top the bar floats as a compact pill. It returns to full width
// at the top, and whenever the mobile menu or search needs the room.
const isPill = computed(() => scrolled.value && !uiStore.isMobileMenuOpen && !mobileSearchOpen.value)
const cartBump = ref(false)
let cartBumpTimer: ReturnType<typeof setTimeout> | undefined
const accountOpen = ref(false)
const accountMenu = ref<HTMLElement | null>(null)
const accountTrigger = ref<HTMLButtonElement | null>(null)
const menuToggle = ref<HTMLButtonElement | null>(null)

function closeAccount(restoreFocus = false) {
  accountOpen.value = false
  if (restoreFocus) nextTick(() => accountTrigger.value?.focus())
}

function onOutsidePointer(event: PointerEvent) {
  if (accountOpen.value && !accountMenu.value?.contains(event.target as Node)) closeAccount()
}

function onKeydown(event: KeyboardEvent) {
  if (event.key !== 'Escape') return
  if (accountOpen.value) {
    event.preventDefault()
    closeAccount(true)
  } else if (uiStore.isMobileMenuOpen) {
    event.preventDefault()
    uiStore.closeMobileMenu()
    menuToggle.value?.focus()
  }
}

async function signOut() {
  if (userStore.signingOut) return
  if (!await userStore.logout()) {
    uiStore.showToast('We couldn’t confirm sign-out. Check your connection and try again.', { duration: 6000 })
    return
  }
  cartStore.cart = null
  cartStore.initGuestCart()
  closeAccount()
  await router.push('/')
  uiStore.showToast('You’re signed out.')
}

function handleSearch() {
  const q = searchQuery.value.trim()
  if (q) {
    router.push({ name: 'catalog', query: { search: q } })
    mobileSearchOpen.value = false
    uiStore.closeMobileMenu()
  } else if (route.name === 'catalog') {
    router.push({ name: 'catalog' })
  }
}

async function toggleSearch() {
  mobileSearchOpen.value = !mobileSearchOpen.value
  if (mobileSearchOpen.value) { await nextTick(); document.getElementById('mobile-product-search')?.focus() }
}

function onScroll() {
  scrolled.value = window.scrollY > 24
}

watch(() => route.query.search, (val) => {
  searchQuery.value = (val as string) || ''
}, { immediate: true })

onMounted(() => {
  onScroll()
  window.addEventListener('scroll', onScroll, { passive: true })
  window.addEventListener('resize', movePill)
  document.fonts?.ready.then(movePill).catch(() => {})
  movePill()
  document.addEventListener('pointerdown', onOutsidePointer)
  document.addEventListener('keydown', onKeydown)
})
onUnmounted(() => {
  window.removeEventListener('scroll', onScroll)
  window.removeEventListener('resize', movePill)
  if (cartBumpTimer) clearTimeout(cartBumpTimer)
  document.removeEventListener('pointerdown', onOutsidePointer)
  document.removeEventListener('keydown', onKeydown)
})
watch(() => route.fullPath, () => { mobileSearchOpen.value = false; uiStore.closeMobileMenu(); closeAccount() })
watch(activeIndex, () => nextTick(movePill))
watch(() => cartStore.itemCount, (count, previous) => {
  if (count <= previous) return
  cartBump.value = false
  if (cartBumpTimer) clearTimeout(cartBumpTimer)
  nextTick(() => {
    cartBump.value = true
    cartBumpTimer = setTimeout(() => { cartBump.value = false }, 450)
  })
})
</script>

<template>
  <header
    class="site-header sticky z-50"
    :class="{ 'is-pill': isPill }"
  >
    <!-- Main nav row -->
    <div class="nav-row max-w-7xl mx-auto px-3 sm:px-4 flex items-center gap-2 sm:gap-4">
      <!-- Mobile menu toggle -->
      <button
        class="lg:hidden grid h-11 w-11 place-items-center hover:bg-primary/30 rounded-lg transition-colors active:scale-95 shrink-0"
        ref="menuToggle"
        @click="uiStore.toggleMobileMenu"
        aria-label="Toggle menu"
        aria-controls="mobile-menu"
        :aria-expanded="uiStore.isMobileMenuOpen"
      >
        <Transition name="menu-icon" mode="out-in">
          <X v-if="uiStore.isMobileMenuOpen" class="w-6 h-6 text-dark" />
          <Menu v-else class="w-6 h-6 text-dark" />
        </Transition>
      </button>

      <!-- Logo -->
      <router-link to="/" class="brand-mark shrink-0 hover:opacity-80 transition-opacity">
        <img src="/By%20Nzuri%20Vector%20Logo%20-01.svg" alt="By Nzuri — home" />
      </router-link>

      <!-- Desktop nav links -->
      <nav ref="desktopNav" class="desktop-nav hidden lg:flex items-center shrink-0" aria-label="Main navigation" @mouseleave="setHover(-1)" @focusout="setHover(-1)">
        <span
          class="nav-pill"
          :class="{ 'is-visible': pill.visible, 'is-instant': pill.instant }"
          :style="{ width: `${pill.width}px`, transform: `translateX(${pill.left}px)` }"
          aria-hidden="true"
        ></span>
        <router-link
          v-for="(link, index) in navLinks"
          :key="link.to"
          :to="link.to"
          data-nav-link
          class="nav-link"
          :class="{ 'is-active': activeIndex === index }"
          :aria-current="activeIndex === index ? 'page' : undefined"
          @mouseenter="setHover(index)"
          @focus="setHover(index)"
        >
          {{ link.label }}
        </router-link>
      </nav>

      <!-- Desktop persistent search bar -->
      <div class="hidden lg:flex flex-1 max-w-md ml-auto mr-4">
        <ProductSearch v-model="searchQuery" @submit="handleSearch" />
      </div>

      <!-- Right icons -->
      <div class="ml-auto flex items-center gap-0 sm:gap-1.5 shrink-0 lg:ml-0">
        <!-- Mobile search toggle -->
        <button
          class="lg:hidden grid h-11 w-11 place-items-center hover:bg-primary/30 rounded-lg transition-colors active:scale-95"
          @click="toggleSearch"
          :aria-expanded="mobileSearchOpen"
          aria-controls="mobile-search"
          aria-label="Search"
        >
          <Search class="w-5 h-5 text-dark" />
        </button>

        <router-link
          to="/wishlist"
          class="hidden sm:grid h-11 w-11 place-items-center hover:bg-primary/30 rounded-lg transition-colors relative active:scale-95"
          :aria-label="wishlistStore.count > 0 ? `Wishlist (${wishlistStore.count} items)` : 'Wishlist'"
        >
          <Heart class="w-5 h-5 text-dark" />
          <span
            v-if="wishlistStore.count > 0"
            class="absolute top-1 right-1 bg-gold text-white text-[10px] font-bold min-w-4 h-4 px-1 rounded-full flex items-center justify-center tabular-nums"
          >
            {{ wishlistStore.count }}
          </span>
        </router-link>

        <div ref="accountMenu" class="account-wrap">
          <button ref="accountTrigger" type="button" class="account-trigger" aria-label="Account" aria-controls="account-popover" :aria-expanded="accountOpen" @click="accountOpen = !accountOpen">
            <User class="w-5 h-5" />
          </button>
          <Transition name="account-popover">
            <div v-if="accountOpen" id="account-popover" class="account-panel" aria-label="Account options" @focusout="(event) => { if (event.relatedTarget && !accountMenu?.contains(event.relatedTarget as Node)) closeAccount() }">
              <template v-if="userStore.isAuthenticated">
                <div class="account-identity">
                  <span class="account-avatar"><User class="w-5 h-5" /></span>
                  <div class="account-identity-text"><strong>{{ [userStore.user?.first_name, userStore.user?.last_name].filter(Boolean).join(' ') || 'My account' }}</strong><span>{{ userStore.user?.email }}</span></div>
                </div>
                <div class="account-links">
                  <router-link to="/account" @click="closeAccount()"><User /> <span>My profile</span></router-link>
                  <router-link to="/account/orders" @click="closeAccount()"><Package /> <span>Order history</span></router-link>
                  <router-link to="/account#saved-addresses" @click="closeAccount()"><MapPin /> <span>Saved addresses</span></router-link>
                  <router-link to="/wishlist" @click="closeAccount()"><Heart /> <span>Wishlist</span></router-link>
                  <router-link to="/help" @click="closeAccount()"><HelpCircle /> <span>Help &amp; Support</span></router-link>
                  <router-link v-if="userStore.isAdmin" to="/admin" @click="closeAccount()"><LayoutDashboard /> <span>Admin dashboard</span></router-link>
                </div>
                <div class="account-signout"><button type="button" :disabled="userStore.signingOut" :aria-busy="userStore.signingOut" @click="signOut"><LogOut /> <span aria-live="polite">{{ userStore.signingOut ? 'Signing out…' : 'Sign out' }}</span></button></div>
              </template>
              <template v-else>
                <div class="account-welcome"><strong>Welcome to By Nzuri</strong><span>Sign in to view your orders and saved details.</span></div>
                <div class="account-links"><router-link to="/auth/login" @click="closeAccount()"><LogIn /> <span>Sign in</span></router-link><router-link to="/auth/register" @click="closeAccount()"><UserPlus /> <span>Create account</span></router-link><router-link to="/wishlist" @click="closeAccount()"><Heart /> <span>Wishlist</span></router-link><router-link to="/help" @click="closeAccount()"><HelpCircle /> <span>Help &amp; Support</span></router-link></div>
              </template>
            </div>
          </Transition>
        </div>

        <button
          class="grid h-11 w-11 place-items-center hover:bg-primary/30 rounded-lg transition-colors relative active:scale-95"
          @click="uiStore.openCart"
          :aria-label="cartStore.itemCount > 0 ? `Open cart (${cartStore.itemCount} items)` : 'Open cart'"
        >
          <ShoppingBag class="w-5 h-5 text-dark" />
          <span
            v-if="cartStore.itemCount > 0"
            class="cart-badge absolute top-0.5 right-0.5 bg-dark text-white text-[11px] font-bold min-w-[18px] h-[18px] px-1 rounded-full flex items-center justify-center tabular-nums"
            :class="{ 'is-bumped': cartBump }"
          >
            {{ cartStore.itemCount }}
          </span>
        </button>
      </div>
    </div>

    <!-- Mobile search bar (slide down) -->
    <div
      v-if="mobileSearchOpen"
      id="mobile-search"
      class="lg:hidden"
    >
      <div class="px-4 pb-3">
        <ProductSearch v-model="searchQuery" mobile @submit="handleSearch" />
      </div>
    </div>

    <!-- Mobile menu -->
    <Transition name="mobile-menu">
      <div
        v-if="uiStore.isMobileMenuOpen"
        id="mobile-menu"
        class="mobile-menu lg:hidden border-t border-primary/20"
      >
        <nav class="px-3 py-3" aria-label="Mobile navigation">
          <router-link
            v-for="(link, index) in navLinks"
            :key="link.to"
            :to="link.to"
            class="mobile-link"
            :class="{ 'is-active': activeIndex === index }"
            :style="{ '--i': index }"
            :aria-current="activeIndex === index ? 'page' : undefined"
            @click="uiStore.closeMobileMenu"
          >
            <span>{{ link.label }}</span>
            <ChevronRight aria-hidden="true" />
          </router-link>
          <div class="mobile-extras" :style="{ '--i': navLinks.length }">
            <router-link to="/wishlist" @click="uiStore.closeMobileMenu">
              <Heart aria-hidden="true" />
              <span>Wishlist<template v-if="wishlistStore.count > 0"> ({{ wishlistStore.count }})</template></span>
            </router-link>
            <router-link :to="userStore.isAuthenticated ? '/account' : '/auth/login'" @click="uiStore.closeMobileMenu">
              <User aria-hidden="true" />
              <span>{{ userStore.isAuthenticated ? 'My account' : 'Sign in' }}</span>
            </router-link>
          </div>
        </nav>
      </div>
    </Transition>
    <Transition name="menu-scrim">
      <div v-if="uiStore.isMobileMenuOpen" class="menu-scrim lg:hidden" aria-hidden="true" @click="uiStore.closeMobileMenu"></div>
    </Transition>
  </header>
</template>

<style scoped>
/* Header shell: a full-width frosted bar at the top of the page that shrinks
   into a floating pill once the visitor scrolls. */
.site-header {
  top: 0;
  width: 100%;
  margin-inline: auto;
  border: 1px solid transparent;
  border-bottom-color: color-mix(in srgb, var(--color-primary, #e8d2d4) 45%, transparent);
  border-radius: 0;
  background: color-mix(in srgb, var(--color-background, #fcf9f9) 90%, transparent);
  backdrop-filter: blur(16px) saturate(1.4);
  -webkit-backdrop-filter: blur(16px) saturate(1.4);
  transition: width .38s cubic-bezier(.2, .8, .2, 1), top .38s cubic-bezier(.2, .8, .2, 1), border-radius .38s cubic-bezier(.2, .8, .2, 1), box-shadow .3s ease, border-color .3s ease, background-color .3s ease;
}
.site-header.is-pill {
  top: 10px;
  width: min(1120px, calc(100% - 20px));
  border-color: rgba(112, 76, 80, .14);
  border-radius: 32px;
  background: color-mix(in srgb, var(--color-background, #fcf9f9) 82%, transparent);
  box-shadow: 0 10px 34px rgba(45, 27, 30, .12), 0 2px 8px rgba(45, 27, 30, .05);
}
.nav-row { height: 72px; transition: height .3s ease, padding .3s ease; }
.is-pill .nav-row { height: 58px; padding-inline: 14px; }
.brand-mark { transition: transform .3s ease, opacity .2s ease; transform-origin: left center; }
.is-pill .brand-mark { transform: scale(.92); }

/* Desktop links with a sliding highlight */
.desktop-nav { position: relative; }
.nav-pill { position: absolute; left: 0; top: 50%; height: 36px; margin-top: -18px; border-radius: 999px; background: #f1e4e5; opacity: 0; pointer-events: none; transition: transform .28s cubic-bezier(.2, .8, .2, 1), width .28s cubic-bezier(.2, .8, .2, 1), opacity .18s ease; }
.nav-pill.is-visible { opacity: 1; }
.nav-pill.is-instant { transition: opacity .18s ease; }
.nav-link { position: relative; display: inline-flex; align-items: center; height: 44px; padding: 0 10px; border-radius: 999px; font-size: .875rem; font-weight: 500; color: #6b5f60; white-space: nowrap; transition: color .18s ease; }
.nav-link:hover, .nav-link.is-active { color: #261f20; }
.nav-link.is-active { font-weight: 600; }
.nav-link:focus-visible { outline: 2px solid #875e64; outline-offset: -4px; }
@media (min-width: 1280px) { .nav-link { padding: 0 14px; } }

/* Cart badge pops when something is added */
.cart-badge.is-bumped { animation: cart-bump .45s cubic-bezier(.2, .8, .2, 1); }
@keyframes cart-bump { 0% { transform: scale(1); } 35% { transform: scale(1.45); } 100% { transform: scale(1); } }

/* Mobile menu */
.mobile-menu { position: relative; z-index: 1; background: var(--color-background, #faf8f6); max-height: calc(100dvh - 60px); overflow-y: auto; overscroll-behavior: contain; box-shadow: 0 18px 30px rgba(45, 27, 30, .1); }
.mobile-link { display: flex; align-items: center; justify-content: space-between; min-height: 52px; padding: 0 12px; border-radius: 14px; font-size: 1rem; font-weight: 500; color: #3a2f30; transition: background .15s ease; }
.mobile-link svg { width: 18px; height: 18px; color: #a8989a; }
.mobile-link:active { background: #f7edee; }
.mobile-link.is-active { background: #f1e4e5; color: #261f20; font-weight: 600; }
.mobile-extras { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 10px; padding-top: 12px; border-top: 1px solid #eee4e4; }
.mobile-extras a { display: flex; align-items: center; justify-content: center; gap: 8px; min-height: 48px; border-radius: 14px; border: 1px solid rgba(112, 76, 80, .16); font-size: .9rem; font-weight: 500; color: #3a2f30; }
.mobile-extras svg { width: 18px; height: 18px; }
.mobile-link:focus-visible, .mobile-extras a:focus-visible { outline: 2px solid #875e64; outline-offset: -2px; }
.menu-scrim { position: absolute; left: 0; right: 0; top: 100%; z-index: -1; height: 100dvh; background: rgba(31, 21, 23, .32); }

.mobile-menu-enter-active { transition: opacity .22s ease, transform .28s cubic-bezier(.2, .8, .2, 1); }
.mobile-menu-leave-active { transition: opacity .15s ease, transform .15s ease; }
.mobile-menu-enter-from, .mobile-menu-leave-to { opacity: 0; transform: translateY(-8px); }
.mobile-menu-enter-active .mobile-link, .mobile-menu-enter-active .mobile-extras { animation: menu-item-in .32s cubic-bezier(.2, .8, .2, 1) both; animation-delay: calc(var(--i) * 28ms + 40ms); }
@keyframes menu-item-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
.menu-scrim-enter-active, .menu-scrim-leave-active { transition: opacity .2s ease; }
.menu-scrim-enter-from, .menu-scrim-leave-to { opacity: 0; }
.menu-icon-enter-active, .menu-icon-leave-active { transition: opacity .12s ease, transform .12s ease; }
.menu-icon-enter-from { opacity: 0; transform: rotate(-45deg) scale(.8); }
.menu-icon-leave-to { opacity: 0; transform: rotate(45deg) scale(.8); }

@media (prefers-reduced-motion: reduce) {
  .site-header, .nav-row, .brand-mark, .nav-pill, .nav-link, .mobile-menu-enter-active, .mobile-menu-leave-active, .menu-scrim-enter-active, .menu-scrim-leave-active, .menu-icon-enter-active, .menu-icon-leave-active { transition: none; }
  .cart-badge.is-bumped, .mobile-menu-enter-active .mobile-link, .mobile-menu-enter-active .mobile-extras { animation: none; }
}

.brand-mark { display:flex; align-items:center; justify-content:center; width:100px; height:68px; max-height:100%; }
.brand-mark img { width:100%; height:100%; object-fit:contain; }
@media (max-width: 639px) { .brand-mark { width:78px; overflow:hidden; } .brand-mark img { transform:scale(1.45); } .is-pill .brand-mark { transform:none; } }
.account-wrap { position: relative; }
.account-trigger { display:grid; place-items:center; width:44px; height:44px; border-radius:12px; color:#261f20; transition:background .15s, transform .15s; }
.account-trigger:hover, .account-trigger[aria-expanded="true"] { background:#f1e4e5; }
.account-trigger:active { transform:scale(.95); }
.account-trigger:focus-visible, .account-panel a:focus-visible, .account-panel button:focus-visible { outline:2px solid #875e64; outline-offset:2px; }
.account-panel { position:absolute; top:calc(100% + 10px); right:-48px; width:min(290px, calc(100vw - 24px)); max-height:calc(100dvh - 90px); overflow:auto; padding:8px; border:1px solid rgba(112,76,80,.14); border-radius:20px; background:rgba(255,252,251,.97); box-shadow:0 18px 50px rgba(45,27,30,.16), 0 3px 10px rgba(45,27,30,.06); transform-origin:calc(100% - 68px) top; z-index:10; }
.account-identity { display:flex; align-items:center; gap:12px; padding:12px 10px 16px; border-bottom:1px solid #eee4e4; }
.account-avatar { display:grid; place-items:center; width:42px; height:42px; flex:none; border-radius:50%; background:#f2e2e4; color:#513b3e; }
.account-identity-text { min-width:0; }
.account-identity-text strong, .account-identity-text span, .account-welcome strong, .account-welcome span { display:block; overflow-wrap:anywhere; }
.account-identity-text strong, .account-welcome strong { color:#2b2223; font-size:.9rem; font-weight:600; }
.account-identity-text span, .account-welcome span { color:#766a6b; font-size:.75rem; line-height:1.45; margin-top:3px; }
.account-welcome { padding:12px 10px 14px; border-bottom:1px solid #eee4e4; }
.account-links { padding:6px 0; }
.account-links a, .account-signout button { display:flex; align-items:center; gap:12px; width:100%; min-height:42px; padding:9px 10px; border-radius:11px; color:#342a2b; text-align:left; font-size:.875rem; transition:background .15s; }
.account-signout button:disabled { opacity:.6; cursor:wait; }
.account-links a:hover, .account-signout button:hover { background:#f7edee; }
.account-links svg, .account-signout svg { width:17px; height:17px; flex:none; color:#857477; }
.account-signout { border-top:1px solid #eee4e4; padding-top:6px; }
.account-signout button, .account-signout svg { color:#a3434d; }
.account-popover-enter-active, .account-popover-leave-active { transition:opacity .16s ease, transform .16s ease; }
.account-popover-enter-from, .account-popover-leave-to { opacity:0; transform:translateY(-4px) scale(.98); }
@media (prefers-reduced-motion:reduce) { .account-popover-enter-active, .account-popover-leave-active, .account-trigger { transition:none; } }
@media (prefers-contrast:more) { .account-panel { background:#fff; border:2px solid #513b3e; } }
</style>
