"""
CLI Sistem Pakar Diagnosis Awal Masalah Sepeda Motor
====================================================
Mata Kuliah : ILK3107 - Kecerdasan Buatan (S1 Ilmu Komputer USU)
Mengimpor langsung `BasisPengetahuan` dan `MesinInferensi` dari
`api/_lib/sistem_pakar_motor.py` agar logika CLI dan Web selalu seragam.

Cara Menjalankan:
    python sistem_pakar_motor.py                 # Mode interaktif penuh
    python sistem_pakar_motor.py --evaluasi      # Jalankan evaluasi otomatis kasus uji
    python sistem_pakar_motor.py --demo          # Jalankan simulasi contoh input & output
    python sistem_pakar_motor.py --info          # Tampilkan ringkasan basis pengetahuan
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from api._lib.sistem_pakar_motor import (
    DEFAULT_KB_PATH,
    DEFAULT_TEST_PATH,
    BasisPengetahuan,
    MesinInferensi,
)


def cetak_garis(karakter: str = "=", panjang: int = 76) -> None:
    print(karakter * panjang)


def tampilkan_hasil_diagnosis(
    kb: BasisPengetahuan, hasil: dict[str, Any], jumlah_pertanyaan: int | None = None
) -> None:
    model = kb.model_motor[hasil["model_id"]]
    cetak_garis("=")
    print("HASIL DIAGNOSIS AWAL SISTEM PAKAR")
    cetak_garis("=")
    print(f"Model Motor      : {model['nama']} ({model['id']})")
    print(
        f"Karakteristik    : Transmisi={model['tipe_transmisi']} | "
        f"Pendingin={model['sistem_pendingin']}"
    )
    print(f"Referensi Manual : {model['referensi_buku_1']}")
    print(f"                   {model['referensi_buku_2']}")
    if jumlah_pertanyaan is not None:
        print(f"Jumlah Pertanyaan: {jumlah_pertanyaan} pertanyaan (efisiensi sesi)")
    print(
        f"Waktu Inferensi  : {hasil['waktu_ms']} ms ({hasil['iterasi']} iterasi forward chaining)"
    )

    cetak_garis("-")
    print("1. FAKTA GEJALA TERDETEKSI (JAWABAN YA):")
    if hasil["fakta_awal"]:
        for g_id in hasil["fakta_awal"]:
            print(f"   - {kb.nama_fakta(g_id)}")
    else:
        print("   - Tidak ada gejala yang dipilih.")

    cetak_garis("-")
    print("2. JEJAK ATURAN (RULE TRACE):")
    if hasil["jejak_aturan"]:
        for idx, step in enumerate(hasil["jejak_aturan"], start=1):
            kondisi_str = " AND ".join(step["kondisi"])
            print(
                f"   [{idx}] Iterasi {step['iterasi']} | {step['rule_id']} (Level {step['level']}): "
                f"IF ({kondisi_str}) THEN {step['kesimpulan']}"
            )
            print(f"       -> {step['deskripsi']}")
    else:
        print("   - Tidak ada aturan yang terpicu sepenuhnya.")

    cetak_garis("-")
    print("3. DUGAAN PENYEBAB, PENGECEKAN AWAL & SARAN BENGKEL:")
    if hasil["diagnosis"]:
        for d_id in hasil["diagnosis"]:
            diag = kb.diagnosis[d_id]
            print(f"\n   >>> [{d_id}] {diag['nama']}")
            print(f"       Tingkat Urgensi : {diag['tingkat_urgensi']}")
            print(f"       Keputusan       : {diag['saran_bengkel']}")
            print(f"       Dugaan Penyebab : {diag['dugaan_penyebab']}")
            print("       Langkah Pengecekan Awal:")
            for no, langkah in enumerate(diag["langkah_pengecekan_awal"], start=1):
                print(f"         {no}. {langkah}")
            print(f"       Acuan Manual    : {diag['referensi_manual']}")
    elif hasil["dugaan_parsial"]:
        print("\n   [CATATAN KETERBATASAN] Belum ada aturan yang terpenuhi 100%.")
        for p in hasil["dugaan_parsial"]:
            diag = kb.diagnosis[p["diagnosis_id"]]
            print(
                f"\n   - [{p['diagnosis_id']}] {diag['nama']} "
                f"(Kecocokan: {p['skor']}% via {p['rule_id']})"
            )
            print(f"     Fakta cocok       : {', '.join(kb.nama_fakta(x) for x in p['terpenuhi'])}")
            print(f"     Fakta belum pasti : {', '.join(kb.nama_fakta(x) for x in p['belum_terpenuhi'])}")
            print(f"     Saran sementara   : {diag['saran_bengkel']}")
    else:
        print("\n   [DI LUAR CAKUPAN] Gejala belum cocok dengan aturan di basis pengetahuan.")
        print("   Saran: Lakukan pemeriksaan langsung oleh mekanik bengkel resmi.")
    print("\n   Disclaimer: Hasil ini merupakan diagnosis awal dan tidak menggantikan pemeriksaan mekanik.")
    cetak_garis("=")


def pilih_model_interaktif(kb: BasisPengetahuan) -> str:
    print("\nPilih Model Sepeda Motor Anda:")
    daftar = kb.data["model_motor"]
    for idx, m in enumerate(daftar, start=1):
        print(
            f"  {idx}. {m['nama']} "
            f"[{m['tipe_transmisi'].replace('_', ' ')}, pendingin {m['sistem_pendingin']}]"
        )
    while True:
        pilihan = input(f"Masukkan nomor model (1-{len(daftar)}): ").strip()
        if pilihan.isdigit() and 1 <= int(pilihan) <= len(daftar):
            return daftar[int(pilihan) - 1]["id"]
        print("Input tidak valid.")


def tanya_ya_tidak(pertanyaan: str) -> bool:
    while True:
        jawab = input(f"  {pertanyaan} (y/t): ").strip().lower()
        if jawab in {"y", "ya", "yes"}:
            return True
        if jawab in {"t", "tidak", "n", "no"}:
            return False
        print("  Mohon jawab dengan 'y' (ya) atau 't' (tidak).")


def mode_forward_chaining(kb: BasisPengetahuan, mesin: MesinInferensi) -> None:
    model_id = pilih_model_interaktif(kb)
    kategori_tersedia = kb.get_kategori_untuk_model(model_id)

    print("\nPilih Kategori Keluhan Utama:")
    for idx, k in enumerate(kategori_tersedia, start=1):
        print(f"  {idx}. {k['nama']}")
    print("  0. Pemeriksaan Menyeluruh (semua kategori relevan)")

    kategori_terpilih: list[str] | None = None
    while True:
        pilih_k = input("Masukkan nomor kategori (misal 1,4 atau 0): ").strip()
        if pilih_k == "0":
            kategori_terpilih = None
            break
        bagian = [x.strip() for x in pilih_k.split(",") if x.strip()]
        if bagian and all(b.isdigit() and 1 <= int(b) <= len(kategori_tersedia) for b in bagian):
            kategori_terpilih = [kategori_tersedia[int(b) - 1]["id"] for b in bagian]
            break
        print("Input kategori tidak valid.")

    daftar_gejala = kb.get_gejala_untuk_model(model_id, kategori_terpilih)
    print(f"\nJawab pertanyaan berikut [{len(daftar_gejala)} pertanyaan relevan untuk {kb.model_motor[model_id]['nama']}]:")
    gejala_ya: set[str] = set()
    for idx, g in enumerate(daftar_gejala, start=1):
        if tanya_ya_tidak(f"[{idx}/{len(daftar_gejala)}] {g['pertanyaan']}"):
            gejala_ya.add(g["id"])

    hasil = mesin.forward_chaining(gejala_ya, model_id)
    tampilkan_hasil_diagnosis(kb, hasil, jumlah_pertanyaan=len(daftar_gejala))


def mode_backward_chaining(kb: BasisPengetahuan, mesin: MesinInferensi) -> None:
    model_id = pilih_model_interaktif(kb)
    relevan_ids = kb.get_diagnosis_untuk_model(model_id)
    gejala_valid = {g["id"] for g in kb.get_gejala_untuk_model(model_id)}

    print(f"\nPilih Hipotesis Kerusakan Relevan untuk {kb.model_motor[model_id]['nama']}:")
    for idx, d_id in enumerate(relevan_ids, start=1):
        info = kb.diagnosis[d_id]
        print(f"  {idx:2d}. [{d_id}] {info['nama']} ({info['tingkat_urgensi']})")

    while True:
        pilih = input(f"Masukkan nomor hipotesis (1-{len(relevan_ids)}): ").strip()
        if pilih.isdigit() and 1 <= int(pilih) <= len(relevan_ids):
            hipotesis_id = relevan_ids[int(pilih) - 1]
            break
        print("Input tidak valid.")

    def callback_tanya(g_id: str) -> bool:
        return tanya_ya_tidak(f"[{g_id}] {kb.gejala[g_id]['pertanyaan']}")

    hasil = mesin.backward_chaining(hipotesis_id, callback_tanya, gejala_valid=gejala_valid)
    cetak_garis("=")
    print("HASIL VERIFIKASI BACKWARD CHAINING")
    cetak_garis("=")
    print(f"Model Motor      : {kb.model_motor[model_id]['nama']}")
    print(f"Hipotesis        : [{hipotesis_id}] {kb.diagnosis[hipotesis_id]['nama']}")
    print(f"Status           : {'TERBUKTI' if hasil['terbukti'] else 'TIDAK TERBUKTI'}")
    print(f"Jumlah Pertanyaan: {hasil['jumlah_pertanyaan']} pertanyaan | Waktu: {hasil['waktu_ms']} ms")
    cetak_garis("-")
    for baris in hasil["jejak_backward"]:
        print(f"  {baris}")
    cetak_garis("=")


def jalankan_evaluasi(
    kb: BasisPengetahuan, mesin: MesinInferensi, path_uji: Path = DEFAULT_TEST_PATH
) -> dict[str, Any]:
    with path_uji.open("r", encoding="utf-8") as f:
        kasus_list = json.load(f)["kasus_uji"]

    cocok = 0
    total_waktu = 0.0
    cetak_garis("=")
    print(f"EVALUASI OTOMATIS SISTEM PAKAR ({len(kasus_list)} kasus)")
    cetak_garis("=")
    for k in kasus_list:
        hasil = mesin.forward_chaining(set(k["gejala_ya"]), k["model_id"])
        prediksi = sorted(hasil["diagnosis"])
        acuan = sorted(k["penilaian_mekanik"])
        sesuai = prediksi == acuan
        if sesuai:
            cocok += 1
        total_waktu += hasil["waktu_ms"]
        print(f"[{k['id']}] {k['judul']} -> {'COCOK' if sesuai else 'BEDA'} ({hasil['waktu_ms']} ms)")

    akurasi = (cocok / len(kasus_list)) * 100.0 if kasus_list else 0.0
    rata_waktu = total_waktu / len(kasus_list) if kasus_list else 0.0
    cetak_garis("=")
    print(f"Kecocokan dengan Mekanik : {cocok}/{len(kasus_list)} ({akurasi:.1f}%)")
    print(f"Rata-rata Waktu Inferensi: {rata_waktu:.3f} ms/kasus")
    cetak_garis("=")
    return {"total": len(kasus_list), "cocok": cocok, "akurasi": akurasi, "rata_waktu_ms": rata_waktu}


def jalankan_demo(kb: BasisPengetahuan, mesin: MesinInferensi) -> None:
    contoh = [
        ("M06", {"G01", "G09"}, "Contoh 1: Yamaha Aerox 155 mati & muncul kode error 12"),
        ("M01", {"G01", "G03"}, "Contoh 2: Honda BeAT tidak mau hidup, standar samping turun"),
        ("M08", {"G28"}, "Contoh 3: Honda Supra X 125 rantai berisik dan kendur"),
    ]
    for model_id, gejala, judul in contoh:
        print(f"\n*** {judul} ***")
        hasil = mesin.forward_chaining(gejala, model_id)
        tampilkan_hasil_diagnosis(kb, hasil, jumlah_pertanyaan=len(gejala))


def tampilkan_info_kb(kb: BasisPengetahuan) -> None:
    cetak_garis("=")
    print(kb.metadata.get("nama_sistem", "SISTEM PAKAR MOTOR").upper())
    print(f"Model: {len(kb.model_motor)} | Gejala: {len(kb.gejala)} | Aturan: {len(kb.aturan)} | Diagnosis: {len(kb.diagnosis)}")
    cetak_garis("=")


def menu_utama(kb: BasisPengetahuan, mesin: MesinInferensi, path_uji: Path) -> None:
    while True:
        print("\n" + "=" * 76)
        print("SISTEM PAKAR DIAGNOSIS AWAL MASALAH SEPEDA MOTOR (ILK3107 - USU)")
        print("=" * 76)
        print("1. Diagnosis Interaktif (Forward Chaining)")
        print("2. Verifikasi Hipotesis Kerusakan (Backward Chaining)")
        print("3. Jalankan Evaluasi Otomatis (Kasus Uji vs Mekanik)")
        print("4. Info Basis Pengetahuan")
        print("5. Keluar")
        pilihan = input("\nPilih menu (1-5): ").strip()
        if pilihan == "1":
            mode_forward_chaining(kb, mesin)
        elif pilihan == "2":
            mode_backward_chaining(kb, mesin)
        elif pilihan == "3":
            jalankan_evaluasi(kb, mesin, path_uji)
        elif pilihan == "4":
            tampilkan_info_kb(kb)
        elif pilihan == "5":
            break
        else:
            print("Pilihan tidak valid.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sistem Pakar Diagnosis Sepeda Motor")
    parser.add_argument("--data", type=Path, default=DEFAULT_KB_PATH)
    parser.add_argument("--uji", type=Path, default=DEFAULT_TEST_PATH)
    parser.add_argument("--evaluasi", action="store_true")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--info", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        kb = BasisPengetahuan(args.data)
    except Exception as exc:
        print(f"[ERROR] Gagal memuat basis pengetahuan: {exc}", file=sys.stderr)
        return 1
    mesin = MesinInferensi(kb)
    if args.info:
        tampilkan_info_kb(kb)
    elif args.evaluasi:
        jalankan_evaluasi(kb, mesin, args.uji)
    elif args.demo:
        jalankan_demo(kb, mesin)
    else:
        menu_utama(kb, mesin, args.uji)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
