-- =============================================================================
-- SCHEMA DATABASE SUPABASE (PostgreSQL)
-- MotoExpert AI — Sistem Pakar Diagnosis Awal Masalah Sepeda Motor
-- Mata Kuliah: ILK3107 - Kecerdasan Buatan (S1 Ilmu Komputer USU)
-- =============================================================================
-- Cara pakai:
-- 1. Buka Dashboard Supabase -> SQL Editor -> New Query
-- 2. Copy-paste seluruh isi file ini lalu klik RUN
-- 3. Setelah sukses, lanjut jalankan file `supabase/seed.sql`
-- =============================================================================

-- 1. Tabel Data Kendaraan (Model Sepeda Motor)
CREATE TABLE IF NOT EXISTS public.model_motor (
  id TEXT PRIMARY KEY,
  nama TEXT NOT NULL,
  merek TEXT NOT NULL,
  tipe_transmisi TEXT NOT NULL CHECK (tipe_transmisi IN ('matic_cvt', 'bebek_manual', 'sport_manual')),
  sistem_pendingin TEXT NOT NULL CHECK (sistem_pendingin IN ('udara', 'radiator')),
  fitur JSONB NOT NULL DEFAULT '[]'::jsonb,
  referensi_buku_1 TEXT NOT NULL DEFAULT '',
  referensi_buku_2 TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Tabel Kategori Keluhan
CREATE TABLE IF NOT EXISTS public.kategori_keluhan (
  id TEXT PRIMARY KEY,
  nama TEXT NOT NULL,
  syarat_fitur JSONB NOT NULL DEFAULT '[]'::jsonb
);

-- 3. Tabel Gejala
CREATE TABLE IF NOT EXISTS public.gejala (
  id TEXT PRIMARY KEY,
  kategori TEXT NOT NULL REFERENCES public.kategori_keluhan(id) ON DELETE CASCADE,
  pertanyaan TEXT NOT NULL,
  syarat_fitur JSONB NOT NULL DEFAULT '[]'::jsonb
);

-- 4. Tabel Fakta Antara (Level 1)
CREATE TABLE IF NOT EXISTS public.fakta_antara (
  id TEXT PRIMARY KEY,
  deskripsi TEXT NOT NULL
);

-- 5. Tabel Aturan Inferensi (IF - THEN)
CREATE TABLE IF NOT EXISTS public.aturan (
  id TEXT PRIMARY KEY,
  level INTEGER NOT NULL,
  kondisi JSONB NOT NULL,
  kesimpulan TEXT NOT NULL,
  tipe_kesimpulan TEXT NOT NULL CHECK (tipe_kesimpulan IN ('fakta_antara', 'diagnosis')),
  deskripsi TEXT NOT NULL
);

-- 6. Tabel Diagnosis Akhir
CREATE TABLE IF NOT EXISTS public.diagnosis (
  id TEXT PRIMARY KEY,
  nama TEXT NOT NULL,
  tingkat_urgensi TEXT NOT NULL,
  saran_bengkel TEXT NOT NULL,
  dugaan_penyebab TEXT NOT NULL,
  langkah_pengecekan_awal JSONB NOT NULL DEFAULT '[]'::jsonb,
  referensi_manual TEXT NOT NULL DEFAULT ''
);

-- 7. Tabel Kasus Uji (Evaluasi Sistem vs Mekanik)
CREATE TABLE IF NOT EXISTS public.kasus_uji (
  id TEXT PRIMARY KEY,
  judul TEXT NOT NULL,
  tipe_kasus TEXT NOT NULL,
  model_id TEXT NOT NULL REFERENCES public.model_motor(id) ON DELETE RESTRICT,
  gejala_ya JSONB NOT NULL DEFAULT '[]'::jsonb,
  penilaian_mekanik JSONB NOT NULL DEFAULT '[]'::jsonb,
  catatan_mekanik TEXT NOT NULL DEFAULT ''
);

-- 8. Tabel Riwayat Diagnosis Pengguna (Log Real-Time)
CREATE TABLE IF NOT EXISTS public.riwayat_diagnosis (
  id BIGSERIAL PRIMARY KEY,
  model_id TEXT NOT NULL,
  model_nama TEXT NOT NULL,
  gejala_ya JSONB NOT NULL DEFAULT '[]'::jsonb,
  hasil_diagnosis JSONB NOT NULL DEFAULT '[]'::jsonb,
  waktu_ms DOUBLE PRECISION NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =============================================================================
-- ROW LEVEL SECURITY (RLS) & POLICIES
-- =============================================================================
ALTER TABLE public.model_motor ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.kategori_keluhan ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.gejala ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.fakta_antara ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.aturan ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.diagnosis ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.kasus_uji ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.riwayat_diagnosis ENABLE ROW LEVEL SECURITY;

-- Hapus policy lama jika re-run
DROP POLICY IF EXISTS "public_read_model_motor" ON public.model_motor;
DROP POLICY IF EXISTS "public_write_model_motor" ON public.model_motor;
DROP POLICY IF EXISTS "public_read_kategori" ON public.kategori_keluhan;
DROP POLICY IF EXISTS "public_read_gejala" ON public.gejala;
DROP POLICY IF EXISTS "public_read_fakta_antara" ON public.fakta_antara;
DROP POLICY IF EXISTS "public_read_aturan" ON public.aturan;
DROP POLICY IF EXISTS "public_read_diagnosis" ON public.diagnosis;
DROP POLICY IF EXISTS "public_read_kasus_uji" ON public.kasus_uji;
DROP POLICY IF EXISTS "public_read_riwayat" ON public.riwayat_diagnosis;
DROP POLICY IF EXISTS "public_insert_riwayat" ON public.riwayat_diagnosis;

-- Policy baca publik (anon key) untuk seluruh basis pengetahuan
CREATE POLICY "public_read_model_motor" ON public.model_motor FOR SELECT USING (true);
CREATE POLICY "public_read_kategori" ON public.kategori_keluhan FOR SELECT USING (true);
CREATE POLICY "public_read_gejala" ON public.gejala FOR SELECT USING (true);
CREATE POLICY "public_read_fakta_antara" ON public.fakta_antara FOR SELECT USING (true);
CREATE POLICY "public_read_aturan" ON public.aturan FOR SELECT USING (true);
CREATE POLICY "public_read_diagnosis" ON public.diagnosis FOR SELECT USING (true);
CREATE POLICY "public_read_kasus_uji" ON public.kasus_uji FOR SELECT USING (true);

-- Policy CRUD data kendaraan & log riwayat (memudahkan demo tugas kuliah dengan anon key;
-- untuk produksi ketat, hapus policy write ini dan gunakan SUPABASE_SERVICE_ROLE_KEY di server)
CREATE POLICY "public_write_model_motor" ON public.model_motor FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "public_read_riwayat" ON public.riwayat_diagnosis FOR SELECT USING (true);
CREATE POLICY "public_insert_riwayat" ON public.riwayat_diagnosis FOR INSERT WITH CHECK (true);
