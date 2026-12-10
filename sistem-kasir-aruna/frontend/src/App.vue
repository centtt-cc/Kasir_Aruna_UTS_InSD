<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'

// ---------------------------------------------------------
// Konfigurasi API & Ambang Batas Stok
// ---------------------------------------------------------
const API_BASE = (
  import.meta.env.VITE_API_URL||
"https://kasir-aruna-uts-in-6vqutwul0-cent11.vercel.app"
).replace(/\/+$/,"");
const API_URL = API_BASE;
const API_BERAS = `${API_URL}/api/beras`
const API_TRANSAKSI = `${API_URL}/api/transaksi`
const THRESHOLD_MENIPIS = 10 // 0 = Habis, 1-10 = Menipis, >10 = Aman

// ---------------------------------------------------------
// Navigasi Halaman (Tersinkronisasi dengan URL Hash)
// Halaman: 'kasir' | 'transaksi-berhasil' | 'transaksi-gagal' | 'stok' | 'history'
// ---------------------------------------------------------
const activePage = ref('kasir')

export async function apiRequest(endpoint,
option = {}) {
  const response = await fetch (
    `${API_URL}${endpoint}`,
    {
      ...options,
      headers:{
        "Content-Type":"application/json",
        ...options.headers,
      },
    }
  });

  if (!response.ok){
    throw new Error(`API Error: ${response.status}`);
  }

  return response.json():
}

function navigateTo(page) {
  activePage.value = page
  if (window.location.hash !== `#/${page}`) {
    window.location.hash = `#/${page}`
  }
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function syncPageFromHash() {
  const raw = window.location.hash.replace(/^#\/?/, '')
  const validPages = ['kasir', 'transaksi-berhasil', 'transaksi-gagal', 'stok', 'history']
  if (validPages.includes(raw)) {
    if ((raw === 'transaksi-berhasil' || raw === 'transaksi-gagal') && !lastTransaksi.value) {
      activePage.value = 'kasir'
      return
    }
    activePage.value = raw
  } else {
    activePage.value = 'kasir'
  }
}

// ---------------------------------------------------------
// State Data Utama (Vue 3 Composition API)
// ---------------------------------------------------------
const berasList = ref([])
const historyList = ref([])
const isLoadingBeras = ref(false)
const isLoadingHistory = ref(false)
const errorMessage = ref('')
const toast = ref({ type: '', message: '' })

// State Kasir & Keranjang Pesanan
const kasirSearch = ref('')
const kasirCategoryFilter = ref('Semua')
const kasirSortOrder = ref('asc')
const cart = ref([]) // [{ beras_id, nama, kemasan, harga, stok_saat_ini, jumlah }]
const customerName = ref('')
const paymentMethod = ref('Tunai')
const isProcessingOrder = ref(false)
const lastTransaksi = ref(null)

// State Kelola Stok
const stokSearch = ref('')
const stokSortOrder = ref('asc')
const showProductModal = ref(false)
const isEditingProduct = ref(false)
const editingProductId = ref(null)
const isSubmittingProduct = ref(false)
const productFormError = ref('')
const productForm = ref({
  nama: '',
  kategori: 'Premium',
  kemasan: '5 kg',
  harga: 75000,
  jumlah_stok: 10,
  deskripsi: ''
})

// State Modal Restock Cepat
const showRestockModal = ref(false)
const restockTarget = ref(null)
const restockMode = ref('tambah') // 'tambah' | 'set'
const restockAmount = ref(10)
const isSubmittingRestock = ref(false)
const restockError = ref('')

// State History Filter
const historyStatusFilter = ref('SEMUA') // 'SEMUA' | 'BERHASIL' | 'GAGAL'
const historySearch = ref('')

// ---------------------------------------------------------
// Helper Format & Notifikasi
// ---------------------------------------------------------
function formatRupiah(angka) {
  return new Intl.NumberFormat('id-ID', {
    style: 'currency',
    currency: 'IDR',
    minimumFractionDigits: 0
  }).format(Number(angka) || 0)
}

function getStockStatus(stok) {
  if (stok === 0) return 'Habis'
  if (stok <= THRESHOLD_MENIPIS) return 'Menipis'
  return 'Aman'
}

function showToast(type, message) {
  toast.value = { type, message }
  setTimeout(() => {
    if (toast.value.message === message) {
      toast.value = { type: '', message: '' }
    }
  }, 3500)
}

// ---------------------------------------------------------
// Fetch API (Native fetch + async/await + try/catch)
// ---------------------------------------------------------
async function fetchBeras() {
  isLoadingBeras.value = true
  errorMessage.value = ''
  try {
    const response = await fetch(API_BERAS)
    if (!response.ok) {
      throw new Error(`Server merespons dengan status ${response.status}`)
    }
    const data = await response.json()
    berasList.value = data
    syncCartStockInfo()
  } catch (err) {
    errorMessage.value =
      'Gagal terhubung ke backend FastAPI. Pastikan server berjalan di http://127.0.0.1:8000.'
    console.error('Error fetchBeras:', err)
  } finally {
    isLoadingBeras.value = false
  }
}

async function fetchHistory() {
  isLoadingHistory.value = true
  try {
    const response = await fetch(API_TRANSAKSI)
    if (!response.ok) {
      throw new Error(`Gagal memuat history (HTTP ${response.status})`)
    }
    historyList.value = await response.json()
  } catch (err) {
    console.error('Error fetchHistory:', err)
  } finally {
    isLoadingHistory.value = false
  }
}

async function refreshAllData() {
  await Promise.all([fetchBeras(), fetchHistory()])
}

// ---------------------------------------------------------
// Computed: Katalog Kasir (Filter -> Sort Berantai)
// ---------------------------------------------------------
const kategoriOptions = computed(() => {
  const unik = Array.from(new Set(berasList.value.map((item) => item.kategori)))
  return ['Semua', ...unik]
})

const filteredKasirBeras = computed(() => {
  const keyword = kasirSearch.value.trim().toLowerCase()
  return berasList.value.filter((item) => {
    const matchCategory =
      kasirCategoryFilter.value === 'Semua' || item.kategori === kasirCategoryFilter.value
    const matchKeyword =
      !keyword ||
      item.nama.toLowerCase().includes(keyword) ||
      item.kategori.toLowerCase().includes(keyword) ||
      item.kemasan.toLowerCase().includes(keyword)
    return matchCategory && matchKeyword
  })
})

const sortedKasirBeras = computed(() => {
  return [...filteredKasirBeras.value].sort((a, b) => {
    const cmp = a.nama.localeCompare(b.nama, 'id', { sensitivity: 'base' })
    return kasirSortOrder.value === 'asc' ? cmp : -cmp
  })
})

// ---------------------------------------------------------
// Computed: Keranjang Kasir
// ---------------------------------------------------------
const cartTotalItems = computed(() => {
  return cart.value.reduce((sum, item) => sum + (Number(item.jumlah) || 0), 0)
})

const cartTotalPrice = computed(() => {
  return cart.value.reduce((sum, item) => sum + item.harga * (Number(item.jumlah) || 0), 0)
})

const cartStockWarnings = computed(() => {
  return cart.value
    .filter((item) => {
      const current = berasList.value.find((b) => b.id === item.beras_id)
      const stok = current ? current.jumlah_stok : 0
      return stok === 0 || Number(item.jumlah) > stok
    })
    .map((item) => {
      const current = berasList.value.find((b) => b.id === item.beras_id)
      const stok = current ? current.jumlah_stok : 0
      if (stok === 0) return `${item.nama}: stok habis (0 tersedia)`
      return `${item.nama}: diminta ${item.jumlah}, tersedia ${stok}`
    })
})

// ---------------------------------------------------------
// Computed: Kelola Stok (4 Tile Ringkasan + Filter -> Sort + CSS Chart)
// ---------------------------------------------------------
const totalJenisBeras = computed(() => berasList.value.length)

const stokMenipisDanHabis = computed(() => {
  return berasList.value.filter((item) => item.jumlah_stok <= THRESHOLD_MENIPIS).length
})

const totalKemasanStok = computed(() => {
  return berasList.value.reduce((sum, item) => sum + Number(item.jumlah_stok), 0)
})

const totalNilaiStok = computed(() => {
  return berasList.value.reduce((sum, item) => sum + Number(item.jumlah_stok) * Number(item.harga), 0)
})

const filteredStokBeras = computed(() => {
  const keyword = stokSearch.value.trim().toLowerCase()
  if (!keyword) return berasList.value
  return berasList.value.filter(
    (item) =>
      item.nama.toLowerCase().includes(keyword) ||
      item.kategori.toLowerCase().includes(keyword) ||
      item.kemasan.toLowerCase().includes(keyword)
  )
})

const sortedStokBeras = computed(() => {
  return [...filteredStokBeras.value].sort((a, b) => {
    const cmp = a.nama.localeCompare(b.nama, 'id', { sensitivity: 'base' })
    return stokSortOrder.value === 'asc' ? cmp : -cmp
  })
})

const categoryStockSummary = computed(() => {
  const grouped = berasList.value.reduce((acc, item) => {
    if (!acc[item.kategori]) {
      acc[item.kategori] = { kategori: item.kategori, totalStok: 0, jumlahProduk: 0 }
    }
    acc[item.kategori].totalStok += item.jumlah_stok
    acc[item.kategori].jumlahProduk += 1
    return acc
  }, {})

  const list = Object.values(grouped).sort((a, b) => b.totalStok - a.totalStok)
  const maxStok = list.reduce((max, item) => (item.totalStok > max ? item.totalStok : max), 0)

  return list.map((item) => ({
    ...item,
    persenLebar: maxStok > 0 ? Math.round((item.totalStok / maxStok) * 100) : 0
  }))
})

// ---------------------------------------------------------
// Computed: History Transaksi (4 Tile Ringkasan + Filter)
// ---------------------------------------------------------
const totalTransaksiCount = computed(() => historyList.value.length)

const transaksiBerhasilCount = computed(() => {
  return historyList.value.filter((t) => t.status === 'BERHASIL').length
})

const transaksiGagalCount = computed(() => {
  return historyList.value.filter((t) => t.status === 'GAGAL').length
})

const totalPendapatan = computed(() => {
  return historyList.value
    .filter((t) => t.status === 'BERHASIL')
    .reduce((sum, t) => sum + Number(t.total_harga), 0)
})

const filteredHistory = computed(() => {
  const keyword = historySearch.value.trim().toLowerCase()
  return historyList.value.filter((trx) => {
    const matchStatus =
      historyStatusFilter.value === 'SEMUA' || trx.status === historyStatusFilter.value
    const matchKeyword =
      !keyword ||
      trx.kode_transaksi.toLowerCase().includes(keyword) ||
      trx.nama_pelanggan.toLowerCase().includes(keyword) ||
      trx.items.some((i) => i.nama_beras.toLowerCase().includes(keyword)) ||
      (trx.alasan_gagal && trx.alasan_gagal.toLowerCase().includes(keyword))
    return matchStatus && matchKeyword
  })
})

// ---------------------------------------------------------
// Aksi Keranjang & Checkout Kasir
// ---------------------------------------------------------
function syncCartStockInfo() {
  cart.value = cart.value.map((cartItem) => {
    const latest = berasList.value.find((b) => b.id === cartItem.beras_id)
    if (!latest) return cartItem
    return {
      ...cartItem,
      nama: latest.nama,
      kemasan: latest.kemasan,
      harga: latest.harga,
      stok_saat_ini: latest.jumlah_stok
    }
  })
}

function addToCart(beras) {
  const existing = cart.value.find((item) => item.beras_id === beras.id)
  if (existing) {
    existing.jumlah += 1
  } else {
    cart.value.push({
      beras_id: beras.id,
      nama: beras.nama,
      kemasan: beras.kemasan,
      harga: beras.harga,
      stok_saat_ini: beras.jumlah_stok,
      jumlah: 1
    })
  }
  showToast('success', `"${beras.nama}" ditambahkan ke pesanan.`)
}

function updateCartQty(berasId, delta) {
  const target = cart.value.find((item) => item.beras_id === berasId)
  if (!target) return
  const nextQty = Number(target.jumlah) + delta
  if (nextQty <= 0) {
    removeFromCart(berasId)
  } else {
    target.jumlah = nextQty
  }
}

function removeFromCart(berasId) {
  cart.value = cart.value.filter((item) => item.beras_id !== berasId)
}

function clearCart() {
  cart.value = []
}

async function handleCheckout() {
  if (cart.value.length === 0) {
    showToast('error', 'Keranjang pesanan masih kosong. Pilih jenis beras terlebih dahulu.')
    return
  }

  // Validasi jumlah >= 1
  const invalidItem = cart.value.find((item) => !Number.isInteger(Number(item.jumlah)) || Number(item.jumlah) < 1)
  if (invalidItem) {
    showToast('error', `Jumlah beli untuk "${invalidItem.nama}" harus bilangan bulat minimal 1.`)
    return
  }

  isProcessingOrder.value = true
  try {
    const payload = {
      nama_pelanggan: customerName.value.trim() || 'Pelanggan Umum',
      metode_pembayaran: paymentMethod.value,
      items: cart.value.map((item) => ({
        beras_id: item.beras_id,
        jumlah: Number(item.jumlah)
      }))
    }

    const response = await fetch(API_TRANSAKSI, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}))
      throw new Error(errData.detail || `Gagal memproses transaksi (HTTP ${response.status})`)
    }

    const result = await response.json()
    lastTransaksi.value = result

    // Segarkan stok & history dari backend
    await refreshAllData()

    if (result.status === 'BERHASIL') {
      // Kosongkan keranjang dan arahkan ke halaman Transaksi Berhasil
      cart.value = []
      customerName.value = ''
      navigateTo('transaksi-berhasil')
    } else {
      // Pertahankan keranjang agar kasir mudah memperbaiki pesanan, arahkan ke halaman Transaksi Gagal
      navigateTo('transaksi-gagal')
    }
  } catch (err) {
    showToast('error', err.message || 'Gagal menghubungi server kasir.')
  } finally {
    isProcessingOrder.value = false
  }
}

function openHistoryDetail(trx) {
  lastTransaksi.value = trx
  if (trx.status === 'BERHASIL') {
    navigateTo('transaksi-berhasil')
  } else {
    navigateTo('transaksi-gagal')
  }
}

function printReceipt() {
  window.print()
}

// ---------------------------------------------------------
// Aksi Kelola Stok Beras (CRUD + Restock Cepat)
// ---------------------------------------------------------
function openCreateProductModal() {
  isEditingProduct.value = false
  editingProductId.value = null
  productFormError.value = ''
  productForm.value = {
    nama: '',
    kategori: 'Premium',
    kemasan: '5 kg',
    harga: 75000,
    jumlah_stok: 15,
    deskripsi: ''
  }
  showProductModal.value = true
}

function openEditProductModal(item) {
  isEditingProduct.value = true
  editingProductId.value = item.id
  productFormError.value = ''
  productForm.value = {
    nama: item.nama,
    kategori: item.kategori,
    kemasan: item.kemasan,
    harga: item.harga,
    jumlah_stok: item.jumlah_stok,
    deskripsi: item.deskripsi || ''
  }
  showProductModal.value = true
}

function closeProductModal() {
  showProductModal.value = false
  productFormError.value = ''
}

async function handleSubmitProduct() {
  productFormError.value = ''
  const nama = productForm.value.nama.trim()
  const kategori = productForm.value.kategori.trim()
  const kemasan = productForm.value.kemasan.trim()
  const harga = Number(productForm.value.harga)
  const jumlah_stok = Number(productForm.value.jumlah_stok)
  const deskripsi = productForm.value.deskripsi.trim()

  if (!nama || !kategori || !kemasan) {
    productFormError.value = 'Nama beras, kategori, dan kemasan wajib diisi.'
    return
  }
  if (!Number.isInteger(harga) || harga <= 0) {
    productFormError.value = 'Harga harus berupa angka bulat lebih dari 0.'
    return
  }
  if (!Number.isInteger(jumlah_stok) || jumlah_stok < 0) {
    productFormError.value = 'Jumlah stok harus berupa angka bulat >= 0.'
    return
  }

  isSubmittingProduct.value = true
  try {
    const url = isEditingProduct.value ? `${API_BERAS}/${editingProductId.value}` : API_BERAS
    const method = isEditingProduct.value ? 'PUT' : 'POST'
    const response = await fetch(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nama, kategori, kemasan, harga, jumlah_stok, deskripsi })
    })

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}))
      throw new Error(errData.detail || `Gagal menyimpan produk beras (HTTP ${response.status})`)
    }

    closeProductModal()
    await fetchBeras()
    showToast(
      'success',
      isEditingProduct.value ? `Data "${nama}" berhasil diperbarui.` : `Jenis beras "${nama}" berhasil ditambahkan.`
    )
  } catch (err) {
    productFormError.value = err.message || 'Terjadi kesalahan saat menyimpan data.'
  } finally {
    isSubmittingProduct.value = false
  }
}

async function handleDeleteProduct(item) {
  const confirmed = window.confirm(`Yakin ingin menghapus "${item.nama}" dari daftar stok?`)
  if (!confirmed) return

  try {
    const response = await fetch(`${API_BERAS}/${item.id}`, { method: 'DELETE' })
    if (!response.ok) {
      throw new Error(`Gagal menghapus produk (HTTP ${response.status})`)
    }
    removeFromCart(item.id)
    await fetchBeras()
    showToast('success', `"${item.nama}" berhasil dihapus.`)
  } catch (err) {
    showToast('error', err.message || 'Gagal menghapus produk beras.')
  }
}

function openRestockModal(item) {
  restockTarget.value = item
  restockMode.value = 'tambah'
  restockAmount.value = 10
  restockError.value = ''
  showRestockModal.value = true
}

function closeRestockModal() {
  showRestockModal.value = false
  restockTarget.value = null
  restockError.value = ''
}

async function handleSubmitRestock() {
  if (!restockTarget.value) return
  const qty = Number(restockAmount.value)
  if (!Number.isInteger(qty) || qty < 0) {
    restockError.value = 'Jumlah stok harus angka bulat >= 0.'
    return
  }

  isSubmittingRestock.value = true
  restockError.value = ''
  try {
    const response = await fetch(`${API_BERAS}/${restockTarget.value.id}/stok`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: restockMode.value, jumlah: qty })
    })
    if (!response.ok) {
      const errData = await response.json().catch(() => ({}))
      throw new Error(errData.detail || `Gagal memperbarui stok (HTTP ${response.status})`)
    }
    const updated = await response.json()
    closeRestockModal()
    await fetchBeras()
    showToast('success', `Stok "${updated.nama}" sekarang menjadi ${updated.jumlah_stok} kemasan.`)
  } catch (err) {
    restockError.value = err.message || 'Gagal menghubungi server.'
  } finally {
    isSubmittingRestock.value = false
  }
}

onMounted(() => {
  syncPageFromHash()
  window.addEventListener('hashchange', syncPageFromHash)
  refreshAllData()
})

onUnmounted(() => {
  window.removeEventListener('hashchange', syncPageFromHash)
})
</script>

<template>
  <div class="app-wrapper">
    <!-- Top Header & Navigasi Kasir Aruna -->
    <header class="app-header no-print">
      <div class="header-inner">
        <div class="brand-area" @click="navigateTo('kasir')" role="button" tabindex="0">
          <div class="brand-logo" aria-hidden="true">🌾</div>
          <div>
            <span class="brand-badge">POS &amp; Inventaris Beras</span>
            <h1>Kasir Aruna</h1>
          </div>
        </div>

        <nav class="main-nav" aria-label="Menu Utama Kasir Aruna">
          <button
            class="nav-btn"
            :class="{ active: activePage === 'kasir' }"
            @click="navigateTo('kasir')"
            type="button"
          >
            🛒 Kasir Pesanan
            <span v-if="cartTotalItems > 0" class="nav-pill">{{ cartTotalItems }}</span>
          </button>

          <button
            class="nav-btn"
            :class="{ active: activePage === 'stok' }"
            @click="navigateTo('stok')"
            type="button"
          >
            📦 Kelola Stok
            <span v-if="stokMenipisDanHabis > 0" class="nav-pill nav-pill-warn">
              {{ stokMenipisDanHabis }}
            </span>
          </button>

          <button
            class="nav-btn"
            :class="{ active: activePage === 'history' }"
            @click="navigateTo('history')"
            type="button"
          >
            🧾 History
            <span class="nav-pill">{{ totalTransaksiCount }}</span>
          </button>
        </nav>
      </div>
    </header>

    <main class="container">
      <!-- Notifikasi Toast -->
      <div
        v-if="toast.message"
        class="toast-banner no-print"
        :class="toast.type === 'success' ? 'toast-success' : 'toast-error'"
        role="status"
      >
        {{ toast.message }}
      </div>

      <!-- Error Koneksi Global -->
      <section v-if="errorMessage && activePage !== 'transaksi-berhasil' && activePage !== 'transaksi-gagal'" class="state-box state-error">
        <h2>Koneksi Backend Bermasalah</h2>
        <p>{{ errorMessage }}</p>
        <button class="btn btn-primary" @click="refreshAllData" type="button">Coba Hubungkan Lagi</button>
      </section>

      <!-- =========================================================
           HALAMAN 1: KASIR & PEMESANAN BERAS
           ========================================================= -->
      <template v-else-if="activePage === 'kasir'">
        <div class="page-intro">
          <div>
            <h2>Kasir Penjualan Beras Aruna</h2>
            <p>Pilih jenis beras ke keranjang pesanan. Stok dicek otomatis saat transaksi diproses.</p>
          </div>
          <button class="btn btn-secondary" @click="refreshAllData" :disabled="isLoadingBeras" type="button">
            {{ isLoadingBeras ? 'Memuat...' : 'Muat Ulang Stok' }}
          </button>
        </div>

        <div class="kasir-layout">
          <!-- Kolom Kiri: Katalog Jenis Beras -->
          <section class="catalog-panel">
            <div class="toolbar">
              <div class="search-box">
                <input
                  v-model="kasirSearch"
                  type="search"
                  placeholder="Cari nama beras, jenis, atau kemasan (mis. Pandan, Organik, 25 kg)..."
                  aria-label="Cari beras"
                />
              </div>

              <div class="toolbar-actions">
                <select v-model="kasirCategoryFilter" class="select-input" aria-label="Filter kategori">
                  <option v-for="kat in kategoriOptions" :key="kat" :value="kat">
                    Kategori: {{ kat }}
                  </option>
                </select>

                <button
                  class="btn btn-secondary"
                  @click="kasirSortOrder = kasirSortOrder === 'asc' ? 'desc' : 'asc'"
                  type="button"
                >
                  Urutkan: {{ kasirSortOrder === 'asc' ? 'A → Z' : 'Z → A' }}
                </button>
              </div>
            </div>

            <div v-if="isLoadingBeras" class="state-box">
              <div class="spinner"></div>
              <p>Memuat katalog beras Aruna...</p>
            </div>

            <div v-else-if="sortedKasirBeras.length === 0" class="state-box">
              <h3>Beras Tidak Ditemukan</h3>
              <p>Tidak ada jenis beras yang cocok dengan pencarian Anda.</p>
              <button
                class="btn btn-secondary"
                @click="kasirSearch = ''; kasirCategoryFilter = 'Semua'"
                type="button"
              >
                Reset Filter
              </button>
            </div>

            <div v-else class="product-grid">
              <article
                v-for="item in sortedKasirBeras"
                :key="item.id"
                class="product-card"
                :class="{ 'product-card-empty': item.jumlah_stok === 0 }"
              >
                <div class="product-card-top">
                  <span class="category-pill">{{ item.kategori }} • {{ item.kemasan }}</span>
                  <span
                    class="status-badge"
                    :class="{
                      'badge-habis': item.jumlah_stok === 0,
                      'badge-menipis': item.jumlah_stok > 0 && item.jumlah_stok <= THRESHOLD_MENIPIS,
                      'badge-aman': item.jumlah_stok > THRESHOLD_MENIPIS
                    }"
                  >
                    {{ getStockStatus(item.jumlah_stok) }} ({{ item.jumlah_stok }})
                  </span>
                </div>

                <h3 class="product-name">{{ item.nama }}</h3>
                <p class="product-desc">{{ item.deskripsi || 'Beras pilihan berkualitas dari Toko Aruna.' }}</p>

                <div class="product-card-bottom">
                  <div class="product-price">{{ formatRupiah(item.harga) }}</div>
                  <button
                    class="btn btn-sm"
                    :class="item.jumlah_stok === 0 ? 'btn-outline-danger' : 'btn-primary'"
                    @click="addToCart(item)"
                    type="button"
                  >
                    {{ item.jumlah_stok === 0 ? '+ Pesan (Stok Habis)' : '+ Tambah' }}
                  </button>
                </div>
              </article>
            </div>
          </section>

          <!-- Kolom Kanan: Panel Keranjang & Checkout -->
          <aside class="cart-panel" aria-label="Keranjang Pesanan">
            <div class="cart-header">
              <h3>Keranjang Pesanan</h3>
              <button v-if="cart.length > 0" class="btn-link-danger" @click="clearCart" type="button">
                Kosongkan
              </button>
            </div>

            <div class="form-group">
              <label for="customerName">Nama Pelanggan</label>
              <input
                id="customerName"
                v-model="customerName"
                type="text"
                placeholder="Contoh: Ibu Rina (opsional)"
              />
            </div>

            <div class="form-group">
              <label for="paymentMethod">Metode Pembayaran</label>
              <select id="paymentMethod" v-model="paymentMethod" class="select-input full-width">
                <option value="Tunai">Tunai</option>
                <option value="QRIS">QRIS</option>
                <option value="Transfer Bank">Transfer Bank</option>
              </select>
            </div>

            <div v-if="cart.length === 0" class="cart-empty">
              <p>Belum ada beras yang dipilih.</p>
              <small>Klik <strong>+ Tambah</strong> pada daftar beras di samping untuk mulai membuat pesanan.</small>
            </div>

            <div v-else class="cart-items">
              <div v-for="item in cart" :key="item.beras_id" class="cart-item">
                <div class="cart-item-info">
                  <strong>{{ item.nama }}</strong>
                  <span class="cart-item-meta">
                    {{ item.kemasan }} • {{ formatRupiah(item.harga) }} • Stok: {{ item.stok_saat_ini }}
                  </span>
                </div>

                <div class="cart-item-controls">
                  <div class="qty-control">
                    <button type="button" @click="updateCartQty(item.beras_id, -1)" aria-label="Kurangi">−</button>
                    <input
                      v-model.number="item.jumlah"
                      type="number"
                      min="1"
                      step="1"
                      aria-label="Jumlah pesanan"
                    />
                    <button type="button" @click="updateCartQty(item.beras_id, 1)" aria-label="Tambah">+</button>
                  </div>
                  <div class="cart-item-sub">
                    <strong>{{ formatRupiah(item.harga * (Number(item.jumlah) || 0)) }}</strong>
                    <button class="btn-remove" @click="removeFromCart(item.beras_id)" type="button">
                      Hapus
                    </button>
                  </div>
                </div>
              </div>
            </div>

            <!-- Indikator Peringatan Stok (Tetap bisa diproses agar masuk Halaman Gagal) -->
            <div v-if="cartStockWarnings.length > 0" class="cart-warning-box">
              <strong>⚠️ Perhatian Ketersediaan Stok:</strong>
              <ul>
                <li v-for="(warn, idx) in cartStockWarnings" :key="idx">{{ warn }}</li>
              </ul>
              <small>Jika tetap diproses, sistem akan mengarahkan ke halaman <strong>Transaksi Gagal</strong> beserta alasannya.</small>
            </div>

            <div class="cart-summary">
              <div class="summary-row">
                <span>Total Kemasan</span>
                <strong>{{ cartTotalItems }} kemasan</strong>
              </div>
              <div class="summary-row summary-total">
                <span>Total Bayar</span>
                <strong>{{ formatRupiah(cartTotalPrice) }}</strong>
              </div>
            </div>

            <button
              class="btn btn-primary btn-checkout"
              :disabled="cart.length === 0 || isProcessingOrder"
              @click="handleCheckout"
              type="button"
            >
              {{ isProcessingOrder ? 'Memproses Transaksi...' : 'Proses Pesanan Sekarang' }}
            </button>
          </aside>
        </div>
      </template>

      <!-- =========================================================
           HALAMAN 2: TRANSAKSI BERHASIL
           ========================================================= -->
      <template v-else-if="activePage === 'transaksi-berhasil' && lastTransaksi">
        <section class="result-card result-success">
          <div class="result-icon icon-success" aria-hidden="true">✓</div>
          <span class="result-badge badge-aman">TRANSAKSI BERHASIL</span>
          <h2>Pembayaran &amp; Pesanan Berhasil Diproses!</h2>
          <p class="result-subtitle">
            Terima kasih telah berbelanja di <strong>Toko Beras Aruna</strong>. Stok telah otomatis diperbarui.
          </p>

          <div class="receipt-meta">
            <div>
              <span>No. Transaksi</span>
              <strong>{{ lastTransaksi.kode_transaksi }}</strong>
            </div>
            <div>
              <span>Waktu</span>
              <strong>{{ lastTransaksi.waktu }}</strong>
            </div>
            <div>
              <span>Pelanggan</span>
              <strong>{{ lastTransaksi.nama_pelanggan }}</strong>
            </div>
            <div>
              <span>Pembayaran</span>
              <strong>{{ lastTransaksi.metode_pembayaran }}</strong>
            </div>
          </div>

          <div class="table-container">
            <table class="inventory-table">
              <thead>
                <tr>
                  <th>Jenis Beras</th>
                  <th>Kemasan</th>
                  <th>Harga</th>
                  <th>Jumlah</th>
                  <th>Subtotal</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(item, idx) in lastTransaksi.items" :key="idx">
                  <td data-label="Jenis Beras" class="cell-name">{{ item.nama_beras }}</td>
                  <td data-label="Kemasan">{{ item.kemasan }}</td>
                  <td data-label="Harga">{{ formatRupiah(item.harga_satuan) }}</td>
                  <td data-label="Jumlah">{{ item.jumlah }}</td>
                  <td data-label="Subtotal" class="cell-stock">{{ formatRupiah(item.subtotal) }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="receipt-total-bar">
            <span>Total Pembayaran ({{ lastTransaksi.total_item }} kemasan)</span>
            <strong>{{ formatRupiah(lastTransaksi.total_harga) }}</strong>
          </div>

          <div class="result-actions no-print">
            <button class="btn btn-primary" @click="navigateTo('kasir')" type="button">
              + Buat Pesanan Baru
            </button>
            <button class="btn btn-secondary" @click="printReceipt" type="button">
              🖨️ Cetak Struk
            </button>
            <button class="btn btn-secondary" @click="navigateTo('history')" type="button">
              Lihat History Transaksi
            </button>
          </div>
        </section>
      </template>

      <!-- =========================================================
           HALAMAN 3: TRANSAKSI GAGAL (BESERTA ALASAN GAGAL)
           ========================================================= -->
      <template v-else-if="activePage === 'transaksi-gagal' && lastTransaksi">
        <section class="result-card result-failed">
          <div class="result-icon icon-failed" aria-hidden="true">✕</div>
          <span class="result-badge badge-habis">TRANSAKSI GAGAL</span>
          <h2>Pesanan Tidak Dapat Diproses</h2>
          <p class="result-subtitle">
            Stok beras tidak mencukupi atau sedang habis. Tidak ada stok yang dikurangi dan transaksi telah dicatat di History.
          </p>

          <!-- Kotak Alasan Gagal -->
          <div class="failure-reason-box" role="alert">
            <h3>Alasan Transaksi Gagal:</h3>
            <ul v-if="lastTransaksi.detail_alasan && lastTransaksi.detail_alasan.length > 0">
              <li v-for="(alasan, idx) in lastTransaksi.detail_alasan" :key="idx">
                {{ alasan }}
              </li>
            </ul>
            <p v-else>{{ lastTransaksi.alasan_gagal }}</p>
          </div>

          <div class="receipt-meta">
            <div>
              <span>No. Referensi</span>
              <strong>{{ lastTransaksi.kode_transaksi }}</strong>
            </div>
            <div>
              <span>Waktu Percobaan</span>
              <strong>{{ lastTransaksi.waktu }}</strong>
            </div>
            <div>
              <span>Pelanggan</span>
              <strong>{{ lastTransaksi.nama_pelanggan }}</strong>
            </div>
            <div>
              <span>Metode Bayar</span>
              <strong>{{ lastTransaksi.metode_pembayaran }}</strong>
            </div>
          </div>

          <div class="table-container">
            <table class="inventory-table">
              <thead>
                <tr>
                  <th>Jenis Beras Diminta</th>
                  <th>Kemasan</th>
                  <th>Jumlah Diminta</th>
                  <th>Estimasi Subtotal</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(item, idx) in lastTransaksi.items" :key="idx">
                  <td data-label="Jenis Beras" class="cell-name">{{ item.nama_beras }}</td>
                  <td data-label="Kemasan">{{ item.kemasan }}</td>
                  <td data-label="Jumlah Diminta">{{ item.jumlah }} kemasan</td>
                  <td data-label="Estimasi Subtotal">{{ formatRupiah(item.subtotal) }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="result-actions no-print">
            <button class="btn btn-primary" @click="navigateTo('kasir')" type="button">
              ← Kembali ke Kasir (Ubah Pesanan)
            </button>
            <button class="btn btn-secondary" @click="navigateTo('stok')" type="button">
              📦 Kelola &amp; Tambah Stok
            </button>
            <button class="btn btn-secondary" @click="navigateTo('history')" type="button">
              Lihat History
            </button>
          </div>
        </section>
      </template>

      <!-- =========================================================
           HALAMAN 4: MENU KELOLA STOK BERAS
           ========================================================= -->
      <template v-else-if="activePage === 'stok'">
        <div class="page-intro">
          <div>
            <h2>Kelola Stok Beras Aruna</h2>
            <p>Tambah jenis beras baru, lakukan restock cepat, perbarui harga, atau hapus produk.</p>
          </div>
          <button class="btn btn-primary" @click="openCreateProductModal" type="button">
            + Tambah Jenis Beras
          </button>
        </div>

        <!-- 4 Tile Ringkasan Stok (Computed) -->
        <section class="summary-grid" aria-label="Ringkasan Stok Beras">
          <article class="summary-card">
            <span class="summary-label">Total Jenis Beras</span>
            <strong class="summary-value">{{ totalJenisBeras }}</strong>
            <span class="summary-note">Varian produk aktif</span>
          </article>

          <article class="summary-card summary-card-warning">
            <span class="summary-label">Stok Menipis + Habis</span>
            <strong class="summary-value">{{ stokMenipisDanHabis }}</strong>
            <span class="summary-note">Stok &le; {{ THRESHOLD_MENIPIS }} kemasan</span>
          </article>

          <article class="summary-card">
            <span class="summary-label">Total Stok Tersedia</span>
            <strong class="summary-value">{{ totalKemasanStok.toLocaleString('id-ID') }}</strong>
            <span class="summary-note">Total kemasan di gudang</span>
          </article>

          <article class="summary-card summary-card-accent">
            <span class="summary-label">Nilai Inventaris</span>
            <strong class="summary-value summary-value-sm">{{ formatRupiah(totalNilaiStok) }}</strong>
            <span class="summary-note">Estimasi total nilai stok</span>
          </article>
        </section>

        <!-- Toolbar Stok -->
        <section class="toolbar">
          <div class="search-box">
            <input
              v-model="stokSearch"
              type="search"
              placeholder="Cari nama beras, kategori, atau kemasan..."
              aria-label="Cari stok beras"
            />
          </div>

          <div class="toolbar-actions">
            <button
              class="btn btn-secondary"
              @click="stokSortOrder = stokSortOrder === 'asc' ? 'desc' : 'asc'"
              type="button"
            >
              Urutkan Nama: {{ stokSortOrder === 'asc' ? 'A → Z' : 'Z → A' }}
            </button>
          </div>
        </section>

        <section v-if="isLoadingBeras" class="state-box">
          <div class="spinner"></div>
          <p>Memuat data stok beras...</p>
        </section>

        <section v-else-if="sortedStokBeras.length === 0" class="state-box">
          <h3>Data Stok Tidak Ditemukan</h3>
          <p>Tidak ada produk beras yang cocok dengan pencarian Anda.</p>
          <button v-if="stokSearch.trim()" class="btn btn-secondary" @click="stokSearch = ''" type="button">
            Reset Pencarian
          </button>
        </section>

        <section v-else class="panel-card">
          <div class="section-header">
            <h3>Daftar Persediaan Beras</h3>
            <span class="result-count">Menampilkan {{ sortedStokBeras.length }} dari {{ totalJenisBeras }} produk</span>
          </div>

          <div class="table-container">
            <table class="inventory-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Nama Beras</th>
                  <th>Kategori</th>
                  <th>Kemasan</th>
                  <th>Harga</th>
                  <th>Stok</th>
                  <th>Status</th>
                  <th>Aksi</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in sortedStokBeras" :key="item.id">
                  <td data-label="ID">#{{ item.id }}</td>
                  <td data-label="Nama Beras" class="cell-name">{{ item.nama }}</td>
                  <td data-label="Kategori"><span class="category-pill">{{ item.kategori }}</span></td>
                  <td data-label="Kemasan">{{ item.kemasan }}</td>
                  <td data-label="Harga">{{ formatRupiah(item.harga) }}</td>
                  <td data-label="Stok" class="cell-stock">{{ item.jumlah_stok }} kemasan</td>
                  <td data-label="Status">
                    <span
                      class="status-badge"
                      :class="{
                        'badge-habis': item.jumlah_stok === 0,
                        'badge-menipis': item.jumlah_stok > 0 && item.jumlah_stok <= THRESHOLD_MENIPIS,
                        'badge-aman': item.jumlah_stok > THRESHOLD_MENIPIS
                      }"
                    >
                      {{ getStockStatus(item.jumlah_stok) }}
                    </span>
                  </td>
                  <td data-label="Aksi" class="cell-actions">
                    <button class="btn btn-sm btn-restock" @click="openRestockModal(item)" type="button">
                      + Stok
                    </button>
                    <button class="btn btn-sm btn-edit" @click="openEditProductModal(item)" type="button">
                      Edit
                    </button>
                    <button class="btn btn-sm btn-danger" @click="handleDeleteProduct(item)" type="button">
                      Hapus
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <!-- Visualisasi Bar CSS: Ringkasan Stok per Kategori -->
        <section v-if="categoryStockSummary.length > 0" class="panel-card">
          <div class="section-header">
            <h3>Ringkasan Stok per Kategori Beras</h3>
            <span class="result-count">Total kemasan per kategori (CSS Bar)</span>
          </div>

          <div class="bar-list">
            <div v-for="cat in categoryStockSummary" :key="cat.kategori" class="bar-item">
              <div class="bar-meta">
                <span class="bar-name">{{ cat.kategori }} ({{ cat.jumlahProduk }} produk)</span>
                <strong class="bar-value">{{ cat.totalStok }} kemasan</strong>
              </div>
              <div class="bar-track">
                <div class="bar-fill" :style="{ width: cat.persenLebar + '%' }"></div>
              </div>
            </div>
          </div>
        </section>
      </template>

      <!-- =========================================================
           HALAMAN 5: MENU HISTORY TRANSAKSI
           ========================================================= -->
      <template v-else-if="activePage === 'history'">
        <div class="page-intro">
          <div>
            <h2>History Transaksi Kasir Aruna</h2>
            <p>Rekaman lengkap seluruh transaksi penjualan beras yang berhasil maupun gagal beserta alasannya.</p>
          </div>
          <button class="btn btn-secondary" @click="fetchHistory" :disabled="isLoadingHistory" type="button">
            {{ isLoadingHistory ? 'Memuat...' : 'Muat Ulang History' }}
          </button>
        </div>

        <!-- 4 Tile Ringkasan History -->
        <section class="summary-grid" aria-label="Ringkasan History Transaksi">
          <article class="summary-card">
            <span class="summary-label">Total Transaksi</span>
            <strong class="summary-value">{{ totalTransaksiCount }}</strong>
            <span class="summary-note">Seluruh percobaan transaksi</span>
          </article>

          <article class="summary-card summary-card-accent">
            <span class="summary-label">Transaksi Berhasil</span>
            <strong class="summary-value">{{ transaksiBerhasilCount }}</strong>
            <span class="summary-note">Stok tersedia &amp; selesai</span>
          </article>

          <article class="summary-card summary-card-danger">
            <span class="summary-label">Transaksi Gagal</span>
            <strong class="summary-value">{{ transaksiGagalCount }}</strong>
            <span class="summary-note">Stok habis / tidak cukup</span>
          </article>

          <article class="summary-card summary-card-warning">
            <span class="summary-label">Total Pendapatan</span>
            <strong class="summary-value summary-value-sm">{{ formatRupiah(totalPendapatan) }}</strong>
            <span class="summary-note">Dari transaksi berhasil</span>
          </article>
        </section>

        <!-- Filter History -->
        <section class="toolbar">
          <div class="search-box">
            <input
              v-model="historySearch"
              type="search"
              placeholder="Cari no. transaksi, nama pelanggan, jenis beras, atau alasan gagal..."
              aria-label="Cari history transaksi"
            />
          </div>

          <div class="filter-tabs" role="group" aria-label="Filter status history">
            <button
              class="btn btn-sm"
              :class="historyStatusFilter === 'SEMUA' ? 'btn-primary' : 'btn-secondary'"
              @click="historyStatusFilter = 'SEMUA'"
              type="button"
            >
              Semua ({{ totalTransaksiCount }})
            </button>
            <button
              class="btn btn-sm"
              :class="historyStatusFilter === 'BERHASIL' ? 'btn-primary' : 'btn-secondary'"
              @click="historyStatusFilter = 'BERHASIL'"
              type="button"
            >
              Berhasil ({{ transaksiBerhasilCount }})
            </button>
            <button
              class="btn btn-sm"
              :class="historyStatusFilter === 'GAGAL' ? 'btn-danger-solid' : 'btn-secondary'"
              @click="historyStatusFilter = 'GAGAL'"
              type="button"
            >
              Gagal ({{ transaksiGagalCount }})
            </button>
          </div>
        </section>

        <section v-if="isLoadingHistory" class="state-box">
          <div class="spinner"></div>
          <p>Memuat riwayat transaksi...</p>
        </section>

        <section v-else-if="filteredHistory.length === 0" class="state-box">
          <h3>Belum Ada History yang Cocok</h3>
          <p>Tidak ditemukan transaksi sesuai filter atau kata kunci pencarian.</p>
          <button
            class="btn btn-secondary"
            @click="historySearch = ''; historyStatusFilter = 'SEMUA'"
            type="button"
          >
            Tampilkan Semua History
          </button>
        </section>

        <section v-else class="history-list">
          <article
            v-for="trx in filteredHistory"
            :key="trx.id"
            class="history-card"
            :class="trx.status === 'BERHASIL' ? 'history-card-success' : 'history-card-failed'"
          >
            <div class="history-card-header">
              <div>
                <div class="history-code-row">
                  <strong class="history-code">{{ trx.kode_transaksi }}</strong>
                  <span
                    class="status-badge"
                    :class="trx.status === 'BERHASIL' ? 'badge-aman' : 'badge-habis'"
                  >
                    {{ trx.status }}
                  </span>
                </div>
                <div class="history-meta">
                  {{ trx.waktu }} • Pelanggan: <strong>{{ trx.nama_pelanggan }}</strong> • {{ trx.metode_pembayaran }}
                </div>
              </div>

              <div class="history-right">
                <strong class="history-total">{{ formatRupiah(trx.total_harga) }}</strong>
                <button class="btn btn-sm btn-secondary" @click="openHistoryDetail(trx)" type="button">
                  Lihat Detail
                </button>
              </div>
            </div>

            <ul class="history-items-list">
              <li v-for="(item, idx) in trx.items" :key="idx">
                <span>{{ item.nama_beras }} ({{ item.kemasan }}) &times; {{ item.jumlah }}</span>
                <span>{{ formatRupiah(item.subtotal) }}</span>
              </li>
            </ul>

            <div v-if="trx.status === 'GAGAL' && trx.alasan_gagal" class="history-fail-reason">
              <strong>Alasan Gagal:</strong> {{ trx.alasan_gagal }}
            </div>
          </article>
        </section>
      </template>
    </main>

    <!-- =========================================================
         MODAL TAMBAH / EDIT PRODUK BERAS
         ========================================================= -->
    <div v-if="showProductModal" class="modal-backdrop" @click.self="closeProductModal">
      <div class="modal-card" role="dialog" aria-modal="true">
        <div class="modal-header">
          <h3>{{ isEditingProduct ? 'Edit Data Beras' : 'Tambah Jenis Beras Baru' }}</h3>
          <button class="btn-close" @click="closeProductModal" type="button" aria-label="Tutup">&times;</button>
        </div>

        <form @submit.prevent="handleSubmitProduct" class="modal-form">
          <div v-if="productFormError" class="form-error">{{ productFormError }}</div>

          <div class="form-group">
            <label for="prodNama">Nama Beras</label>
            <input
              id="prodNama"
              v-model="productForm.nama"
              type="text"
              placeholder="Contoh: Beras Pandan Wangi Super"
              required
            />
          </div>

          <div class="form-row-2">
            <div class="form-group">
              <label for="prodKategori">Kategori</label>
              <input
                id="prodKategori"
                v-model="productForm.kategori"
                type="text"
                placeholder="Premium / Medium / Organik"
                required
              />
            </div>

            <div class="form-group">
              <label for="prodKemasan">Kemasan</label>
              <input
                id="prodKemasan"
                v-model="productForm.kemasan"
                type="text"
                placeholder="Contoh: 5 kg"
                required
              />
            </div>
          </div>

          <div class="form-row-2">
            <div class="form-group">
              <label for="prodHarga">Harga (Rp)</label>
              <input
                id="prodHarga"
                v-model.number="productForm.harga"
                type="number"
                min="1"
                step="500"
                required
              />
            </div>

            <div class="form-group">
              <label for="prodStok">Jumlah Stok (Kemasan)</label>
              <input
                id="prodStok"
                v-model.number="productForm.jumlah_stok"
                type="number"
                min="0"
                step="1"
                required
              />
            </div>
          </div>

          <div class="form-group">
            <label for="prodDesc">Deskripsi Singkat</label>
            <textarea
              id="prodDesc"
              v-model="productForm.deskripsi"
              rows="2"
              placeholder="Tekstur, aroma, atau keunggulan beras..."
            ></textarea>
          </div>

          <div class="modal-footer">
            <button class="btn btn-secondary" type="button" @click="closeProductModal">Batal</button>
            <button class="btn btn-primary" type="submit" :disabled="isSubmittingProduct">
              {{ isSubmittingProduct ? 'Menyimpan...' : isEditingProduct ? 'Simpan Perubahan' : 'Simpan Produk' }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- =========================================================
         MODAL RESTOCK CEPAT
         ========================================================= -->
    <div v-if="showRestockModal && restockTarget" class="modal-backdrop" @click.self="closeRestockModal">
      <div class="modal-card modal-card-sm" role="dialog" aria-modal="true">
        <div class="modal-header">
          <h3>Atur Stok: {{ restockTarget.nama }}</h3>
          <button class="btn-close" @click="closeRestockModal" type="button" aria-label="Tutup">&times;</button>
        </div>

        <form @submit.prevent="handleSubmitRestock" class="modal-form">
          <div v-if="restockError" class="form-error">{{ restockError }}</div>

          <p class="restock-current">
            Stok saat ini: <strong>{{ restockTarget.jumlah_stok }} kemasan</strong> ({{ restockTarget.kemasan }})
          </p>

          <div class="form-group">
            <label for="restockMode">Mode Pembaruan</label>
            <select id="restockMode" v-model="restockMode" class="select-input full-width">
              <option value="tambah">Tambah Stok (Restock masuk)</option>
              <option value="set">Atur Ulang Menjadi Angka Baru (Stock Opname)</option>
            </select>
          </div>

          <div class="form-group">
            <label for="restockQty">
              {{ restockMode === 'tambah' ? 'Jumlah Tambahan (Kemasan)' : 'Jumlah Stok Baru (Kemasan)' }}
            </label>
            <input
              id="restockQty"
              v-model.number="restockAmount"
              type="number"
              min="0"
              step="1"
              required
            />
          </div>

          <div class="quick-pills" v-if="restockMode === 'tambah'">
            <button type="button" class="btn btn-sm btn-secondary" @click="restockAmount = 5">+5</button>
            <button type="button" class="btn btn-sm btn-secondary" @click="restockAmount = 10">+10</button>
            <button type="button" class="btn btn-sm btn-secondary" @click="restockAmount = 25">+25</button>
            <button type="button" class="btn btn-sm btn-secondary" @click="restockAmount = 50">+50</button>
          </div>

          <div class="modal-footer">
            <button class="btn btn-secondary" type="button" @click="closeRestockModal">Batal</button>
            <button class="btn btn-primary" type="submit" :disabled="isSubmittingRestock">
              {{ isSubmittingRestock ? 'Menyimpan...' : 'Perbarui Stok' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>
