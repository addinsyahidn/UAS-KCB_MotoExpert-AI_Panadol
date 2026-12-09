"""
Mesin Inferensi & Basis Pengetahuan Sistem Pakar Sepeda Motor
=============================================================
Sumber tunggal (single source of truth) untuk Web (Vercel) dan CLI.
Mendukung pemuatan basis pengetahuan dari:
1. Dictionary hasil query database Supabase (PostgreSQL), atau
2. File JSON lokal (`data/basis_pengetahuan.json`) sebagai fallback.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable


ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_KB_PATH = ROOT_DIR / "data" / "basis_pengetahuan.json"
DEFAULT_TEST_PATH = ROOT_DIR / "data" / "kasus_uji.json"


class BasisPengetahuan:
    """Mengelola data basis pengetahuan dari dictionary (Supabase) atau file JSON."""

    def __init__(
        self,
        path_json: Path | None = DEFAULT_KB_PATH,
        data: dict[str, Any] | None = None,
    ) -> None:
        if data is not None:
            self.data = data
        else:
            target = path_json or DEFAULT_KB_PATH
            if not target.exists():
                raise FileNotFoundError(
                    f"File basis pengetahuan tidak ditemukan: {target}"
                )
            with target.open("r", encoding="utf-8") as f:
                self.data = json.load(f)

        self.metadata: dict[str, Any] = self.data.get("metadata", {})
        self.model_motor: dict[str, dict[str, Any]] = {
            m["id"]: m for m in self.data.get("model_motor", [])
        }
        self.kategori_keluhan: dict[str, dict[str, Any]] = {
            k["id"]: k for k in self.data.get("kategori_keluhan", [])
        }
        self.gejala: dict[str, dict[str, Any]] = {
            g["id"]: g for g in self.data.get("gejala", [])
        }
        self.fakta_antara: dict[str, str] = self.data.get("fakta_antara", {})
        self.aturan: list[dict[str, Any]] = self.data.get("aturan", [])
        self.diagnosis: dict[str, dict[str, Any]] = self.data.get("diagnosis", {})

    def fitur_model_cocok(self, model_id: str, syarat_fitur: list[str]) -> bool:
        """Cek apakah model motor memiliki fitur yang disyaratkan gejala/kategori."""
        if not syarat_fitur:
            return True
        if model_id not in self.model_motor:
            return False
        fitur_model = set(self.model_motor[model_id].get("fitur", []))
        return any(f in fitur_model for f in syarat_fitur)

    def get_kategori_untuk_model(self, model_id: str) -> list[dict[str, Any]]:
        """Mengembalikan kategori keluhan yang relevan dengan model motor."""
        return [
            k
            for k in self.data.get("kategori_keluhan", [])
            if self.fitur_model_cocok(model_id, k.get("syarat_fitur", []))
        ]

    def get_gejala_untuk_model(
        self, model_id: str, kategori_ids: list[str] | None = None
    ) -> list[dict[str, Any]]:
        """Mengembalikan daftar gejala yang relevan dengan model dan kategori terpilih."""
        hasil = []
        for g in self.data.get("gejala", []):
            if kategori_ids and g["kategori"] not in kategori_ids:
                continue
            if self.fitur_model_cocok(model_id, g.get("syarat_fitur", [])):
                hasil.append(g)
        return hasil

    def get_diagnosis_untuk_model(self, model_id: str) -> list[str]:
        """
        Mengembalikan daftar ID diagnosis yang dapat dicapai (valid) berdasarkan
        fitur/gejala yang berlaku pada model motor terpilih.
        """
        gejala_valid = {g["id"] for g in self.get_gejala_untuk_model(model_id)}
        memo: dict[str, bool] = {}

        def dapat_dicapai(target: str, visited: set[str]) -> bool:
            if target in memo:
                return memo[target]
            if target in visited:
                return False
            aturan_terkait = [r for r in self.aturan if r["kesimpulan"] == target]
            if not aturan_terkait:
                res = target in gejala_valid
                memo[target] = res
                return res
            next_visited = visited | {target}
            for r in aturan_terkait:
                if all(dapat_dicapai(k, next_visited) for k in r["kondisi"]):
                    memo[target] = True
                    return True
            memo[target] = False
            return False

        return [d_id for d_id in self.diagnosis if dapat_dicapai(d_id, set())]

    def nama_fakta(self, kode: str) -> str:
        """Mengubah kode gejala/fakta antara/diagnosis menjadi label terbaca."""
        if kode in self.gejala:
            return f"{kode} ({self.gejala[kode]['pertanyaan'].rstrip('?')})"
        if kode in self.fakta_antara:
            return f"{kode} ({self.fakta_antara[kode]})"
        if kode in self.diagnosis:
            return f"{kode} ({self.diagnosis[kode]['nama']})"
        return kode


class MesinInferensi:
    """Mesin inferensi Forward Chaining dan Backward Chaining dengan jejak aturan."""

    def __init__(self, kb: BasisPengetahuan) -> None:
        self.kb = kb

    def forward_chaining(
        self, gejala_ya: set[str], model_id: str
    ) -> dict[str, Any]:
        """
        Menjalankan inferensi Forward Chaining bertingkat:
        Gejala (Fakta Awal) -> Fakta Antara (Level 1) -> Diagnosis Akhir (Level 2).
        """
        mulai = time.perf_counter()

        working_memory: set[str] = set(gejala_ya)
        aturan_terpicu: list[dict[str, Any]] = []
        diagnosis_ditemukan: list[str] = []
        sudah_terpicu: set[str] = set()

        iterasi = 0
        perubahan = True
        while perubahan:
            perubahan = False
            iterasi += 1
            for aturan in self.kb.aturan:
                if aturan["id"] in sudah_terpicu:
                    continue
                kondisi = aturan["kondisi"]
                if all(k in working_memory for k in kondisi):
                    sudah_terpicu.add(aturan["id"])
                    kesimpulan = aturan["kesimpulan"]
                    aturan_terpicu.append(
                        {
                            "iterasi": iterasi,
                            "rule_id": aturan["id"],
                            "level": aturan["level"],
                            "kondisi": kondisi,
                            "kesimpulan": kesimpulan,
                            "tipe": aturan["tipe_kesimpulan"],
                            "deskripsi": aturan["deskripsi"],
                        }
                    )
                    if kesimpulan not in working_memory:
                        working_memory.add(kesimpulan)
                        perubahan = True
                    if (
                        aturan["tipe_kesimpulan"] == "diagnosis"
                        and kesimpulan not in diagnosis_ditemukan
                    ):
                        diagnosis_ditemukan.append(kesimpulan)

        dugaan_parsial: list[dict[str, Any]] = []
        if not diagnosis_ditemukan and gejala_ya:
            gejala_valid_model = {
                g["id"] for g in self.kb.get_gejala_untuk_model(model_id)
            }
            for aturan in self.kb.aturan:
                if aturan["tipe_kesimpulan"] != "diagnosis":
                    continue
                kondisi_asli = aturan["kondisi"]
                terpenuhi = [k for k in kondisi_asli if k in working_memory]
                belum = [k for k in kondisi_asli if k not in working_memory]

                if not terpenuhi:
                    continue
                tidak_relevan = any(
                    b.startswith("G") and b not in gejala_valid_model for b in belum
                )
                if tidak_relevan:
                    continue

                skor = len(terpenuhi) / len(kondisi_asli)
                dugaan_parsial.append(
                    {
                        "diagnosis_id": aturan["kesimpulan"],
                        "rule_id": aturan["id"],
                        "skor": round(skor * 100, 1),
                        "terpenuhi": terpenuhi,
                        "belum_terpenuhi": belum,
                    }
                )
            dugaan_parsial.sort(key=lambda x: x["skor"], reverse=True)

        durasi_ms = (time.perf_counter() - mulai) * 1000.0

        return {
            "model_id": model_id,
            "fakta_awal": sorted(gejala_ya),
            "working_memory": sorted(working_memory),
            "jejak_aturan": aturan_terpicu,
            "diagnosis": diagnosis_ditemukan,
            "dugaan_parsial": dugaan_parsial[:3],
            "iterasi": iterasi,
            "waktu_ms": round(durasi_ms, 3),
        }

    def backward_chaining(
        self,
        hipotesis_id: str,
        tanya_pengguna: Callable[[str], bool],
        fakta_diketahui: dict[str, bool] | None = None,
        gejala_valid: set[str] | None = None,
    ) -> dict[str, Any]:
        """
        Menjalankan inferensi Backward Chaining (Goal-Driven) untuk memverifikasi
        apakah suatu hipotesis diagnosis (misal 'D07') terbukti berdasarkan gejala.
        Jika `gejala_valid` diberikan, gejala di luar fitur model otomatis dilewati (False).
        """
        mulai = time.perf_counter()
        cache_fakta: dict[str, bool] = dict(fakta_diketahui or {})
        jejak: list[str] = []
        jumlah_pertanyaan = 0

        def buktikan(target: str, kedalaman: int = 0) -> bool:
            nonlocal jumlah_pertanyaan
            indent = "  " * kedalaman

            if target in cache_fakta:
                status = "TERBUKTI" if cache_fakta[target] else "TIDAK TERBUKTI"
                jejak.append(f"{indent}[CACHE] {target} -> {status}")
                return cache_fakta[target]

            aturan_terkait = [
                r for r in self.kb.aturan if r["kesimpulan"] == target
            ]

            if not aturan_terkait:
                if target in self.kb.gejala:
                    if gejala_valid is not None and target not in gejala_valid:
                        cache_fakta[target] = False
                        jejak.append(
                            f"{indent}[LEWATI] {target} tidak berlaku untuk model motor terpilih -> TIDAK"
                        )
                        return False
                    jejak.append(f"{indent}[TANYA] Memeriksa gejala {target}...")
                    jawaban = bool(tanya_pengguna(target))
                    jumlah_pertanyaan += 1
                    cache_fakta[target] = jawaban
                    jejak.append(
                        f"{indent}[JAWAB] {target} -> {'YA' if jawaban else 'TIDAK'}"
                    )
                    return jawaban
                cache_fakta[target] = False
                return False

            for aturan in aturan_terkait:
                jejak.append(
                    f"{indent}[CEK ATURAN {aturan['id']}] "
                    f"IF {' AND '.join(aturan['kondisi'])} THEN {target}"
                )
                semua_benar = True
                for kondisi in aturan["kondisi"]:
                    if not buktikan(kondisi, kedalaman + 1):
                        semua_benar = False
                        jejak.append(
                            f"{indent}  [GAGAL] Kondisi {kondisi} tidak terpenuhi -> Aturan {aturan['id']} gugur"
                        )
                        break
                if semua_benar:
                    cache_fakta[target] = True
                    jejak.append(
                        f"{indent}[TERPICU] Aturan {aturan['id']} TERPENUHI -> {target} TERBUKTI"
                    )
                    return True

            cache_fakta[target] = False
            return False

        terbukti = buktikan(hipotesis_id)
        durasi_ms = (time.perf_counter() - mulai) * 1000.0

        return {
            "hipotesis_id": hipotesis_id,
            "terbukti": terbukti,
            "jejak_backward": jejak,
            "jumlah_pertanyaan": jumlah_pertanyaan,
            "waktu_ms": round(durasi_ms, 3),
        }
