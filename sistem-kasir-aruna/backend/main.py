from contextlib import asynccontextmanager
from datetime import datetime
import json
from pathlib import Path
from typing import List, Literal, Optional

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, StrictInt, field_validator


# ---------------------------------------------------------
# Skema Pydantic: Produk Beras
# ---------------------------------------------------------
class BerasBase(BaseModel):
    nama: str = Field(..., min_length=1, max_length=120, description="Nama jenis beras", examples=["Beras Pandan Wangi Cianjur"])
    kategori: str = Field(..., min_length=1, max_length=60, description="Kategori beras (Premium, Medium, Organik, dll)", examples=["Premium"])
    kemasan: str = Field(..., min_length=1, max_length=40, description="Ukuran kemasan (mis. 5 kg, 25 kg)", examples=["5 kg"])
    harga: StrictInt = Field(..., gt=0, description="Harga per kemasan dalam Rupiah (integer > 0)", examples=[82000])
    jumlah_stok: StrictInt = Field(..., ge=0, description="Jumlah stok tersedia (integer >= 0)", examples=[20])
    deskripsi: str = Field("", max_length=250, description="Deskripsi singkat karakteristik beras")

    @field_validator("nama", "kategori", "kemasan")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field teks wajib diisi dan tidak boleh hanya spasi.")
        return cleaned

    @field_validator("deskripsi")
    @classmethod
    def clean_deskripsi(cls, value: str) -> str:
        return value.strip()


class BerasCreate(BerasBase):
    """Payload untuk menambah jenis beras baru."""
    pass


class BerasUpdate(BaseModel):
    """Payload untuk mengedit data beras (penuh maupun parsial)."""
    nama: Optional[str] = Field(None, min_length=1, max_length=120)
    kategori: Optional[str] = Field(None, min_length=1, max_length=60)
    kemasan: Optional[str] = Field(None, min_length=1, max_length=40)
    harga: Optional[StrictInt] = Field(None, gt=0)
    jumlah_stok: Optional[StrictInt] = Field(None, ge=0)
    deskripsi: Optional[str] = Field(None, max_length=250)

    @field_validator("nama", "kategori", "kemasan")
    @classmethod
    def must_not_be_blank_optional(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field teks tidak boleh kosong.")
        return cleaned


class StokAdjustPayload(BaseModel):
    """Payload untuk restock / penyesuaian stok cepat."""
    mode: Literal["tambah", "set"] = Field("tambah", description="'tambah' untuk menambah stok, 'set' untuk menetapkan stok baru")
    jumlah: StrictInt = Field(..., ge=0, description="Nilai penambahan atau stok baru (integer >= 0)")


class BerasResponse(BerasBase):
    id: int = Field(..., description="ID unik produk beras")


class DeleteResponse(BaseModel):
    message: str
    deleted_id: int


# ---------------------------------------------------------
# Skema Pydantic: Transaksi Kasir & History
# ---------------------------------------------------------
class OrderItemRequest(BaseModel):
    beras_id: StrictInt = Field(..., gt=0, description="ID produk beras yang dipesan")
    jumlah: StrictInt = Field(..., ge=1, description="Jumlah kemasan yang dibeli (minimal 1)")


class TransaksiCreate(BaseModel):
    nama_pelanggan: str = Field("Pelanggan Umum", max_length=100, description="Nama pembeli/pelanggan")
    metode_pembayaran: Literal["Tunai", "QRIS", "Transfer Bank"] = Field("Tunai", description="Metode pembayaran")
    items: List[OrderItemRequest] = Field(..., min_length=1, description="Daftar item beras yang dipesan")

    @field_validator("nama_pelanggan")
    @classmethod
    def default_pelanggan(cls, value: str) -> str:
        cleaned = value.strip()
        return cleaned if cleaned else "Pelanggan Umum"


class TransaksiItemDetail(BaseModel):
    beras_id: int
    nama_beras: str
    kemasan: str
    harga_satuan: int
    jumlah: int
    subtotal: int


class TransaksiResponse(BaseModel):
    id: int
    kode_transaksi: str
    waktu: str
    nama_pelanggan: str
    metode_pembayaran: str
    status: Literal["BERHASIL", "GAGAL"]
    alasan_gagal: Optional[str] = None
    detail_alasan: List[str] = Field(default_factory=list)
    total_item: int
    total_harga: int
    items: List[TransaksiItemDetail]


# ---------------------------------------------------------
# Penyimpanan In-Memory & Seed JSON
# ---------------------------------------------------------
BASE_PATH = Path(__file__).parent
SEED_BERAS_FILE = BASE_PATH / "seed_beras.json"
SEED_HISTORY_FILE = BASE_PATH / "seed_history.json"

beras_db: List[dict] = []
history_db: List[dict] = []


def load_seed_data() -> None:
    global beras_db, history_db

    if SEED_BERAS_FILE.exists():
        with SEED_BERAS_FILE.open("r", encoding="utf-8") as f:
            raw_beras = json.load(f)
        beras_db = [BerasResponse(**item).model_dump() for item in raw_beras]
    else:
        beras_db = []

    if SEED_HISTORY_FILE.exists():
        with SEED_HISTORY_FILE.open("r", encoding="utf-8") as f:
            raw_history = json.load(f)
        history_db = [TransaksiResponse(**item).model_dump() for item in raw_history]
    else:
        history_db = []


def get_next_beras_id() -> int:
    return (max(item["id"] for item in beras_db) + 1) if beras_db else 1


def get_next_transaksi_id() -> int:
    return (max(item["id"] for item in history_db) + 1) if history_db else 1


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_seed_data()
    yield


# ---------------------------------------------------------
# Aplikasi FastAPI & CORS
# ---------------------------------------------------------
app = FastAPI(
    title="API Sistem Kasir Aruna (Penjualan Beras)",
    description=(
        "REST API FastAPI untuk Sistem Kasir Aruna yang melayani pemesanan berbagai jenis beras, "
        "validasi ketersediaan stok (transaksi Berhasil/Gagal beserta alasan gagal), "
        "pengelolaan stok beras, serta pencatatan history transaksi."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173"
        "https://kasir-aruna-uts-in-6vqutwul0-cent11.vercel.app/",
        "*",
    ]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------
# Health Check
# ---------------------------------------------------------
@app.get("/", tags=["Health Check"], summary="Cek status API Kasir Aruna")
def read_root():
    return {
        "status": "ok",
        "app": "Sistem Kasir Aruna — Toko Beras",
        "total_produk_beras": len(beras_db),
        "total_history_transaksi": len(history_db),
    }


# ---------------------------------------------------------
# Endpoints Kelola Stok Beras (/api/beras)
# ---------------------------------------------------------
@app.get(
    "/api/beras",
    response_model=List[BerasResponse],
    tags=["Kelola Stok Beras"],
    summary="Ambil semua daftar jenis beras",
)
def get_all_beras():
    return beras_db


@app.get(
    "/api/beras/{beras_id}",
    response_model=BerasResponse,
    tags=["Kelola Stok Beras"],
    summary="Ambil detail satu jenis beras berdasarkan ID",
    responses={404: {"description": "Beras tidak ditemukan"}},
)
def get_beras_by_id(beras_id: int):
    for item in beras_db:
        if item["id"] == beras_id:
            return item
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Produk beras dengan ID {beras_id} tidak ditemukan.",
    )


@app.post(
    "/api/beras",
    response_model=BerasResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Kelola Stok Beras"],
    summary="Tambah jenis beras baru ke stok",
)
def create_beras(payload: BerasCreate):
    new_item = {"id": get_next_beras_id(), **payload.model_dump()}
    beras_db.append(new_item)
    return new_item


@app.put(
    "/api/beras/{beras_id}",
    response_model=BerasResponse,
    tags=["Kelola Stok Beras"],
    summary="Perbarui data atau stok beras",
    responses={404: {"description": "Beras tidak ditemukan"}},
)
def update_beras(beras_id: int, payload: BerasUpdate):
    for index, item in enumerate(beras_db):
        if item["id"] == beras_id:
            updated_fields = payload.model_dump(exclude_unset=True)
            updated_item = {**item, **updated_fields}
            beras_db[index] = updated_item
            return updated_item
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Produk beras dengan ID {beras_id} tidak ditemukan.",
    )


@app.patch(
    "/api/beras/{beras_id}/stok",
    response_model=BerasResponse,
    tags=["Kelola Stok Beras"],
    summary="Restock cepat atau atur ulang stok beras",
    responses={404: {"description": "Beras tidak ditemukan"}},
)
def adjust_stok_beras(beras_id: int, payload: StokAdjustPayload):
    for index, item in enumerate(beras_db):
        if item["id"] == beras_id:
            new_stok = item["jumlah_stok"] + payload.jumlah if payload.mode == "tambah" else payload.jumlah
            beras_db[index] = {**item, "jumlah_stok": new_stok}
            return beras_db[index]
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Produk beras dengan ID {beras_id} tidak ditemukan.",
    )


@app.delete(
    "/api/beras/{beras_id}",
    response_model=DeleteResponse,
    tags=["Kelola Stok Beras"],
    summary="Hapus jenis beras dari inventaris",
    responses={404: {"description": "Beras tidak ditemukan"}},
)
def delete_beras(beras_id: int):
    for index, item in enumerate(beras_db):
        if item["id"] == beras_id:
            beras_db.pop(index)
            return {"message": f"Produk '{item['nama']}' berhasil dihapus.", "deleted_id": beras_id}
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Produk beras dengan ID {beras_id} tidak ditemukan.",
    )


# ---------------------------------------------------------
# Endpoints Transaksi Kasir & History (/api/transaksi)
# ---------------------------------------------------------
@app.post(
    "/api/transaksi",
    response_model=TransaksiResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Kasir & Transaksi"],
    summary="Proses pesanan beras (validasi stok otomatis)",
    description=(
        "Memvalidasi ketersediaan stok seluruh item beras yang dipesan secara atomik. "
        "Jika stok mencukupi, stok otomatis dikurangi dan status transaksi menjadi BERHASIL. "
        "Jika stok habis atau tidak cukup, stok tidak berubah dan transaksi tetap dicatat ke history "
        "dengan status GAGAL beserta detail alasan kegagalannya."
    ),
)
def create_transaksi(payload: TransaksiCreate):
    # Gabungkan item dengan beras_id yang sama agar validasi stok akurat
    aggregated_qty = {}
    for req_item in payload.items:
        aggregated_qty[req_item.beras_id] = aggregated_qty.get(req_item.beras_id, 0) + req_item.jumlah

    beras_lookup = {b["id"]: b for b in beras_db}
    detail_items: List[dict] = []
    alasan_list: List[str] = []
    total_harga = 0
    total_item = 0

    for beras_id, qty_diminta in aggregated_qty.items():
        produk = beras_lookup.get(beras_id)
        if produk is None:
            alasan_list.append(f"Produk beras dengan ID #{beras_id} tidak ditemukan di katalog.")
            detail_items.append({
                "beras_id": beras_id,
                "nama_beras": f"Produk Tidak Dikenal (#{beras_id})",
                "kemasan": "-",
                "harga_satuan": 0,
                "jumlah": qty_diminta,
                "subtotal": 0,
            })
            total_item += qty_diminta
            continue

        subtotal = produk["harga"] * qty_diminta
        total_harga += subtotal
        total_item += qty_diminta

        detail_items.append({
            "beras_id": produk["id"],
            "nama_beras": produk["nama"],
            "kemasan": produk["kemasan"],
            "harga_satuan": produk["harga"],
            "jumlah": qty_diminta,
            "subtotal": subtotal,
        })

        stok_tersedia = produk["jumlah_stok"]
        if stok_tersedia == 0:
            alasan_list.append(
                f"Stok '{produk['nama']} ({produk['kemasan']})' sedang HABIS (tersedia 0 kemasan)."
            )
        elif qty_diminta > stok_tersedia:
            alasan_list.append(
                f"Stok '{produk['nama']} ({produk['kemasan']})' tidak mencukupi: "
                f"diminta {qty_diminta} kemasan, tersedia hanya {stok_tersedia} kemasan."
            )

    trx_id = get_next_transaksi_id()
    now = datetime.now()
    kode_transaksi = f"TRX-ARN-{now.strftime('%Y%m%d')}-{trx_id:03d}"
    waktu_str = now.strftime("%Y-%m-%d %H:%M:%S")

    if alasan_list:
        # Transaksi GAGAL: stok tidak dikurangi, tetap catat di history
        transaksi_record = {
            "id": trx_id,
            "kode_transaksi": kode_transaksi,
            "waktu": waktu_str,
            "nama_pelanggan": payload.nama_pelanggan,
            "metode_pembayaran": payload.metode_pembayaran,
            "status": "GAGAL",
            "alasan_gagal": " | ".join(alasan_list),
            "detail_alasan": alasan_list,
            "total_item": total_item,
            "total_harga": total_harga,
            "items": detail_items,
        }
        history_db.append(transaksi_record)
        return transaksi_record

    # Transaksi BERHASIL: kurangi stok seluruh item secara atomik
    for beras_id, qty_diminta in aggregated_qty.items():
        beras_lookup[beras_id]["jumlah_stok"] -= qty_diminta

    transaksi_record = {
        "id": trx_id,
        "kode_transaksi": kode_transaksi,
        "waktu": waktu_str,
        "nama_pelanggan": payload.nama_pelanggan,
        "metode_pembayaran": payload.metode_pembayaran,
        "status": "BERHASIL",
        "alasan_gagal": None,
        "detail_alasan": [],
        "total_item": total_item,
        "total_harga": total_harga,
        "items": detail_items,
    }
    history_db.append(transaksi_record)
    return transaksi_record


@app.get(
    "/api/transaksi",
    response_model=List[TransaksiResponse],
    tags=["Kasir & Transaksi"],
    summary="Ambil seluruh riwayat (history) transaksi",
    description="Mengembalikan daftar transaksi terbaru di urutan paling atas. Dapat difilter berdasarkan status BERHASIL atau GAGAL.",
)
def get_all_transaksi(
    status_filter: Optional[Literal["BERHASIL", "GAGAL"]] = Query(None, alias="status", description="Filter status transaksi")
):
    data = list(reversed(history_db))
    if status_filter:
        return [trx for trx in data if trx["status"] == status_filter]
    return data


@app.get(
    "/api/transaksi/{transaksi_id}",
    response_model=TransaksiResponse,
    tags=["Kasir & Transaksi"],
    summary="Ambil detail satu transaksi berdasarkan ID",
    responses={404: {"description": "Transaksi tidak ditemukan"}},
)
def get_transaksi_by_id(transaksi_id: int):
    for trx in history_db:
        if trx["id"] == transaksi_id:
            return trx
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Transaksi dengan ID {transaksi_id} tidak ditemukan.",
    )
