"""
Vercel Python Serverless Function Entrypoint
============================================
Menangani seluruh endpoint REST API `/api/*` untuk MotoExpert AI:
- GET  /api/health
- GET  /api/info
- GET  /api/gejala?model_id=M01
- GET  /api/models
- POST /api/admin/login     (verifikasi PIN admin)
- POST /api/models          (mendukung header X-Admin-Pin jika ADMIN_PIN diatur)
- PUT  /api/models?id=M09   (mendukung header X-Admin-Pin jika ADMIN_PIN diatur)
- DELETE /api/models?id=M09 (M01-M08 dikunci; mendukung header X-Admin-Pin)
- POST /api/diagnosa        (validasi model_id; tidak menyimpan riwayat kosong)
- POST /api/backward        (sinkron dengan fitur model_id terpilih)
- GET  /api/evaluasi        (khusus admin jika ADMIN_PIN diatur)
- GET  /api/riwayat
"""

from __future__ import annotations

import json
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

API_DIR = Path(__file__).resolve().parent
ROOT_DIR = API_DIR.parent
for p in (str(ROOT_DIR), str(API_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from api._lib.sistem_pakar_motor import MesinInferensi  # noqa: E402
from api._lib.supabase_client import (  # noqa: E402
    PROTECTED_MODEL_IDS,
    SupabaseRepository,
)


def _validasi_model_payload(payload: dict[str, Any], is_create: bool = True) -> dict[str, Any]:
    """Memvalidasi dan menormalkan payload CRUD model_motor (termasuk sinkron fitur radiator)."""
    model_id = str(payload.get("id", "")).strip().upper()
    nama = str(payload.get("nama", "")).strip()
    merek = str(payload.get("merek", "")).strip()
    tipe_transmisi = str(payload.get("tipe_transmisi", "matic_cvt")).strip()
    sistem_pendingin = str(payload.get("sistem_pendingin", "udara")).strip()
    fitur_raw = payload.get("fitur", [])
    if isinstance(fitur_raw, str):
        fitur = [x.strip() for x in fitur_raw.split(",") if x.strip()]
    elif isinstance(fitur_raw, list):
        fitur = [str(x).strip() for x in fitur_raw if str(x).strip()]
    else:
        fitur = []

    # Sinkronkan sistem_pendingin <-> fitur 'radiator'
    if sistem_pendingin == "radiator" and "radiator" not in fitur:
        fitur.append("radiator")
    elif sistem_pendingin == "udara" and "radiator" in fitur:
        fitur = [f for f in fitur if f != "radiator"]

    ref1 = str(payload.get("referensi_buku_1", "")).strip()
    ref2 = str(payload.get("referensi_buku_2", "")).strip()

    if is_create and not model_id:
        raise ValueError("ID model (misal: M09) wajib diisi.")
    if not nama or not merek:
        raise ValueError("Nama model dan merek wajib diisi.")
    if tipe_transmisi not in {"matic_cvt", "bebek_manual", "sport_manual"}:
        raise ValueError("Tipe transmisi tidak valid.")
    if sistem_pendingin not in {"udara", "radiator"}:
        raise ValueError("Sistem pendingin tidak valid.")

    record: dict[str, Any] = {
        "nama": nama,
        "merek": merek,
        "tipe_transmisi": tipe_transmisi,
        "sistem_pendingin": sistem_pendingin,
        "fitur": fitur,
        "referensi_buku_1": ref1 or f"Buku Pedoman Pemilik {nama}",
        "referensi_buku_2": ref2 or f"Buku Pedoman Reparasi {nama}",
    }
    if is_create:
        record["id"] = model_id
    return record


class handler(BaseHTTPRequestHandler):
    """Vercel Serverless HTTP Handler."""

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _kirim_json(self, payload: dict[str, Any] | list[Any], status: int = 200) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Admin-Pin")
        self.end_headers()
        self.wfile.write(raw)

    def _baca_json(self) -> dict[str, Any]:
        panjang = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(panjang) if panjang > 0 else b"{}"
        return json.loads(body.decode("utf-8"))

    def _cek_pin(self, repo: SupabaseRepository) -> bool:
        pin = self.headers.get("X-Admin-Pin", "")
        if not repo.cek_admin_pin(pin):
            self._kirim_json(
                {"error": "PIN admin tidak valid atau belum diisi. Masukkan PIN admin yang sesuai."},
                401,
            )
            return False
        return True

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Admin-Pin")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")
        repo = SupabaseRepository()

        if path == "/api/health":
            kb, source, warning = repo.muat_basis_pengetahuan()
            self._kirim_json(
                {
                    "status": "ok",
                    "data_source": source,
                    "supabase_configured": repo.is_configured,
                    "admin_pin_required": repo.admin_pin_required,
                    "model_count": len(kb.model_motor),
                    "warning": warning,
                }
            )
            return

        if path == "/api/info":
            kb, source, warning = repo.muat_basis_pengetahuan()
            gejala_map = {
                g_id: g["pertanyaan"].rstrip("?") for g_id, g in kb.gejala.items()
            }
            self._kirim_json(
                {
                    "metadata": kb.metadata,
                    "models": kb.data["model_motor"],
                    "rules": kb.aturan,
                    "diagnoses": kb.diagnosis,
                    "gejala_map": gejala_map,
                    "fakta_antara": kb.fakta_antara,
                    "gejala_count": len(kb.gejala),
                    "fakta_antara_count": len(kb.fakta_antara),
                    "protected_model_ids": sorted(PROTECTED_MODEL_IDS),
                    "admin_pin_required": repo.admin_pin_required,
                    "data_source": source,
                    "warning": warning,
                }
            )
            return

        if path == "/api/models":
            kb, source, warning = repo.muat_basis_pengetahuan()
            self._kirim_json(
                {
                    "models": kb.data["model_motor"],
                    "protected_model_ids": sorted(PROTECTED_MODEL_IDS),
                    "data_source": source,
                    "warning": warning,
                }
            )
            return

        if path == "/api/gejala":
            kb, source, _ = repo.muat_basis_pengetahuan()
            qs = parse_qs(parsed.query)
            default_id = kb.data["model_motor"][0]["id"] if kb.data["model_motor"] else "M01"
            model_id = qs.get("model_id", [default_id])[0]
            if model_id not in kb.model_motor:
                self._kirim_json({"error": f"Model '{model_id}' tidak ditemukan"}, 404)
                return
            self._kirim_json(
                {
                    "model": kb.model_motor[model_id],
                    "kategori": kb.get_kategori_untuk_model(model_id),
                    "gejala": kb.get_gejala_untuk_model(model_id),
                    "diagnosis_relevan": kb.get_diagnosis_untuk_model(model_id),
                    "data_source": source,
                }
            )
            return

        if path == "/api/evaluasi":
            if not self._cek_pin(repo):
                return
            qs = parse_qs(parsed.query)
            force = qs.get("refresh", ["0"])[0] == "1"
            kb, source, _ = repo.muat_basis_pengetahuan(force_refresh=force)
            mesin = MesinInferensi(kb)
            kasus_list, _ = repo.muat_kasus_uji(force_refresh=force)
            detail = []
            cocok = 0
            total_waktu = 0.0

            for k in kasus_list:
                m_id = k["model_id"]
                if m_id not in kb.model_motor:
                    continue
                hasil = mesin.forward_chaining(set(k["gejala_ya"]), m_id)
                pred = sorted(hasil["diagnosis"])
                acuan = sorted(k["penilaian_mekanik"])
                sesuai = pred == acuan
                if sesuai:
                    cocok += 1
                total_waktu += hasil["waktu_ms"]
                detail.append(
                    {
                        "id": k["id"],
                        "judul": k["judul"],
                        "tipe_kasus": k["tipe_kasus"],
                        "model_nama": kb.model_motor[m_id]["nama"],
                        "gejala_ya": k["gejala_ya"],
                        "output_sistem": pred,
                        "acuan_mekanik": acuan,
                        "sesuai": sesuai,
                        "aturan_terpicu": [r["rule_id"] for r in hasil["jejak_aturan"]],
                        "dugaan_parsial": hasil["dugaan_parsial"],
                        "catatan_mekanik": k["catatan_mekanik"],
                        "waktu_ms": hasil["waktu_ms"],
                    }
                )

            total = len(detail)
            akurasi = (cocok / total) * 100.0 if total else 0.0
            rata_waktu = total_waktu / total if total else 0.0
            self._kirim_json(
                {
                    "total": total,
                    "cocok": cocok,
                    "akurasi": akurasi,
                    "rata_waktu_ms": rata_waktu,
                    "data_source": source,
                    "detail": detail,
                }
            )
            return

        if path == "/api/riwayat":
            rows, source = repo.ambil_riwayat(limit=25)
            self._kirim_json({"riwayat": rows, "data_source": source})
            return

        self._kirim_json({"error": f"Endpoint GET {path} tidak ditemukan"}, 404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")
        repo = SupabaseRepository()

        try:
            payload = self._baca_json()
        except Exception:
            self._kirim_json({"error": "Format JSON tidak valid"}, 400)
            return

        if path == "/api/admin/login":
            pin = str(payload.get("pin", "")).strip() or self.headers.get("X-Admin-Pin", "")
            if not repo.cek_admin_pin(pin):
                self._kirim_json({"error": "PIN admin salah."}, 401)
                return
            self._kirim_json({"ok": True})
            return

        if path == "/api/diagnosa":
            kb, source, _ = repo.muat_basis_pengetahuan()
            model_id = str(payload.get("model_id", "")).strip()
            if not model_id or model_id not in kb.model_motor:
                self._kirim_json(
                    {"error": f"Model motor '{model_id}' tidak valid atau tidak ditemukan."},
                    400,
                )
                return

            gejala_raw = payload.get("gejala_ya", [])
            if not isinstance(gejala_raw, list):
                self._kirim_json({"error": "Field 'gejala_ya' harus berupa array."}, 400)
                return

            gejala_ya = {str(g) for g in gejala_raw if str(g) in kb.gejala}
            mesin = MesinInferensi(kb)
            hasil = mesin.forward_chaining(gejala_ya, model_id)
            model_nama = kb.model_motor[model_id]["nama"]

            # Hanya simpan riwayat jika ada minimal 1 gejala valid
            tersimpan = False
            if hasil["fakta_awal"]:
                tersimpan = repo.simpan_riwayat(
                    model_id=model_id,
                    model_nama=model_nama,
                    gejala_ya=hasil["fakta_awal"],
                    hasil_diagnosis=hasil["diagnosis"],
                    waktu_ms=hasil["waktu_ms"],
                )
            hasil["data_source"] = source
            hasil["riwayat_tersimpan"] = tersimpan
            self._kirim_json(hasil)
            return

        if path == "/api/backward":
            kb, source, _ = repo.muat_basis_pengetahuan()
            mesin = MesinInferensi(kb)
            hipotesis_id = str(payload.get("hipotesis_id", "D01")).strip()
            if hipotesis_id not in kb.diagnosis:
                self._kirim_json({"error": f"Hipotesis '{hipotesis_id}' tidak ditemukan."}, 400)
                return

            model_id = str(payload.get("model_id", "")).strip()
            gejala_valid: set[str] | None = None
            if model_id:
                if model_id not in kb.model_motor:
                    self._kirim_json({"error": f"Model motor '{model_id}' tidak ditemukan."}, 400)
                    return
                gejala_valid = {g["id"] for g in kb.get_gejala_untuk_model(model_id)}

            fakta_diketahui: dict[str, bool] = {
                k: bool(v) for k, v in payload.get("fakta_diketahui", {}).items()
            }
            perlu_ditanya: list[str] = []

            class _PerluInput(Exception):
                pass

            def callback_tanya(g_id: str) -> bool:
                if g_id in fakta_diketahui:
                    return fakta_diketahui[g_id]
                perlu_ditanya.append(g_id)
                raise _PerluInput()

            try:
                hasil = mesin.backward_chaining(
                    hipotesis_id,
                    callback_tanya,
                    fakta_diketahui,
                    gejala_valid=gejala_valid,
                )
                self._kirim_json({"status": "selesai", "data_source": source, **hasil})
            except _PerluInput:
                g_id = perlu_ditanya[0]
                self._kirim_json(
                    {"status": "perlu_input", "gejala": kb.gejala[g_id], "data_source": source}
                )
            return

        if path == "/api/models":
            if not self._cek_pin(repo):
                return
            try:
                record = _validasi_model_payload(payload, is_create=True)
                created = repo.tambah_model_motor(record)
                self._kirim_json({"status": "created", "model": created}, 201)
            except Exception as exc:
                self._kirim_json({"error": str(exc)}, 400)
            return

        self._kirim_json({"error": f"Endpoint POST {path} tidak ditemukan"}, 404)

    def do_PUT(self) -> None:
        self._handle_update()

    def do_PATCH(self) -> None:
        self._handle_update()

    def _handle_update(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")
        if path != "/api/models":
            self._kirim_json({"error": "Endpoint tidak ditemukan"}, 404)
            return

        repo = SupabaseRepository()
        if not self._cek_pin(repo):
            return

        qs = parse_qs(parsed.query)
        model_id = qs.get("id", [""])[0].strip().upper()
        if not model_id:
            self._kirim_json({"error": "Parameter query ?id= wajib diisi"}, 400)
            return

        try:
            payload = self._baca_json()
            record = _validasi_model_payload(payload, is_create=False)
            updated = repo.ubah_model_motor(model_id, record)
            self._kirim_json({"status": "updated", "model": updated})
        except Exception as exc:
            self._kirim_json({"error": str(exc)}, 400)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")
        if path != "/api/models":
            self._kirim_json({"error": "Endpoint tidak ditemukan"}, 404)
            return

        repo = SupabaseRepository()
        if not self._cek_pin(repo):
            return

        qs = parse_qs(parsed.query)
        model_id = qs.get("id", [""])[0].strip().upper()
        if not model_id:
            self._kirim_json({"error": "Parameter query ?id= wajib diisi"}, 400)
            return

        try:
            repo.hapus_model_motor(model_id)
            self._kirim_json({"status": "deleted", "id": model_id})
        except PermissionError as exc:
            self._kirim_json({"error": str(exc)}, 403)
        except Exception as exc:
            self._kirim_json({"error": str(exc)}, 400)