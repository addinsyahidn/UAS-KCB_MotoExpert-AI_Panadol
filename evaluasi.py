"""
Evaluasi Sistem Pakar Diagnosis Awal Sepeda Motor
=================================================
Menjalankan mesin inferensi (api/_lib/sistem_pakar_motor.py) pada beberapa
kelompok data dan melaporkannya TERPISAH. Hasil antar kelompok sengaja tidak
dijumlahkan menjadi satu angka, karena artinya berbeda:

1. Kasus nyata (data/kasus_nyata.json): 13 kasus valid dari form.
   Metrik: (a) minimal satu diagnosis bengkel terdeteksi, (b) semua terdeteksi.
2. Verifikasi aturan (data/skenario_uji.json, jenis=verifikasi_aturan):
   menguji apakah aturan terimplementasi benar. BUKAN akurasi diagnosis.
   Lolos jika keluaran sama persis dengan diagnosis yang diharapkan.
3. Keterbatasan (jenis=keterbatasan): skenario yang sengaja menguji kelemahan.
4. Kasus lama tidak terverifikasi (subjenis=kasus_lama*).
5. M99 (data/kasus_m99.json): model di luar cakupan.

Cara menjalankan:
    python evaluasi.py
    python evaluasi.py --json data/hasil_evaluasi.json   # simpan hasil mentah
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from api._lib.sistem_pakar_motor import BasisPengetahuan, MesinInferensi

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"


def muat(nama: str, kunci: str) -> list[dict[str, Any]]:
    with (DATA / nama).open("r", encoding="utf-8") as f:
        return json.load(f)[kunci]


class Evaluator:
    def __init__(self) -> None:
        self.kb = BasisPengetahuan()
        self.mesin = MesinInferensi(self.kb)

    def gejala_tidak_valid(self, model: str, gejala: list[str]) -> list[str]:
        if model not in self.kb.model_motor:
            return []
        valid = {g["id"] for g in self.kb.get_gejala_untuk_model(model)}
        return sorted(set(gejala) - valid)

    def jelaskan_aturan(self, target: str) -> str:
        """Menuliskan syarat sebuah diagnosis/fakta antara, misal 'F04+G19'."""
        alt = [r for r in self.kb.aturan if r["kesimpulan"] == target]
        return " | ".join("+".join(r["kondisi"]) for r in alt) or "-"

    def alasan_gagal(self, model: str, d_id: str, wm: set[str]) -> str:
        """Menjelaskan kenapa diagnosis d_id tidak terpicu."""
        if model in self.kb.model_motor and d_id not in self.kb.get_diagnosis_untuk_model(model):
            return f"{d_id} tidak terjangkau untuk model {model} (fitur model tidak memenuhi syarat gejala)"
        bagian = []
        for r in self.kb.aturan:
            if r["kesimpulan"] != d_id:
                continue
            kurang = [k for k in r["kondisi"] if k not in wm]
            uraian = []
            for k in kurang:
                if k.startswith("F"):
                    uraian.append(f"{k} (butuh {self.jelaskan_aturan(k)})")
                else:
                    uraian.append(k)
            bagian.append(f"{r['id']} {'+'.join(r['kondisi'])}: kurang {', '.join(uraian)}")
        return f"{d_id}: " + "; ".join(bagian)

    def jalankan(self, kasus: dict[str, Any]) -> dict[str, Any]:
        model = kasus["model"]
        gejala = kasus["gejala"]
        kunci = set(kasus["diagnosis_benar"])
        h = self.mesin.forward_chaining(set(gejala), model)
        out = set(h["diagnosis"])
        wm = set(h["working_memory"])
        terlewat = sorted(kunci - out)
        return {
            "id": kasus["id"],
            "jenis": kasus.get("jenis"),
            "kelemahan": kasus.get("kelemahan"),
            "model": model,
            "gejala": gejala,
            "diagnosis_benar": sorted(kunci),
            "keluaran": sorted(out),
            "minimal_satu": bool(kunci & out) if kunci else not out,
            "semua": kunci <= out if kunci else not out,
            "sama_persis": kunci == out,
            "berlebih": sorted(out - kunci),
            "terlewat": terlewat,
            "alasan": [self.alasan_gagal(model, d, wm) for d in terlewat],
            "dugaan_parsial": [
                f"{p['diagnosis_id']} ({p['skor']}%)" for p in h["dugaan_parsial"]
            ],
            "gejala_tidak_valid_model": self.gejala_tidak_valid(model, gejala),
        }


def persen(a: int, n: int) -> str:
    return f"{a}/{n} ({(a / n * 100):.0f}%)" if n else "0/0 (-)"


def garis(c: str = "=") -> None:
    print(c * 78)


def cetak_daftar_salah(hasil: list[dict[str, Any]], syarat: str) -> None:
    salah = [h for h in hasil if not h[syarat]]
    if not salah:
        print("  (tidak ada)")
        return
    for h in salah:
        print(f"  - {h['id']} [{h['model']}] gejala {' '.join(h['gejala']) or '-'}")
        print(f"      kunci {' '.join(h['diagnosis_benar']) or '-'} | keluaran {' '.join(h['keluaran']) or '-'}")
        for a in h["alasan"]:
            print(f"      alasan: {a}")
        if h["berlebih"]:
            print(f"      diagnosis berlebih: {' '.join(h['berlebih'])}")
        if h["dugaan_parsial"] and not h["keluaran"]:
            print(f"      dugaan parsial aplikasi (tidak dihitung): {', '.join(h['dugaan_parsial'])}")


def tabel_per(hasil: list[dict[str, Any]], kb: BasisPengetahuan) -> None:
    per_model: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for h in hasil:
        per_model[h["model"]].append(h)
    print("\n  Per model (n = jumlah kasus):")
    print(f"    {'Model':<6} {'n':>3}  {'min. 1 cocok':<14} {'semua cocok':<14}")
    for m in sorted(kb.model_motor):
        rows = per_model.get(m, [])
        n = len(rows)
        if n == 0:
            print(f"    {m:<6} {0:>3}  {'-':<14} {'-':<14}  (tidak ada kasus)")
            continue
        a = sum(r["minimal_satu"] for r in rows)
        b = sum(r["semua"] for r in rows)
        print(f"    {m:<6} {n:>3}  {f'{a}/{n}':<14} {f'{b}/{n}':<14}")

    per_d: dict[str, list[bool]] = defaultdict(list)
    for h in hasil:
        for d in h["diagnosis_benar"]:
            per_d[d].append(d in h["keluaran"])
    print("\n  Per diagnosis (n = kemunculan sebagai kunci bengkel):")
    print(f"    {'Diag':<5} {'n':>3}  {'terdeteksi':<10}")
    for d in sorted(kb.diagnosis):
        v = per_d.get(d, [])
        if v:
            print(f"    {d:<5} {len(v):>3}  {f'{sum(v)}/{len(v)}':<10}")
    tidak = [d for d in sorted(kb.diagnosis) if d not in per_d]
    print(f"    Tidak tercakup kasus ini ({len(tidak)}): {' '.join(tidak)}")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path, help="Simpan hasil mentah ke berkas JSON")
    args = ap.parse_args()

    ev = Evaluator()
    nyata_all = muat("kasus_nyata.json", "kasus")
    skenario = muat("skenario_uji.json", "skenario")
    m99 = muat("kasus_m99.json", "kasus")

    nyata = [ev.jalankan(k) for k in nyata_all if k.get("masuk_metrik_utama")]
    nyata_lain = [ev.jalankan(k) for k in nyata_all if not k.get("masuk_metrik_utama")]
    va = [ev.jalankan(k) for k in skenario if k["jenis"] == "verifikasi_aturan"]
    kt = [ev.jalankan(k) for k in skenario if k["jenis"] == "keterbatasan"]
    lama = [ev.jalankan(k) for k in skenario if str(k.get("subjenis", "")).startswith("kasus_lama")]
    hm99 = [ev.jalankan(k) for k in m99]

    garis()
    print("EVALUASI SISTEM PAKAR - setiap bagian dilaporkan terpisah, tidak dijumlahkan")
    garis()

    # 1. Kasus nyata
    n = len(nyata)
    print(f"\n[1] KASUS NYATA DARI FORM (n = {n})")
    garis("-")
    print(f"  Minimal satu diagnosis bengkel terdeteksi : {persen(sum(h['minimal_satu'] for h in nyata), n)}")
    print(f"  Semua diagnosis bengkel terdeteksi        : {persen(sum(h['semua'] for h in nyata), n)}")
    print(f"  Kasus dengan diagnosis berlebih           : {sum(bool(h['berlebih']) for h in nyata)}/{n}")
    print(f"  Catatan: n kecil; satu kasus = {100 / n:.1f} poin persen." if n else "")
    tabel_per(nyata, ev.kb)
    print("\n  Kasus yang tidak semua diagnosisnya terdeteksi:")
    cetak_daftar_salah(nyata, "semua")
    for h in nyata:
        if h["gejala_tidak_valid_model"]:
            print(f"  Peringatan: {h['id']} memuat gejala tidak valid untuk {h['model']}: "
                  f"{' '.join(h['gejala_tidak_valid_model'])} (tetap diterima mesin inferensi)")
    if nyata_lain:
        print("\n  Di luar metrik 13 kasus (dilaporkan terpisah):")
        for h in nyata_lain:
            print(f"  - {h['id']} [{h['model']}] kunci {' '.join(h['diagnosis_benar'])} -> "
                  f"keluaran {' '.join(h['keluaran']) or '-'} ({'cocok' if h['semua'] else 'tidak cocok'})")

    # 2. Verifikasi aturan
    n = len(va)
    lolos = sum(h["sama_persis"] for h in va)
    print(f"\n[2] VERIFIKASI IMPLEMENTASI ATURAN (skenario buatan, n = {n})")
    garis("-")
    print("  Menguji apakah aturan terimplementasi benar, BUKAN akurasi diagnosis.")
    print(f"  Verifikasi implementasi aturan: {lolos} dari {n} lolos (keluaran sama persis)")
    print(f"  Diagnosis yang diverifikasi: {' '.join(sorted({d for h in va for d in h['diagnosis_benar']}))}")
    print(f"  Model yang dipakai: {', '.join(f'{m}={c}' for m, c in sorted(_hitung(h['model'] for h in va).items()))}")
    for h in va:
        if h["gejala_tidak_valid_model"]:
            print(f"  PERINGATAN: {h['id']} memuat gejala tidak valid untuk model: {h['gejala_tidak_valid_model']}")
    print("  Tidak lolos:")
    cetak_daftar_salah(va, "sama_persis")

    # 3. Keterbatasan
    n = len(kt)
    print(f"\n[3] SKENARIO KETERBATASAN (buatan, kunci dari penalaran servis, n = {n})")
    garis("-")
    print("  Diharapkan sebagian gagal; menunjukkan batas sistem, bukan akurasi.")
    print(f"  Minimal satu cocok : {persen(sum(h['minimal_satu'] for h in kt), n)}")
    print(f"  Semua cocok        : {persen(sum(h['semua'] for h in kt), n)}")
    per_k: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for h in kt:
        per_k[h["kelemahan"]].append(h)
    print(f"\n    {'Kelemahan':<20} {'n':>3}  {'min. 1':<7} {'semua':<7} {'berlebih':<8}")
    for k, rows in per_k.items():
        print(f"    {k:<20} {len(rows):>3}  {sum(r['minimal_satu'] for r in rows)}/{len(rows):<5} "
              f"{sum(r['semua'] for r in rows)}/{len(rows):<5} {sum(bool(r['berlebih']) for r in rows)}/{len(rows)}")
    print("\n  Rincian:")
    for h in kt:
        status = "semua cocok" if h["semua"] else ("sebagian" if h["minimal_satu"] else "gagal")
        print(f"  - {h['id']} [{h['model']}, {h['kelemahan']}] {' '.join(h['gejala'])} | kunci "
              f"{' '.join(h['diagnosis_benar'])} | keluaran {' '.join(h['keluaran']) or '-'} -> {status}")
        for a in h["alasan"]:
            print(f"      alasan: {a}")
        if h["berlebih"]:
            print(f"      diagnosis berlebih: {' '.join(h['berlebih'])}")
        if h["dugaan_parsial"] and not h["keluaran"]:
            print(f"      dugaan parsial aplikasi (tidak dihitung): {', '.join(h['dugaan_parsial'])}")

    # 4. Kasus lama
    n = len(lama)
    print(f"\n[4] KASUS LAMA kasus_uji.json, ASAL TIDAK TERVERIFIKASI (n = {n})")
    garis("-")
    print("  Bukan kasus nyata; dilaporkan hanya untuk kelengkapan.")
    print(f"  Sama persis dengan kunci: {persen(sum(h['sama_persis'] for h in lama), n)}")
    print("  Tidak sama persis:")
    cetak_daftar_salah(lama, "sama_persis")

    # 5. M99
    n = len(hm99)
    print(f"\n[5] MODEL M99 / LAINNYA, DI LUAR CAKUPAN (n = {n})")
    garis("-")
    for h in hm99:
        status = "semua cocok" if h["semua"] else ("sebagian" if h["minimal_satu"] else "tidak cocok")
        print(f"  - {h['id']} {' '.join(h['gejala'])} | kunci {' '.join(h['diagnosis_benar'])} | "
              f"keluaran {' '.join(h['keluaran']) or '-'} -> {status}")
        for a in h["alasan"]:
            print(f"      alasan: {a}")
        if h["berlebih"]:
            print(f"      diagnosis berlebih: {' '.join(h['berlebih'])}")
    garis()

    if args.json:
        args.json.write_text(
            json.dumps(
                {"kasus_nyata": nyata, "kasus_nyata_lain": nyata_lain, "verifikasi_aturan": va,
                 "keterbatasan": kt, "kasus_lama": lama, "m99": hm99},
                ensure_ascii=False, indent=1),
            encoding="utf-8",
        )
        print(f"Hasil mentah disimpan ke {args.json}")
    return 0


def _hitung(it) -> dict[str, int]:
    c: dict[str, int] = defaultdict(int)
    for x in it:
        c[x] += 1
    return dict(c)


if __name__ == "__main__":
    raise SystemExit(main())
