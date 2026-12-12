<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useUIStore } from '@/stores/ui'
import AdminLayout from '@/layouts/AdminLayout.vue'
import BaseButton from '@/components/base/BaseButton.vue'
import BaseInput from '@/components/base/BaseInput.vue'
import BaseSelect from '@/components/base/BaseSelect.vue'
import BaseModal from '@/components/base/BaseModal.vue'
import { productService } from '@/services/product.service'
import type { Product, Category, ProductCreateData, ProductImage } from '@/types'
import { Plus, Pencil, Trash2, Upload, X } from '@lucide/vue'
import { thumbnailUrl } from '@/utils/productImage'
import { COLOR_PRESETS, extractColorOptions, inferColorHex } from '@/utils/productColors'

interface PendingImageUpload {
  file: File
  preview: string
  color_name: string
  color_hex: string
}

const uiStore = useUIStore()
const products = ref<Product[]>([])
const categories = ref<Category[]>([])
const loading = ref(true)
const showModal = ref(false)
const editingProduct = ref<Product | null>(null)
const saving = ref(false)
const page = ref(1)
const totalCount = ref(0)
const nextPage = ref(false)
const listError = ref('')
const importing = ref(false)
const categoryLoading = ref(false)
const categoryLoadError = ref('')
const addingCategory = ref(false)
const categoryName = ref('')
const categoryError = ref('')
const savingCategory = ref(false)
const importResult = ref<{ created: string[]; skipped: string[] } | null>(null)

const form = ref<ProductCreateData>({
  category: '',
  title: '',
  slug: '',
  description: '',
  price: '',
  discount_percent: '0',
  stock: 0,
  is_active: true,
  is_featured: false,
})

const stockStr = ref('0')
const formError = ref('')
const sessionExpired = ref(false)
const pendingUploads = ref<PendingImageUpload[]>([])
const uploadingImages = ref(false)
const currentImages = ref<ProductImage[]>([])
const originalImageColors = ref<Record<string, { color_name: string; color_hex: string }>>({})
const quickPresets = COLOR_PRESETS.slice(0, 8)

async function importSignature() {
  if (!confirm('Import the eight existing signature products and prices? Existing products will be kept unchanged. New products will have zero stock.')) return
  importing.value = true
  listError.value = ''
  importResult.value = null
  try {
    importResult.value = await productService.importSignatureCatalog()
    page.value = 1
    await Promise.all([loadProducts(), loadCategories()])
  } catch {
    listError.value = 'The import could not be completed. Please try again.'
  } finally {
    importing.value = false
  }
}

async function loadProducts() {
  loading.value = true
  try {
    listError.value = ''
    const data = await productService.getManagedProducts(page.value)
    nextPage.value = !!data.next
    products.value = data.results
    totalCount.value = data.count
  } catch {
    listError.value = 'Could not load products. Please try again.'
    products.value = []
  } finally {
    loading.value = false
  }
}

async function loadCategories() {
  categoryLoading.value = true
  categoryLoadError.value = ''
  try {
    categories.value = await productService.getCategories()
  } catch {
    categoryLoadError.value = 'Could not load categories. Check your connection and try again.'
  } finally {
    categoryLoading.value = false
  }
}

async function createCategory() {
  if (savingCategory.value) return
  const name = categoryName.value.trim()
  if (!name) {
    categoryError.value = 'Enter a category name.'
    return
  }
  savingCategory.value = true
  categoryError.value = ''
  try {
    const category = await productService.createCategory(name)
    categories.value = [...categories.value.filter(c => c.id !== category.id), category]
    form.value.category = category.id
    categoryName.value = ''
    addingCategory.value = false
    categoryLoadError.value = ''
    uiStore.showToast('Category created.')
  } catch (error: any) {
    const data = error.response?.data
    categoryError.value = data?.name?.[0] || data?.slug?.[0] || data?.detail || 'Could not create the category. Please try again.'
  } finally {
    savingCategory.value = false
  }
}

function openCreateModal() {
  editingProduct.value = null
  form.value = {
    category: categories.value[0]?.id || '',
    title: '',
    slug: '',
    description: '',
    price: '',
    discount_percent: '0',
    stock: 0,
    is_active: true,
    is_featured: false,
  }
  stockStr.value = '0'
  formError.value = ''
  addingCategory.value = false
  categoryName.value = ''
  categoryError.value = ''
  for (const item of pendingUploads.value) URL.revokeObjectURL(item.preview)
  pendingUploads.value = []
  currentImages.value = []
  originalImageColors.value = {}
  showModal.value = true
}

function openEditModal(product: Product) {
  editingProduct.value = product
  form.value = {
    category: product.category,
    title: product.title,
    slug: product.slug,
    description: product.description,
    price: product.price,
    discount_percent: product.discount_percent ?? '0',
    stock: product.stock,
    is_active: product.is_active ?? true,
    is_featured: product.is_featured ?? false,
  }
  stockStr.value = String(product.stock)
  formError.value = ''
  addingCategory.value = false
  categoryName.value = ''
  categoryError.value = ''
  for (const item of pendingUploads.value) URL.revokeObjectURL(item.preview)
  pendingUploads.value = []
  currentImages.value = product.images.map(img => ({
    ...img,
    color_name: img.color_name || '',
    color_hex: img.color_name ? inferColorHex(img.color_name, img.color_hex) : (img.color_hex || ''),
  }))
  originalImageColors.value = Object.fromEntries(
    currentImages.value.map(img => [img.id, { color_name: img.color_name || '', color_hex: img.color_hex || '' }]),
  )
  showModal.value = true
}

function handleImageSelect(event: Event) {
  const input = event.target as HTMLInputElement
  if (!input.files) return
  for (const file of Array.from(input.files)) {
    const stem = file.name.replace(/\.[^.]+$/, '').replace(/[-_]+/g, ' ').trim()
    const matchedPreset = COLOR_PRESETS.find(
      p => stem.toLowerCase() === p.name.toLowerCase() || p.aliases?.some(a => stem.toLowerCase() === a),
    )
    pendingUploads.value.push({
      file,
      preview: URL.createObjectURL(file),
      color_name: matchedPreset ? matchedPreset.name : '',
      color_hex: matchedPreset ? matchedPreset.hex : '#9b666f',
    })
  }
  input.value = ''
}

function onColorNameInput(target: { color_name?: string; color_hex?: string }) {
  const name = (target.color_name || '').trim()
  if (!name) {
    target.color_hex = ''
    return
  }
  target.color_hex = inferColorHex(name)
}

function applyPreset(target: { color_name?: string; color_hex?: string }, presetName: string, presetHex: string) {
  target.color_name = presetName
  target.color_hex = presetHex
}

function removeNewImage(index: number) {
  const item = pendingUploads.value[index]
  if (item) URL.revokeObjectURL(item.preview)
  pendingUploads.value.splice(index, 1)
}

async function removeExistingImage(image: ProductImage) {
  if (!editingProduct.value) return
  try {
    await productService.deleteProductImage(editingProduct.value.slug, image.id)
    currentImages.value = currentImages.value.filter(i => i.id !== image.id)
    delete originalImageColors.value[image.id]
  } catch {
    formError.value = 'Could not remove the image. Please try again.'
  }
}

async function syncExistingImageColors(slug: string) {
  for (const img of currentImages.value) {
    const cname = (img.color_name || '').trim()
    const chex = cname ? inferColorHex(cname, img.color_hex) : ''
    const orig = originalImageColors.value[img.id]
    if (!orig || orig.color_name !== cname || orig.color_hex !== chex) {
      const alt = cname ? `${form.value.title.trim()} — ${cname}` : form.value.title.trim()
      await productService.updateProductImage(slug, img.id, {
        color_name: cname,
        color_hex: chex,
        alt_text: alt,
      })
      orig && (originalImageColors.value[img.id] = { color_name: cname, color_hex: chex })
    }
  }
}

async function uploadImages(slug: string) {
  if (pendingUploads.value.length === 0) return
  uploadingImages.value = true
  try {
    while (pendingUploads.value.length) {
      const next = pendingUploads.value[0]!
      const cname = next.color_name.trim()
      const chex = cname ? inferColorHex(cname, next.color_hex) : ''
      const alt = cname ? `${form.value.title.trim()} — ${cname}` : form.value.title.trim()
      const formData = new FormData()
      formData.append('image', next.file)
      formData.append('alt_text', alt)
      formData.append('color_name', cname)
      formData.append('color_hex', chex)
      formData.append('is_primary', currentImages.value.length === 0 ? 'true' : 'false')
      formData.append('sort_order', String(currentImages.value.length))
      const uploaded = await productService.uploadProductImage(slug, formData)
      currentImages.value.push(uploaded)
      pendingUploads.value.shift()
      URL.revokeObjectURL(next.preview)
    }
  } finally {
    uploadingImages.value = false
  }
}

function slugifyText(text: string): string {
  return text
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9\s-]/g, '')
    .replace(/[\s_-]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 240)
}

function extractSaveError(data: unknown): string {
  if (!data || typeof data !== 'object') {
    return 'Could not save the product. Please check the details and retry.'
  }
  const record = data as Record<string, unknown>
  if (typeof record.detail === 'string' && record.detail) return record.detail
  const priorityKeys = ['non_field_errors', 'title', 'slug', 'category', 'price', 'discount_percent', 'stock', 'image', 'color_hex']
  for (const key of [...priorityKeys, ...Object.keys(record)]) {
    const val = record[key]
    if (Array.isArray(val) && typeof val[0] === 'string' && val[0]) {
      return key === 'non_field_errors' ? val[0] : `${key.replace(/_/g, ' ')}: ${val[0]}`
    }
    if (typeof val === 'string' && val) return val
  }
  return 'Could not save the product. Please check the details and retry.'
}

async function saveProduct() {
  if (!String(form.value.title ?? '').trim() || !form.value.category || !String(form.value.price ?? '').trim()) {
    formError.value = 'Enter a title, category and price.'
    return
  }
  if (!Number.isFinite(Number(form.value.price)) || Number(form.value.price) < 0) {
    formError.value = 'Enter a valid price of zero or more.'
    return
  }
  if (!Number.isFinite(Number(form.value.discount_percent ?? 0)) || Number(form.value.discount_percent ?? 0) < 0 || Number(form.value.discount_percent ?? 0) > 100) {
    formError.value = 'Discount must be between 0 and 100 percent.'
    return
  }
  if (!/^\d+$/.test(String(stockStr.value).trim()) || !Number.isSafeInteger(Number(stockStr.value))) {
    formError.value = 'Stock must be a whole number of zero or more.'
    return
  }
  saving.value = true
  const manualSlug = String(form.value.slug ?? '').trim()
  form.value.slug = manualSlug ? slugifyText(manualSlug) : ''
  form.value.price = Number(form.value.price).toFixed(2)
  form.value.discount_percent = String(form.value.discount_percent ?? '').trim() || '0'
  sessionExpired.value = false
  formError.value = ''
  form.value.stock = Number(String(stockStr.value).trim())
  try {
    let slug: string
    if (editingProduct.value) {
      const updated = await productService.updateProduct(editingProduct.value.slug, form.value)
      slug = updated.slug
      editingProduct.value = { ...editingProduct.value, ...updated }
      form.value.slug = slug
    } else {
      let created: Product
      try {
        created = await productService.createProduct(form.value)
      } catch (err: any) {
        // If slug was left blank and auto-slug collided with an existing product, auto-suffix -2, -3...
        const errMsg = JSON.stringify(err?.response?.data || '').toLowerCase()
        if (!manualSlug && err?.response?.status === 400 && errMsg.includes('slug')) {
          const base = slugifyText(form.value.title) || 'product'
          let attemptCreated: Product | null = null
          for (let n = 2; n <= 10; n++) {
            try {
              attemptCreated = await productService.createProduct({ ...form.value, slug: `${base}-${n}` })
              break
            } catch (retryErr: any) {
              const retryMsg = JSON.stringify(retryErr?.response?.data || '').toLowerCase()
              if (retryErr?.response?.status !== 400 || !retryMsg.includes('slug')) throw retryErr
            }
          }
          if (!attemptCreated) throw err
          created = attemptCreated
        } else {
          throw err
        }
      }
      slug = created.slug
      editingProduct.value = created
    }
    await syncExistingImageColors(slug)
    await uploadImages(slug)
    showModal.value = false
    uiStore.showToast('Product saved.')
    await loadProducts()
  } catch (e: any) {
    if (e.response?.status === 401) {
      sessionExpired.value = true
      formError.value = 'Your session has expired. Sign in again in another tab, then return here and retry; your changes are still in this form.'
    } else if (!e.response) {
      formError.value = 'Could not reach the server or the request timed out. Your changes are still here; check the connection and retry.'
    } else if (e.response.status === 403) {
      formError.value = 'This account does not have permission to change products.'
    } else {
      formError.value = extractSaveError(e.response.data)
    }
  } finally {
    saving.value = false
  }
}

async function deleteProduct(product: Product) {
  if (!confirm(`Delete "${product.title}"?`)) return
  try {
    await productService.deleteProduct(product.slug)
    uiStore.showToast('Product deleted.')
    await loadProducts()
  } catch {
    listError.value = 'Could not delete the product. Please try again.'
  }
}

onMounted(async () => {
  await Promise.all([loadProducts(), loadCategories()])
})
</script>

<template>
  <AdminLayout>
    <div>
      <div class="flex flex-wrap gap-3 items-center justify-between mb-6">
        <h1 class="font-heading text-xl font-semibold">Products ({{ totalCount }})</h1>
        <div class="flex flex-wrap gap-2">
        <BaseButton size="sm" variant="secondary" :loading="importing" @click="importSignature">Import existing products</BaseButton>
        <BaseButton size="sm" @click="openCreateModal">
          <Plus class="w-4 h-4 mr-1" /> Add Product
        </BaseButton>
        </div>
      </div>

      <div v-if="importResult" role="status" class="mb-4 rounded-lg bg-green-50 p-4 text-sm text-green-900">
        <p>Imported {{ importResult.created.length }} products. Kept {{ importResult.skipped.length }} existing products unchanged.</p>
        <p v-if="importResult.created.length">Added: {{ importResult.created.join(', ') }}. Set stock after checking availability.</p>
        <p v-if="importResult.skipped.length">Already present: {{ importResult.skipped.join(', ') }}.</p>
      </div>
      <p v-if="listError" role="alert" class="mb-4 text-sm text-red-700">{{ listError }}</p>
      <div v-if="loading" class="bg-white rounded-[16px] border border-gray-100 overflow-hidden">
        <div class="p-8 text-center text-gray-600" role="status" aria-live="polite">Loading products…</div>
      </div>

      <div v-else class="bg-white rounded-[16px] border border-gray-100 overflow-hidden">
        <table class="w-full text-sm">
          <thead>
            <tr class="border-b border-gray-100">
              <th class="text-left px-4 py-3 font-medium text-gray-500">Product</th>
              <th class="text-left px-4 py-3 font-medium text-gray-500 hidden md:table-cell">Category</th>
              <th class="text-left px-4 py-3 font-medium text-gray-500">Price</th>
              <th class="text-left px-4 py-3 font-medium text-gray-500 hidden md:table-cell">Stock</th>
              <th class="text-right px-4 py-3 font-medium text-gray-500">Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="product in products" :key="product.id" class="border-b border-gray-50 hover:bg-gray-50">
              <td class="px-4 py-3">
                <div class="flex items-center gap-2 flex-wrap">
                  <span>{{ product.title }}</span>
                  <span v-if="extractColorOptions(product.images).length" class="inline-flex items-center gap-1" :title="extractColorOptions(product.images).map(c => c.name).join(', ')">
                    <span
                      v-for="opt in extractColorOptions(product.images)"
                      :key="opt.name"
                      class="h-3 w-3 rounded-full border border-black/15"
                      :style="{ backgroundColor: opt.hex }"
                    />
                  </span>
                </div>
              </td>
              <td class="px-4 py-3 hidden md:table-cell text-gray-500">{{ product.category_name }}</td>
              <td class="px-4 py-3"><span v-if="Number(product.effective_discount_percent ?? product.discount_percent) > 0" class="mr-2 text-gray-500 line-through">K{{ product.price }}</span>K{{ product.sale_price ?? product.price }}<span v-if="Number(product.effective_discount_percent ?? product.discount_percent) > 0" class="ml-2 text-xs font-medium text-rose-700">{{ Number(product.effective_discount_percent ?? product.discount_percent) }}% off</span></td>
              <td class="px-4 py-3 hidden md:table-cell">
                <span :class="product.stock <= 5 ? 'text-red-500 font-medium' : ''">
                  {{ product.stock }}
                </span>
              </td>
              <td class="px-4 py-3 text-right">
                <button class="p-1.5 hover:bg-gray-100 rounded-lg transition-colors" title="Edit" @click="openEditModal(product)">
                  <Pencil class="w-4 h-4 text-gray-400" />
                </button>
                <button class="p-1.5 hover:bg-red-50 rounded-lg transition-colors ml-1" title="Delete" @click="deleteProduct(product)">
                  <Trash2 class="w-4 h-4 text-red-400" />
                </button>
              </td>
            </tr>
            <tr v-if="products.length === 0">
              <td colspan="5" class="px-4 py-8 text-center text-gray-400">
                No products yet. Add your first product.
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="flex items-center justify-between mt-4 text-sm">
        <button :disabled="page === 1 || loading" @click="page--; loadProducts()">Previous</button>
        <span>Page {{ page }}</span>
        <button :disabled="!nextPage || loading" @click="page++; loadProducts()">Next</button>
      </div>

      <BaseModal :open="showModal" :title="editingProduct ? 'Edit Product' : 'Add Product'" @close="showModal = false">
        <div class="space-y-4">
          <BaseInput v-model="form.title" label="Title" required />
          <BaseInput v-model="form.slug" label="Slug" placeholder="leave blank to auto-generate" />
          <div class="space-y-2">
            <BaseSelect
              v-model="form.category"
              label="Category"
              required
              :disabled="categoryLoading || categories.length === 0"
              :options="categories.map(c => ({ value: c.id, label: c.name }))"
            />
            <p v-if="categoryLoading" class="text-sm text-gray-600">Loading categories…</p>
            <p v-else-if="categoryLoadError" role="alert" class="text-sm text-red-700">
              {{ categoryLoadError }} <button type="button" class="underline" @click="loadCategories">Retry</button>
            </p>
            <p v-else-if="categories.length === 0" class="text-sm text-gray-600">No categories yet. Add one below.</p>
            <button v-if="!addingCategory" type="button" class="text-sm font-medium underline" @click="addingCategory = true">Add a category</button>
            <div v-else class="space-y-2 rounded-xl border border-primary/40 p-3">
              <BaseInput v-model="categoryName" label="New category name" maxlength="100" :error="categoryError" />
              <div class="flex flex-wrap gap-2">
                <BaseButton size="sm" :loading="savingCategory" @click="createCategory">Create category</BaseButton>
                <BaseButton size="sm" variant="ghost" :disabled="savingCategory" @click="addingCategory = false; categoryError = ''">Cancel</BaseButton>
              </div>
            </div>
          </div>
          <div class="grid grid-cols-2 gap-4">
            <BaseInput v-model="form.price" label="Price (ZMW)" type="number" required />
            <div class="rounded-xl border border-rose-200 bg-rose-50/60 p-4 sm:col-span-2">
              <p class="font-semibold text-gray-900">Create a discount</p>
              <p class="mt-1 mb-3 text-sm text-gray-600">Set a percentage off the regular price. Enter 0 to remove the discount.</p>
              <BaseInput v-model="form.discount_percent" label="Discount (%)" type="number" min="0" max="100" step="0.01" />
              <p v-if="Number(form.discount_percent) > 0 && Number(form.discount_percent) <= 100 && Number(form.price) >= 0" class="mt-3 text-sm text-gray-700">Sale price: <strong>K{{ (Number(form.price) * (1 - Number(form.discount_percent) / 100)).toFixed(2) }}</strong> <span class="ml-2 text-gray-500 line-through">K{{ Number(form.price).toFixed(2) }}</span></p>
            </div>
            <BaseInput v-model="stockStr" label="Stock" type="number" />
          </div>
          <div>
            <label class="block text-sm font-medium text-dark mb-1.5">Description</label>
            <textarea
              v-model="form.description"
              class="w-full px-4 py-3 bg-white border border-primary/40 rounded-[14px] text-sm text-dark placeholder:text-muted/60 focus:outline-none focus:border-gold transition-colors"
              rows="6"
              placeholder="Write paragraphs separated by blank lines, ## Headings, and - bullet points..."
            />
            <p class="mt-1 text-xs text-muted">Supports blank-line paragraphs, headings (## Heading), and bullet lists (- Item).</p>
          </div>
          <div class="flex items-center gap-2">
            <input id="is_active" v-model="form.is_active" type="checkbox" class="rounded" />
            <label for="is_active" class="text-sm text-gray-600">Active</label>
          </div>

          <div>
            <div class="mb-2">
              <label class="block text-sm font-medium text-dark">Product Photos &amp; Colour Options</label>
              <p class="mt-0.5 text-xs text-muted">
                Upload one or more photos. If the item comes in multiple colours (e.g. Teal, Fuchsia, Bronze), name each photo’s colour below so shoppers can switch colours smoothly.
              </p>
            </div>

            <div v-if="currentImages.length > 0" class="space-y-2.5 mb-3">
              <div
                v-for="img in currentImages"
                :key="img.id"
                class="flex items-start gap-3 rounded-[14px] border border-primary/35 bg-white p-2.5"
              >
                <div class="relative w-16 h-16 shrink-0 rounded-[10px] overflow-hidden bg-primary/20">
                  <img :src="thumbnailUrl(img)" :alt="img.alt_text" class="w-full h-full object-cover" />
                </div>
                <div class="min-w-0 flex-1 space-y-2">
                  <div class="flex items-center gap-2">
                    <input
                      v-model="img.color_name"
                      type="text"
                      maxlength="60"
                      placeholder="Colour name (optional, e.g. Teal)"
                      class="h-9 min-w-0 flex-1 rounded-lg border border-primary/40 px-3 text-xs text-dark placeholder:text-muted/60 focus:border-gold focus:outline-none"
                      @input="onColorNameInput(img)"
                    />
                    <label
                      v-if="img.color_name?.trim()"
                      class="relative flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-lg border border-primary/40"
                      title="Pick swatch colour"
                    >
                      <span
                        class="h-5 w-5 rounded-full border border-black/15"
                        :style="{ backgroundColor: inferColorHex(img.color_name, img.color_hex) }"
                      />
                      <input
                        type="color"
                        class="sr-only"
                        :value="inferColorHex(img.color_name, img.color_hex)"
                        @input="img.color_hex = ($event.target as HTMLInputElement).value"
                      />
                    </label>
                    <button
                      type="button"
                      class="grid h-9 w-9 shrink-0 place-items-center rounded-lg text-gray-400 hover:bg-red-50 hover:text-red-500 transition-colors"
                      title="Remove photo"
                      @click="removeExistingImage(img)"
                    >
                      <X class="w-4 h-4" />
                    </button>
                  </div>
                  <div class="flex flex-wrap gap-1.5">
                    <button
                      v-for="preset in quickPresets"
                      :key="preset.name"
                      type="button"
                      class="inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] transition-colors"
                      :class="img.color_name?.trim().toLowerCase() === preset.name.toLowerCase() ? 'border-dark bg-dark text-white' : 'border-gray-200 bg-gray-50 text-gray-700 hover:bg-gray-100'"
                      @click="applyPreset(img, preset.name, preset.hex)"
                    >
                      <span class="h-2.5 w-2.5 rounded-full border border-black/15" :style="{ backgroundColor: preset.hex }" />
                      {{ preset.name }}
                    </button>
                    <button
                      v-if="img.color_name?.trim()"
                      type="button"
                      class="px-1.5 py-0.5 text-[11px] text-muted underline"
                      @click="img.color_name = ''; img.color_hex = ''"
                    >
                      Clear
                    </button>
                  </div>
                </div>
              </div>
            </div>

            <div v-if="pendingUploads.length > 0" class="space-y-2.5 mb-3">
              <div
                v-for="(item, i) in pendingUploads"
                :key="i"
                class="flex items-start gap-3 rounded-[14px] border border-dashed border-gold/60 bg-primary/10 p-2.5"
              >
                <div class="relative w-16 h-16 shrink-0 rounded-[10px] overflow-hidden bg-primary/20">
                  <img :src="item.preview" alt="New upload preview" class="w-full h-full object-cover" />
                </div>
                <div class="min-w-0 flex-1 space-y-2">
                  <div class="flex items-center gap-2">
                    <input
                      v-model="item.color_name"
                      type="text"
                      maxlength="60"
                      placeholder="Colour name (optional, e.g. Fuchsia)"
                      class="h-9 min-w-0 flex-1 rounded-lg border border-primary/40 bg-white px-3 text-xs text-dark placeholder:text-muted/60 focus:border-gold focus:outline-none"
                      @input="onColorNameInput(item)"
                    />
                    <label
                      v-if="item.color_name.trim()"
                      class="relative flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-lg border border-primary/40 bg-white"
                      title="Pick swatch colour"
                    >
                      <span
                        class="h-5 w-5 rounded-full border border-black/15"
                        :style="{ backgroundColor: inferColorHex(item.color_name, item.color_hex) }"
                      />
                      <input
                        type="color"
                        class="sr-only"
                        :value="inferColorHex(item.color_name, item.color_hex)"
                        @input="item.color_hex = ($event.target as HTMLInputElement).value"
                      />
                    </label>
                    <button
                      type="button"
                      class="grid h-9 w-9 shrink-0 place-items-center rounded-lg text-gray-500 hover:bg-red-50 hover:text-red-500 transition-colors"
                      title="Remove new photo"
                      @click="removeNewImage(i)"
                    >
                      <X class="w-4 h-4" />
                    </button>
                  </div>
                  <div class="flex flex-wrap gap-1.5">
                    <button
                      v-for="preset in quickPresets"
                      :key="preset.name"
                      type="button"
                      class="inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] transition-colors"
                      :class="item.color_name.trim().toLowerCase() === preset.name.toLowerCase() ? 'border-dark bg-dark text-white' : 'border-gray-200 bg-white text-gray-700 hover:bg-gray-100'"
                      @click="applyPreset(item, preset.name, preset.hex)"
                    >
                      <span class="h-2.5 w-2.5 rounded-full border border-black/15" :style="{ backgroundColor: preset.hex }" />
                      {{ preset.name }}
                    </button>
                    <button
                      v-if="item.color_name.trim()"
                      type="button"
                      class="px-1.5 py-0.5 text-[11px] text-muted underline"
                      @click="item.color_name = ''; item.color_hex = ''"
                    >
                      Clear
                    </button>
                  </div>
                </div>
              </div>
            </div>

            <label class="flex items-center gap-2 px-4 py-3 border border-dashed border-primary/40 rounded-[14px] cursor-pointer hover:bg-primary/10 transition-colors">
              <Upload class="w-4 h-4 text-muted" />
              <span class="text-sm text-muted">Add product photos</span>
              <input type="file" multiple accept="image/*" class="hidden" @change="handleImageSelect" />
            </label>
          </div>

          <p v-if="formError" role="alert" class="text-sm text-red-700">{{ formError }} <a v-if="sessionExpired" href="/auth/login?redirect=/admin/products" target="_blank" rel="noopener" class="underline">Sign in in a new tab</a></p>
          <div class="flex justify-end gap-3 pt-2">
            <BaseButton variant="ghost" @click="showModal = false">Cancel</BaseButton>
            <BaseButton :loading="saving || uploadingImages" @click="saveProduct">
              {{ editingProduct ? 'Update' : 'Create' }}
            </BaseButton>
          </div>
        </div>
      </BaseModal>
    </div>
  </AdminLayout>
</template>
