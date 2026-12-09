"""
Klien Ringan Supabase (PostgREST) tanpa Dependensi Eksternal
============================================================
Menggunakan `urllib.request` + `concurrent.futures` bawaan Python:
- Query paralel ke 6 tabel Supabase + cache TTL 60 detik (hemat request & cepat di Vercel).
- Fallback otomatis ke JSON lokal jika Supabase belum dikonfigurasi.
- Proteksi data bawaan M01-M08 & dukungan opsional `ADMIN_PIN`.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .sistem_pakar_motor import (
    DEFAULT_KB_PATH,
    DEFAULT_TEST_PATH,
    BasisPengetahuan,
)


PROTECTED_MODEL_IDS = frozenset({"M01", "M02", "M03", "M04", "M05", "M06", "M07", "M08"})
CACHE_TTL_SECONDS = 60.0

# Cache tingkat proses (hangat di Vercel serverless instance & dev server lokal)
_KB_CACHE: dict[str, Any] = {"ts": 0.0, "result": None}
_TEST_CACHE: dict[str, Any] = {"ts": 0.0, "result": None}


def invalidate_cache() -> None:
    """Menghapus cache agar perubahan CRUD langsung terbaca."""
    _KB_CACHE["ts"] = 0.0
    _KB_CACHE["result"] = None
    _TEST_CACHE["ts"] = 0.0
    _TEST_CACHE["result"] = None


def muat_dotenv_lokal() -> None:
    """Memuat file .env lokal jika ada (tanpa perlu python-dotenv)."""
    root = Path(__file__).resolve().parent.parent.parent
    env_file = root / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


class SupabaseRepository:
    """Repositori data Sistem Pakar dengan Supabase PostgREST + cache + fallback JSON."""

    def __init__(self) -> None:
        muat_dotenv_lokal()
        self.url = os.environ.get("SUPABASE_URL", "").rstrip("/")
        self.anon_key = os.environ.get("SUPABASE_ANON_KEY", "").strip()
        self.service_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        self.admin_pin = os.environ.get("ADMIN_PIN", "").strip()
        self._local_kb_cache: dict[str, Any] | None = None

    @property
    def is_configured(self) -> bool:
        return bool(self.url and (self.anon_key or self.service_key))

    @property
    def admin_pin_required(self) -> bool:
        return bool(self.admin_pin)

    def cek_admin_pin(self, pin_diberikan: str | None) -> bool:
        """Memverifikasi PIN admin jika variabel env ADMIN_PIN diaktifkan."""
        if not self.admin_pin:
            return True
        return (pin_diberikan or "").strip() == self.admin_pin

    def _headers(self, use_service: bool = False, prefer: str | None = None) -> dict[str, str]:
        api_key = (self.service_key if (use_service and self.service_key) else self.anon_key) or self.service_key
        headers = {
            "apikey": api_key,
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def _request(
        self,
        method: str,
        table: str,
        params: dict[str, str] | None = None,
        payload: Any = None,
        use_service: bool = False,
        prefer: str | None = None,
        timeout: float = 10.0,
    ) -> Any:
        if not self.is_configured:
            raise RuntimeError("Supabase belum dikonfigurasi.")

        query = f"?{urllib.parse.urlencode(params)}" if params else ""
        endpoint = f"{self.url}/rest/v1/{table}{query}"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None

        req = urllib.request.Request(
            endpoint,
            data=data,
            headers=self._headers(use_service=use_service, prefer=prefer),
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw.strip() else []
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Supabase HTTP {exc.code}: {err_body}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Gagal terhubung ke Supabase: {exc.reason}") from exc

    def _baca_json_lokal(self) -> dict[str, Any]:
        if self._local_kb_cache is None:
            with DEFAULT_KB_PATH.open("r", encoding="utf-8") as f:
                self._local_kb_cache = json.load(f)
        return self._local_kb_cache

    def muat_basis_pengetahuan(self, force_refresh: bool = False) -> tuple[BasisPengetahuan, str, str | None]:
        """
        Memuat seluruh basis pengetahuan dengan cache TTL 60 detik dan fetch paralel.
        Return: (BasisPengetahuan, sumber_data ['supabase' | 'local_json'], pesan_peringatan)
        """
        now = time.monotonic()
        if (
            not force_refresh
            and _KB_CACHE["result"] is not None
            and (now - _KB_CACHE["ts"]) < CACHE_TTL_SECONDS
        ):
            return _KB_CACHE["result"]

        local_data = self._baca_json_lokal()

        if not self.is_configured:
            res = (
                BasisPengetahuan(data=local_data),
                "local_json",
                "Variabel SUPABASE_URL / SUPABASE_ANON_KEY belum diatur. Menggunakan data JSON lokal.",
            )
            _KB_CACHE["ts"] = now
            _KB_CACHE["result"] = res
            return res

        try:
            tables = [
                "model_motor",
                "kategori_keluhan",
                "gejala",
                "fakta_antara",
                "aturan",
                "diagnosis",
            ]
            with ThreadPoolExecutor(max_workers=6) as pool:
                futures = {
                    t: pool.submit(self._request, "GET", t, {"select": "*", "order": "id.asc"})
                    for t in tables
                }
                fetched = {t: fut.result() for t, fut in futures.items()}

            models = fetched["model_motor"]
            aturan = fetched["aturan"]
            if not models or not aturan:
                res = (
                    BasisPengetahuan(data=local_data),
                    "local_json",
                    "Tabel Supabase masih kosong. Jalankan supabase/seed.sql terlebih dahulu.",
                )
                _KB_CACHE["ts"] = now
                _KB_CACHE["result"] = res
                return res

            fakta_antara = {r["id"]: r["deskripsi"] for r in fetched["fakta_antara"]}
            diagnosis = {
                r["id"]: {
                    "nama": r["nama"],
                    "tingkat_urgensi": r["tingkat_urgensi"],
                    "saran_bengkel": r["saran_bengkel"],
                    "dugaan_penyebab": r["dugaan_penyebab"],
                    "langkah_pengecekan_awal": r.get("langkah_pengecekan_awal", []),
                    "referensi_manual": r.get("referensi_manual", ""),
                }
                for r in fetched["diagnosis"]
            }

            combined = {
                "metadata": local_data.get("metadata", {}),
                "model_motor": models,
                "kategori_keluhan": fetched["kategori_keluhan"],
                "gejala": fetched["gejala"],
                "fakta_antara": fakta_antara,
                "aturan": aturan,
                "diagnosis": diagnosis,
            }
            res = (BasisPengetahuan(data=combined), "supabase", None)
            _KB_CACHE["ts"] = now
            _KB_CACHE["result"] = res
            return res
        except Exception as exc:
            res = (
                BasisPengetahuan(data=local_data),
                "local_json",
                f"Fallback ke JSON lokal karena Supabase gagal diakses: {exc}",
            )
            return res

    def muat_kasus_uji(self, force_refresh: bool = False) -> tuple[list[dict[str, Any]], str]:
        """Memuat daftar kasus uji dari Supabase (ber-cache) atau fallback JSON lokal."""
        now = time.monotonic()
        if (
            not force_refresh
            and _TEST_CACHE["result"] is not None
            and (now - _TEST_CACHE["ts"]) < CACHE_TTL_SECONDS
        ):
            return _TEST_CACHE["result"]

        if self.is_configured:
            try:
                rows = self._request("GET", "kasus_uji", {"select": "*", "order": "id.asc"})
                if rows:
                    res = (rows, "supabase")
                    _TEST_CACHE["ts"] = now
                    _TEST_CACHE["result"] = res
                    return res
            except Exception:
                pass
        with DEFAULT_TEST_PATH.open("r", encoding="utf-8") as f:
            res = (json.load(f).get("kasus_uji", []), "local_json")
            _TEST_CACHE["ts"] = now
            _TEST_CACHE["result"] = res
            return res

    # ---- CRUD DATA KENDARAAN (model_motor) ----

    def tambah_model_motor(self, data_model: dict[str, Any]) -> dict[str, Any]:
        if not self.is_configured:
            raise RuntimeError(
                "Supabase belum dikonfigurasi. Atur SUPABASE_URL dan SUPABASE_ANON_KEY di .env / Vercel untuk menambah data kendaraan."
            )
        rows = self._request(
            "POST",
            "model_motor",
            payload=data_model,
            use_service=True,
            prefer="return=representation",
        )
        invalidate_cache()
        return rows[0] if isinstance(rows, list) and rows else data_model

    def ubah_model_motor(self, model_id: str, data_update: dict[str, Any]) -> dict[str, Any]:
        if not self.is_configured:
            raise RuntimeError("Supabase belum dikonfigurasi.")
        rows = self._request(
            "PATCH",
            "model_motor",
            params={"id": f"eq.{model_id}"},
            payload=data_update,
            use_service=True,
            prefer="return=representation",
        )
        invalidate_cache()
        return rows[0] if isinstance(rows, list) and rows else data_update

    def hapus_model_motor(self, model_id: str) -> None:
        if model_id.upper() in PROTECTED_MODEL_IDS:
            raise PermissionError(
                f"Model bawaan {model_id.upper()} (M01-M08) dikunci karena menjadi acuan kasus uji evaluasi."
            )
        if not self.is_configured:
            raise RuntimeError("Supabase belum dikonfigurasi.")
        self._request(
            "DELETE",
            "model_motor",
            params={"id": f"eq.{model_id}"},
            use_service=True,
        )
        invalidate_cache()

    # ---- RIWAYAT DIAGNOSIS (riwayat_diagnosis) ----

    def simpan_riwayat(
        self,
        model_id: str,
        model_nama: str,
        gejala_ya: list[str],
        hasil_diagnosis: list[str],
        waktu_ms: float,
    ) -> bool:
        if not self.is_configured or not gejala_ya:
            return False
        try:
            self._request(
                "POST",
                "riwayat_diagnosis",
                payload={
                    "model_id": model_id,
                    "model_nama": model_nama,
                    "gejala_ya": gejala_ya,
                    "hasil_diagnosis": hasil_diagnosis,
                    "waktu_ms": waktu_ms,
                },
                use_service=True,
                prefer="return=minimal",
            )
            return True
        except Exception:
            return False

    def ambil_riwayat(self, limit: int = 25) -> tuple[list[dict[str, Any]], str]:
        if not self.is_configured:
            return [], "local_json"
        try:
            rows = self._request(
                "GET",
                "riwayat_diagnosis",
                {"select": "*", "order": "created_at.desc", "limit": str(limit)},
            )
            return rows, "supabase"
        except Exception:
            return [], "local_json"
