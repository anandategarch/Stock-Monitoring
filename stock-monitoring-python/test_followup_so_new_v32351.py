"""test_followup_so_new_v32351.py — REGRESI v3.23.51.

Gate permanen ROUTE "SO BARU SETELAH JENDELA" auto-resolve follow up
(user: "pada tab follow up gak bisa detect kaalu follow up nya sudah
selesai? selesai dalam arti misal nilai saldo so pada folder deviasi
weekly berbeda itu sudah bisa dianggap selesai. kerjakan dan cari ide
dan push to repo stock monitoring"):

Route v3.23.27 hanya membandingkan saldo SO pada tanggal YANG SAMA di
jendela H-2..H+2 — alur mingguan NYATA (rekap Deviasi Weekly menumpuk
file mingguan; hitung baru datang di tanggal SETELAH jendela, tanggal
lama tak pernah direvisi) TIDAK PERNAH terpicu → baris MENUNGGU
selamanya padahal resto sudah re-stock-opname. v3.23.51 menutup celah:
SO baru tanggal d ≥ h+3 yang BERBEDA dari anchor (snapshot 'so' kolom
T) → SELESAI "saldo SO rekap Deviasi Weekly berbeda dari snapshot
(SO baru tgl D lama→baru; …)".

§0   Kontrak — anchor 'so' & tanggal 'h' ∈ SNAPSHOT_FIELDS; route
     v3.23.27 _SO_WINDOW_FIELDS utuh (zero-regression kontrak lama).
§1   Core alur mingguan user — flag h=15 (jendela 13..15, tgl 16/17
     belum ada data), minggu berikutnya SO baru tgl 22 = 98 ≠ anchor
     50, dev(15) MASIH −50 di revisi → SELESAI; alasan persis "SO baru
     tgl 22 50→98"; info PIC AUTO · Selisih −50 (dev revisi @H) ·
     Selisih Deviasi 0.
§2   Multi-tanggal — SO baru tgl 18 & 22 keduanya TERDAFTAR di alasan
     ascending "tgl 18 50→55; tgl 22 50→98".
§3   Kontrol saldo SAMA — SO baru tgl 22 == anchor → BUKAN 'berbeda'
     → TETAP MENUNGGU (re-count konfirmasi nilai sama = kondisi flag
     masih berlaku).
§4   Saldo sama + dev==0 + basis konsisten → jalur LAMA 3 "deviasi H
     kini 0" TANPA 'SO baru' (zero-regression jalur lama).
§5   Tepi jendela — (a) SO baru TEPAT h+3 = tgl 18 → terpicu;
     (b) SO di h+2 (tgl 17) dgn snapshot so_p2 "" → domain skip-jujur
     route v3.23.27, BUKAN route baru → MENUNGGU; (c) perubahan
     DALAM jendela (T+1 40→41) + SO baru luar jendela → route v3.23.27
     MENANG dulu (urutan alasan 5 → 6); (d) hanya T+1 berubah →
     alasan jendela murni (tanpa 'SO baru').
§6   Anchor skip jujur — (a) so "" (RADAR tak tercatat) → MENUNGGU;
     (b) so tak ter-parse → MENUNGGU; (c) asal RADAR + so numerik →
     TERPICU (RADAR dalam cakupan).
§7   Anchor 0 — SO baru ≠ 0 → TERPICU "0→98" (saldo muncul dari
     0/tak-tercatat = berbeda — semantik saldo-only/T tanpa hitung).
§8   h None — route baru diam; jalur 4 APA ADANYA (dev ≠ 0 →
     MENUNGGU; semua dev 0 → selesai 'seluruh deviasi' tanpa 'SO
     baru').
§9   Penutupan bulan lalu (tanggal NEGATIF) dikecualikan — SO
     penutupan −30 ≠ anchor TIDAK memicu (kronologis lebih tua dari
     flag).
§10  Epsilon 1e-6 — selisih 1e-6 tak berbeda (MENUNGGU); 2e-6
     berbeda → "tgl 22 50→50.000002".
§11  Zero-regression jalur lama — (a) pasangan hilang → alasan lama
     1; (b) tanpa baris deviasi → alasan lama 2; (c) H tak tercakup
     + semua dev 0 → alasan lama 4 'seluruh deviasi' (SO baru ==
     anchor → route baru diam).
§12  Kolom kerja FU informatif — (a) dev revisi @H berubah → Selisih
     + Selisih Deviasi mengikuti revisi; (b) H tanpa baris deviasi di
     revisi → Selisih/Selisih Deviasi None (jujur tak terverifikasi).
§13  Idempoten + persistensi + listener — run ulang 0 baris baru;
     followup_resolved.json tertulis (PIC AUTO + auto_reason);
     listener terpanggil.
§14  Asal eksklusif — LAPORAN-COM / KOMPARASI / IMPORT tak disentuh.
§15  Snapshot pra-v3.9.6 (tanpa field so_m*/loss_bom) — route baru
     tetap hidup (cukup 'so' + 'h').
§16  Batas rollover bulan (KONSERVATIF terdokumentasi) — flag h=30,
     data bulan baru (penutupan −30 + tgl 2): tanggal 1..3 ≤ h+2
     secara ANGKA → route baru DIAM; dev bulan baru ≠ 0 → MENUNGGU
     (tak ada false-selesai); semua dev 0 → jalur lama 4.

Pemakaian:
    python test_followup_so_new_v32351.py
    # exit 0 = PASS (murni pandas — tanpa display, tanpa Qt/Tk)
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

_PASS = 0
_FAIL = 0


def check(name: str, ok: bool, detail: str = "") -> bool:
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}" + (f" — {detail}" if detail else ""))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1
    return ok


# ---------------------------------------------------------------------------
# Fixture helpers — frame append1 minimal (kolom kontrak auto_resolve).
# ---------------------------------------------------------------------------
def make_df(rows) -> pd.DataFrame:
    """rows: list (barang, resto, jenis, tgl, nilai) → append1 frame."""
    return pd.DataFrame([
        {"Nama Barang": b, "NAMA RESTO": r, "JENIS": j,
         "Tanggal": t, "NILAI": v}
        for b, r, j, t, v in rows
    ])


def snap_base(**over) -> dict:
    """Snapshot DEVIASI GR alur mingguan user: flag di TEPI DATA (h=15,
    tanggal 16/17 BELUM ada rekaman → so_p1/so_p2 "" — leading edge).
    Resto/barang ejaan ASLI (norm v3.11.59 Bug 2)."""
    s = {
        "asal": "DEVIASI GR", "resto": "Resto A",
        "barang": "Ayam Broiler", "satuan": "GR", "aktif": "AKTIF",
        "h": 15, "so": 50.0, "sistem": 100.0, "deviasi": -50.0,
        "cek": "", "so_m2": 40.0, "so_m1": 45.0,
        "so_p1": "", "so_p2": "", "loss_bom": 0.0,
        "barang_app": "", "resto_app": "",
    }
    s.update(over)
    return s


# Data kanonik pasangan (norm: RESTO A × AYAM BROILER).
B, R = "AYAM BROILER", "RESTO A"


def base_rows(**over) -> list:
    """Baris 1.SO jendela 13..15 (PERSIS snapshot — flag di tepi data)
    + saldo/dev @15. Baris tambahan lewat 'extra' (tuple list)."""
    v = {"so13": 40.0, "so14": 45.0, "so15": 50.0,
         "saldo15": 100.0, "dev15": -50.0, "extra": ()}
    v.update(over)
    rows = [
        (B, R, "1.SO", 13, v["so13"]),
        (B, R, "1.SO", 14, v["so14"]),
        (B, R, "1.SO", 15, v["so15"]),
        (B, R, "2.SALDO AKHIR", 15, v["saldo15"]),
        (B, R, "3.DEVIASI", 15, v["dev15"]),
    ]
    rows.extend(v["extra"])
    return rows


def main() -> int:
    import src.business.followup as fu

    # --- isolasi file persist (BOTH path fn + _BASE — pola §11
    # test_followup_so_v32327 / §91 test_ui_redesign): suite TIDAK
    # boleh membaca/menulis followup.json asli folder proyek.
    _tmp_base = Path(tempfile.mkdtemp(prefix="test_fu_so_new_32351_"))
    _orig_base = fu._BASE
    fu._BASE = _tmp_base

    def fresh_store() -> fu.FollowUpStore:
        """Store BARU per seksi — file persist tmp dibersihkan dulu
        supaya load() tak membawa entri resolved seksi sebelumnya."""
        shutil.rmtree(_tmp_base, ignore_errors=True)
        _tmp_base.mkdir(parents=True, exist_ok=True)
        return fu.FollowUpStore()

    print("=" * 64)
    print("  TEST AUTO-RESOLVE FOLLOW UP ROUTE \"SO BARU SETELAH "
          "JENDELA\" (v3.23.51)")
    print("=" * 64)

    # ==============================================================
    # §0 KONTRAK — anchor & kontrak lama utuh
    # ==============================================================
    print("\n§0 Kontrak:")
    check("0.1 anchor 'so' + tanggal 'h' ∈ SNAPSHOT_FIELDS "
          "(input route baru)",
          "so" in fu.SNAPSHOT_FIELDS and "h" in fu.SNAPSHOT_FIELDS,
          f"fields={fu.SNAPSHOT_FIELDS[:9]}")
    check("0.2 kontrak jendela v3.23.27 _SO_WINDOW_FIELDS utuh "
          "(zero-regression kontrak lama)",
          hasattr(fu, "_SO_WINDOW_FIELDS")
          and [lab for lab, _o, _f in fu._SO_WINDOW_FIELDS]
          == list(fu.DATE_COL_IDS))

    # ==============================================================
    # §1 CORE — alur mingguan user: SO baru setelah jendela → SELESAI
    # ==============================================================
    print("\n§1 Core alur mingguan user (SO baru tgl 22 ≠ anchor):")
    store = fresh_store()
    fp1 = "fp§1-weekly"
    store.rows[fp1] = snap_base()
    df1 = make_df(base_rows(extra=[
        (B, R, "1.SO", 22, 98.0),
        (B, R, "2.SALDO AKHIR", 22, 100.0),
        (B, R, "3.DEVIASI", 22, -2.0),
    ]))
    done1 = store.auto_resolve_pending(df1)
    check("1.1 SELESAI + return [(fp, reason)] — dev(15) masih −50 di "
          "revisi pun tetap selesai (sisa anomali = kondisi BARU)",
          [fp for fp, _r in done1] == [fp1], f"done={done1}")
    reason1 = done1[0][1] if done1 else ""
    check("1.2 alasan persis 'saldo SO rekap Deviasi Weekly berbeda "
          "dari snapshot (SO baru tgl 22 50→98)'",
          reason1 == "saldo SO rekap Deviasi Weekly berbeda dari "
                     "snapshot (SO baru tgl 22 50→98)",
          f"reason={reason1!r}")
    info1 = store.resolved.get(fp1, {})
    check("1.3 info PIC=AUTO + auto=True + Selisih==−50 (dev revisi "
          "@H) + Selisih Deviasi==0.0 (round(−50−(−50),6))",
          info1.get("PIC") == "AUTO" and info1.get("auto") is True
          and info1.get("Selisih") == -50.0
          and info1.get("Selisih Deviasi") == 0.0,
          f"info={info1}")
    check("1.4 Cek FU 'AUTO-DONE (…)' + auto_reason == alasan",
          str(info1.get("Cek FU", "")).startswith("AUTO-DONE (")
          and info1.get("auto_reason") == reason1,
          f"cek_fu={info1.get('Cek FU')!r}")

    # ==============================================================
    # §2 MULTI-TANGGAL — semua SO baru terdaftar ascending
    # ==============================================================
    print("\n§2 Multi-tanggal SO baru:")
    store = fresh_store()
    fp2 = "fp§2-multi"
    store.rows[fp2] = snap_base()
    df2 = make_df(base_rows(extra=[
        (B, R, "1.SO", 18, 55.0),
        (B, R, "1.SO", 22, 98.0),
    ]))
    done2 = store.auto_resolve_pending(df2)
    r2 = done2[0][1] if done2 else ""
    check("2.1 alasan memuat SEMUA tanggal berbeda ascending "
          "'tgl 18 50→55; tgl 22 50→98'",
          [fp for fp, _r in done2] == [fp2]
          and r2 == "saldo SO rekap Deviasi Weekly berbeda dari "
                    "snapshot (SO baru tgl 18 50→55; tgl 22 50→98)",
          f"reason={r2!r}")

    # ==============================================================
    # §3 KONTROL — saldo SO baru SAMA dgn anchor → MENUNGGU
    # ==============================================================
    print("\n§3 Kontrol saldo SO baru == anchor:")
    store = fresh_store()
    fp3 = "fp§3-same"
    store.rows[fp3] = snap_base()
    df3 = make_df(base_rows(extra=[(B, R, "1.SO", 22, 50.0)]))
    done3 = store.auto_resolve_pending(df3)
    check("3.1 SO baru tgl 22 == anchor 50 (re-count konfirmasi nilai "
          "sama) + dev ≠ 0 → TIDAK resolved (MENUNGGU)",
          done3 == [] and fp3 not in store.resolved,
          f"done={done3} resolved={sorted(store.resolved)}")

    # ==============================================================
    # §4 SALDO SAMA + dev==0 → JALUR LAMA 3 (zero-regression)
    # ==============================================================
    print("\n§4 Saldo sama + dev==0 + basis konsisten → jalur lama 3:")
    store = fresh_store()
    fp4 = "fp§4-old3"
    store.rows[fp4] = snap_base()
    df4 = make_df(base_rows(dev15=0.0,
                           extra=[(B, R, "1.SO", 22, 50.0)]))
    done4 = store.auto_resolve_pending(df4)
    r4 = done4[0][1] if done4 else ""
    check("4.1 resolved via jalur LAMA 'deviasi H=15 kini 0' — TANPA "
          "'SO baru' (saldo baru == anchor → route baru diam)",
          [fp for fp, _r in done4] == [fp4]
          and "deviasi H=15 kini 0" in r4 and "SO baru" not in r4,
          f"reason={r4!r}")

    # ==============================================================
    # §5 TEPI JENDELA + URUTAN ALASAN (route v3.23.27 dulu)
    # ==============================================================
    print("\n§5 Tepi jendela & urutan alasan:")
    # (a) SO baru TEPAT h+3 (tgl 18) → terpicu
    store = fresh_store()
    fpa = "fp§5a-h+3"
    store.rows[fpa] = snap_base()
    donea = store.auto_resolve_pending(
        make_df(base_rows(extra=[(B, R, "1.SO", 18, 60.0)])))
    ra = donea[0][1] if donea else ""
    check("5a SO baru TEPAT h+3 = tgl 18 50→60 → resolved route baru",
          [fp for fp, _r in donea] == [fpa]
          and "SO baru tgl 18 50→60" in ra, f"reason={ra!r}")
    # (b) SO di h+2 (tgl 17) + snapshot so_p2 "" → domain skip-jujur
    #     route v3.23.27 (bukan route baru) → MENUNGGU
    store = fresh_store()
    fpb = "fp§5b-h+2"
    store.rows[fpb] = snap_base()
    doneb = store.auto_resolve_pending(
        make_df(base_rows(extra=[(B, R, "1.SO", 17, 60.0)])))
    check("5b SO tgl 17 (DALAM jendela, snapshot so_p2 '' tak "
          "diketahui) → BUKAN 'SO baru' → MENUNGGU (skip jujur "
          "v3.23.27 utuh)",
          doneb == [] and fpb not in store.resolved,
          f"done={doneb}")
    # (c) perubahan DALAM jendela (T+1 40→41) + SO baru luar jendela
    #     → route v3.23.27 MENANG (urutan alasan 5 → 6)
    store = fresh_store()
    fpc = "fp§5c-order"
    store.rows[fpc] = snap_base(so_p1=40.0)
    donec = store.auto_resolve_pending(make_df(base_rows(extra=[
        (B, R, "1.SO", 16, 41.0),
        (B, R, "1.SO", 22, 98.0),
    ])))
    rc = donec[0][1] if donec else ""
    check("5c T+1 40→41 (dalam jendela) + SO baru tgl 22 → alasan "
          "route v3.23.27 'T+1 40→41' TANPA 'SO baru' (urutan 5→6)",
          [fp for fp, _r in donec] == [fpc]
          and "T+1 40→41" in rc and "SO baru" not in rc,
          f"reason={rc!r}")
    # (d) hanya T+1 berubah → alasan jendela murni (sanity v3.23.27)
    store = fresh_store()
    fpd = "fp§5d-onlywin"
    store.rows[fpd] = snap_base(so_p1=40.0)
    doned = store.auto_resolve_pending(
        make_df(base_rows(extra=[(B, R, "1.SO", 16, 41.0)])))
    rd = doned[0][1] if doned else ""
    check("5d hanya T+1 40→41 (tanpa SO baru) → resolved 'T+1 40→41' "
          "(perilaku v3.23.27 utuh)",
          [fp for fp, _r in doned] == [fpd]
          and "T+1 40→41" in rd and "SO baru" not in rd,
          f"reason={rd!r}")

    # ==============================================================
    # §6 ANCHOR SKIP JUJUR — "" / tak ter-parse / RADAR
    # ==============================================================
    print("\n§6 Anchor skip jujur:")
    # (a) so "" (RADAR tak tercatat) → MENUNGGU
    store = fresh_store()
    fp6a = "fp§6a-blank"
    store.rows[fp6a] = snap_base(asal="RADAR", so="")
    done6a = store.auto_resolve_pending(
        make_df(base_rows(extra=[(B, R, "1.SO", 22, 98.0)])))
    check("6a so '' (nilai lama tak diketahui) → TIDAK resolved "
          "(skip jujur, tanpa false-positive)",
          done6a == [] and fp6a not in store.resolved,
          f"done={done6a}")
    # (b) so tak ter-parse ("abc") → MENUNGGU
    store = fresh_store()
    fp6b = "fp§6b-parse"
    store.rows[fp6b] = snap_base(so="abc")
    done6b = store.auto_resolve_pending(
        make_df(base_rows(extra=[(B, R, "1.SO", 22, 98.0)])))
    check("6b so 'abc' tak ter-parse → TIDAK resolved (skip jujur)",
          done6b == [] and fp6b not in store.resolved,
          f"done={done6b}")
    # (c) asal RADAR + so numerik → TERPICU (RADAR dalam cakupan)
    store = fresh_store()
    fp6c = "fp§6c-radar"
    store.rows[fp6c] = snap_base(asal="RADAR")
    done6c = store.auto_resolve_pending(
        make_df(base_rows(extra=[(B, R, "1.SO", 22, 98.0)])))
    r6c = done6c[0][1] if done6c else ""
    check("6c asal RADAR + so numerik 50 + SO baru 98 → resolved "
          "'SO baru tgl 22 50→98' (RADAR ikut v3.23.27)",
          [fp for fp, _r in done6c] == [fp6c]
          and "SO baru tgl 22 50→98" in r6c, f"reason={r6c!r}")

    # ==============================================================
    # §7 ANCHOR 0 — saldo muncul dari 0/tak-tercatat = BERBEDA
    # ==============================================================
    print("\n§7 Anchor 0 (pasangan saldo-only / SO-0):")
    store = fresh_store()
    fp7 = "fp§7-zero"
    store.rows[fp7] = snap_base(so=0.0, deviasi=-100.0)
    done7 = store.auto_resolve_pending(
        make_df(base_rows(so15=0.0, dev15=-100.0,
                          extra=[(B, R, "1.SO", 22, 98.0)])))
    r7 = done7[0][1] if done7 else ""
    check("7.1 anchor 0 + SO baru 98 → resolved 'SO baru tgl 22 "
          "0→98' (saldo muncul dari 0/tak-tercatat = berbeda)",
          [fp for fp, _r in done7] == [fp7]
          and "SO baru tgl 22 0→98" in r7, f"reason={r7!r}")

    # ==============================================================
    # §8 h None — route baru diam, jalur 4 APA ADANYA
    # ==============================================================
    print("\n§8 h None:")
    # (a) dev ≠ 0 → MENUNGGU
    store = fresh_store()
    fp8a = "fp§8a-none"
    store.rows[fp8a] = snap_base(h=None)
    done8a = store.auto_resolve_pending(
        make_df(base_rows(extra=[(B, R, "1.SO", 22, 98.0)])))
    check("8a h None + SO baru + dev ≠ 0 → TIDAK resolved (route "
          "baru diam — jalur 4 konservatif)",
          done8a == [] and fp8a not in store.resolved,
          f"done={done8a}")
    # (b) semua dev 0 → jalur lama 4 tanpa 'SO baru'
    store = fresh_store()
    fp8b = "fp§8b-none0"
    store.rows[fp8b] = snap_base(h=None)
    done8b = store.auto_resolve_pending(
        make_df(base_rows(dev15=0.0,
                          extra=[(B, R, "1.SO", 22, 98.0)])))
    r8b = done8b[0][1] if done8b else ""
    check("8b h None + semua dev 0 → jalur LAMA 4 'seluruh deviasi' "
          "TANPA 'SO baru'",
          [fp for fp, _r in done8b] == [fp8b]
          and "seluruh deviasi" in r8b and "SO baru" not in r8b,
          f"reason={r8b!r}")

    # ==============================================================
    # §9 PENUTUPAN BULAN LALU (tanggal NEGATIF) dikecualikan
    # ==============================================================
    print("\n§9 Penutupan bulan lalu (negatif):")
    store = fresh_store()
    fp9 = "fp§9-closing"
    store.rows[fp9] = snap_base()
    done9 = store.auto_resolve_pending(
        make_df(base_rows(extra=[(B, R, "1.SO", -30, 98.0)])))
    check("9.1 1.SO penutupan −30 ≠ anchor → TIDAK memicu route baru "
          "(kronologis lebih tua dari flag) → MENUNGGU",
          done9 == [] and fp9 not in store.resolved,
          f"done={done9}")

    # ==============================================================
    # §10 EPSILON 1e-6 (parity BASIS KONSISTEN / route v3.23.27 —
    # render :g 6-digit; anchor 0 ala §6 v32327 supaya selisih
    # sub-1e-5 TERLIHAT di alasan, bukan terbulat '50→50')
    # ==============================================================
    print("\n§10 Epsilon:")
    store = fresh_store()
    fp10a = "fp§10a-1e6"
    store.rows[fp10a] = snap_base(so=0.0, deviasi=-100.0)
    done10a = store.auto_resolve_pending(
        make_df(base_rows(so15=0.0, dev15=-100.0,
                          extra=[(B, R, "1.SO", 22, 1e-6)])))
    check("10a selisih 1e-6 = tak berbeda → MENUNGGU",
          done10a == [] and fp10a not in store.resolved,
          f"done={done10a}")
    store = fresh_store()
    fp10b = "fp§10b-2e6"
    store.rows[fp10b] = snap_base(so=0.0, deviasi=-100.0)
    done10b = store.auto_resolve_pending(
        make_df(base_rows(so15=0.0, dev15=-100.0,
                          extra=[(B, R, "1.SO", 22, 2e-6)])))
    r10b = done10b[0][1] if done10b else ""
    check("10b selisih 2e-6 = berbeda → resolved (render :g "
          "'tgl 22 0→2e-06' — parity §6 v3.23.27)",
          [fp for fp, _r in done10b] == [fp10b]
          and "tgl 22 0→2e-06" in r10b, f"reason={r10b!r}")

    # ==============================================================
    # §11 ZERO-REGRESSION JALUR LAMA 1 / 2 / 4
    # ==============================================================
    print("\n§11 Zero-regression jalur lama:")
    # (a) pasangan hilang total → alasan lama 1
    store = fresh_store()
    fp11a = "fp§11a-gone"
    store.rows[fp11a] = snap_base()
    done11a = store.auto_resolve_pending(make_df([
        ("BARANG LAIN", R, "1.SO", 15, 10.0),
        ("BARANG LAIN", R, "3.DEVIASI", 15, 0.0),
    ]))
    r11a = done11a[0][1] if done11a else ""
    check("11a pasangan hilang → resolved alasan LAMA 'tidak ada "
          "lagi di data revisi' TANPA 'SO baru'",
          [fp for fp, _r in done11a] == [fp11a]
          and "tidak ada lagi" in r11a and "SO baru" not in r11a,
          f"reason={r11a!r}")
    # (b) tanpa baris deviasi → alasan lama 2 (meski SO baru ada)
    store = fresh_store()
    fp11b = "fp§11b-nodev"
    store.rows[fp11b] = snap_base()
    done11b = store.auto_resolve_pending(make_df([
        (B, R, "1.SO", 13, 40.0),
        (B, R, "1.SO", 14, 45.0),
        (B, R, "1.SO", 15, 50.0),
        (B, R, "1.SO", 22, 98.0),
    ]))
    r11b = done11b[0][1] if done11b else ""
    check("11b pasangan tanpa baris 3.DEVIASI (meski ada SO baru "
          "tgl 22) → resolved alasan LAMA 'tanpa baris deviasi'",
          [fp for fp, _r in done11b] == [fp11b]
          and "tanpa baris deviasi" in r11b and "SO baru" not in r11b,
          f"reason={r11b!r}")
    # (c) H tak tercakup + semua dev 0 + SO baru == anchor → jalur 4
    store = fresh_store()
    fp11c = "fp§11c-old4"
    store.rows[fp11c] = snap_base()
    done11c = store.auto_resolve_pending(make_df([
        (B, R, "1.SO", 20, 50.0),
        (B, R, "1.SO", 21, 50.0),
        (B, R, "1.SO", 22, 50.0),
        (B, R, "3.DEVIASI", 20, 0.0),
        (B, R, "3.DEVIASI", 21, 0.0),
        (B, R, "3.DEVIASI", 22, 0.0),
    ]))
    r11c = done11c[0][1] if done11c else ""
    check("11c H=15 tak tercakup + semua dev 0 + SO baru == anchor → "
          "jalur LAMA 4 'seluruh deviasi' TANPA 'SO baru'",
          [fp for fp, _r in done11c] == [fp11c]
          and "seluruh deviasi" in r11c and "SO baru" not in r11c,
          f"reason={r11c!r}")

    # ==============================================================
    # §12 KOLOM KERJA FU INFORMATIF (Selisih / Selisih Deviasi)
    # ==============================================================
    print("\n§12 Kolom kerja FU informatif:")
    # (a) dev revisi @H berubah → Selisih + Selisih Deviasi ikut
    store = fresh_store()
    fp12a = "fp§12a-devchg"
    store.rows[fp12a] = snap_base()
    done12a = store.auto_resolve_pending(
        make_df(base_rows(dev15=-80.0,
                          extra=[(B, R, "1.SO", 22, 98.0)])))
    info12a = store.resolved.get(fp12a, {})
    check("12a dev revisi @H −80 → Selisih==−80 + Selisih Deviasi=="
          "−30 (round(−80−(−50),6))",
          [fp for fp, _r in done12a] == [fp12a]
          and info12a.get("Selisih") == -80.0
          and info12a.get("Selisih Deviasi") == -30.0,
          f"info={info12a}")
    # (b) H tanpa baris deviasi di revisi → Selisih None (jujur)
    store = fresh_store()
    fp12b = "fp§12b-nodevh"
    store.rows[fp12b] = snap_base()
    done12b = store.auto_resolve_pending(make_df([
        (B, R, "1.SO", 13, 40.0),
        (B, R, "1.SO", 14, 45.0),
        (B, R, "1.SO", 15, 50.0),
        (B, R, "1.SO", 22, 98.0),
        (B, R, "3.DEVIASI", 22, -2.0),
    ]))
    info12b = store.resolved.get(fp12b, {})
    check("12b H=15 tanpa baris deviasi revisi (dev hanya tgl 22) → "
          "SELESAI + Selisih None + Selisih Deviasi None (jujur tak "
          "terverifikasi)",
          [fp for fp, _r in done12b] == [fp12b]
          and info12b.get("Selisih") is None
          and info12b.get("Selisih Deviasi") is None,
          f"info={info12b}")

    # ==============================================================
    # §13 IDEMPOTEN + PERSISTENSI + LISTENER (patch path level modul)
    # ==============================================================
    print("\n§13 Idempoten + persistensi + listener:")
    _tmp13 = Path(tempfile.mkdtemp(prefix="test_fu_so_new_32351_p13_"))
    _fu_p13 = _tmp13 / "followup.json"
    _res_p13 = _tmp13 / "followup_resolved.json"
    _orig_fp13, _orig_rp13 = fu.followup_path, fu.resolved_path
    fu.followup_path = lambda: _fu_p13       # type: ignore[assignment]
    fu.resolved_path = lambda: _res_p13     # type: ignore[assignment]
    try:
        store = fu.FollowUpStore()           # load() dari tmp (kosong)
        fp13 = "fp§13-persist"
        store.rows[fp13] = snap_base()
        fired13 = []
        store.add_listener(lambda s: fired13.append(1))
        df13 = make_df(base_rows(extra=[(B, R, "1.SO", 22, 98.0)]))
        done13 = store.auto_resolve_pending(df13)
        check("13.1 return [(fp, reason)] + listener terpanggil",
              [fp for fp, _r in done13] == [fp13]
              and len(fired13) == 1,
              f"done={done13} fired={len(fired13)}")
        rerun13 = store.auto_resolve_pending(df13)
        check("13.2 idempoten — run ulang data sama = 0 baris baru",
              rerun13 == [], f"got={rerun13}")
        ok_file13 = _res_p13.exists()
        data13 = {}
        if ok_file13:
            try:
                data13 = json.loads(_res_p13.read_text(encoding="utf-8"))
            except Exception:  # pragma: no cover — defensive
                ok_file13 = False
        rows13 = (data13.get("rows", {})
                  if isinstance(data13, dict) else {})
        check("13.3 followup_resolved.json tertulis berisi fp + PIC "
              "'AUTO' + auto_reason 'SO baru'",
              ok_file13 and rows13.get(fp13, {}).get("PIC") == "AUTO"
              and "SO baru" in str(rows13.get(fp13, {})
                                        .get("auto_reason", "")),
              f"rows={list(rows13)}")
    finally:
        fu.followup_path = _orig_fp13       # type: ignore[assignment]
        fu.resolved_path = _orig_rp13       # type: ignore[assignment]
        shutil.rmtree(_tmp13, ignore_errors=True)

    # ==============================================================
    # §14 ASAL EKSKLUSIF — LAPORAN-COM / KOMPARASI / IMPORT
    # ==============================================================
    print("\n§14 Asal eksklusif:")
    store = fresh_store()
    fp14a = "fp§14a-com"
    fp14b = "fp§14b-komp"
    fp14c = "fp§14c-import"
    store.rows[fp14a] = snap_base(asal="LAPORAN-COM X")
    store.rows[fp14b] = snap_base(asal="KOMPARASI Y")
    store.rows[fp14c] = snap_base(asal="IMPORT")
    done14 = store.auto_resolve_pending(
        make_df(base_rows(extra=[(B, R, "1.SO", 22, 98.0)])))
    check("14.1 LAPORAN-COM/KOMPARASI/IMPORT + SO baru + dev≠0 → "
          "TIDAK disentuh",
          done14 == []
          and not {fp14a, fp14b, fp14c} & set(store.resolved),
          f"done={done14} resolved={sorted(store.resolved)}")

    # ==============================================================
    # §15 SNAPSHOT PRA-v3.9.6 (tanpa field so_m*/loss_bom)
    # ==============================================================
    print("\n§15 Snapshot pra-v3.9.6:")
    store = fresh_store()
    fp15 = "fp§15-legacy"
    store.rows[fp15] = {
        "asal": "DEVIASI GR", "resto": "Resto A",
        "barang": "Ayam Broiler", "satuan": "GR", "aktif": "AKTIF",
        "h": 15, "so": 50.0, "sistem": 100.0, "deviasi": -50.0,
        "cek": "",
    }
    done15 = store.auto_resolve_pending(
        make_df(base_rows(extra=[(B, R, "1.SO", 22, 98.0)])))
    r15 = done15[0][1] if done15 else ""
    check("15.1 snapshot tanpa so_m*/loss_bom + SO baru tgl 22 → "
          "resolved route baru (cukup anchor 'so' + 'h')",
          [fp for fp, _r in done15] == [fp15]
          and "SO baru tgl 22 50→98" in r15, f"reason={r15!r}")

    # ==============================================================
    # §16 BATAS ROLLOVER BULAN (konservatif terdokumentasi)
    # ==============================================================
    print("\n§16 Batas rollover bulan (konservatif):")
    # (a) flag h=30; data bulan baru = penutupan −30 + tgl 2; dev
    #     bulan baru ≠ 0 → MENUNGGU (tanggal 1..3 ≤ h+2 secara angka —
    #     route baru DIAM; tak ada false-selesai)
    store = fresh_store()
    fp16a = "fp§16a-roll"
    store.rows[fp16a] = snap_base(
        h=30, so_m2=45.0, so_m1=48.0, so_p1="", so_p2="")
    done16a = store.auto_resolve_pending(make_df([
        (B, R, "1.SO", -30, 50.0),
        (B, R, "1.SO", 2, 98.0),
        (B, R, "2.SALDO AKHIR", 2, 100.0),
        (B, R, "3.DEVIASI", 2, -2.0),
    ]))
    check("16a rollover bulan + dev baru ≠ 0 → TIDAK resolved "
          "(route baru konservatif diam — tanggal bulan-baru ≤ h+2 "
          "angka; resolusi via jalur 2/4/manual)",
          done16a == [] and fp16a not in store.resolved,
          f"done={done16a}")
    # (b) sama tapi SEMUA dev bulan baru == 0 → jalur LAMA 4
    store = fresh_store()
    fp16b = "fp§16b-roll0"
    store.rows[fp16b] = snap_base(
        h=30, so_m2=45.0, so_m1=48.0, so_p1="", so_p2="")
    done16b = store.auto_resolve_pending(make_df([
        (B, R, "1.SO", -30, 50.0),
        (B, R, "1.SO", 2, 98.0),
        (B, R, "2.SALDO AKHIR", 2, 100.0),
        (B, R, "3.DEVIASI", 2, 0.0),
    ]))
    r16b = done16b[0][1] if done16b else ""
    check("16b rollover bulan + semua dev 0 → jalur LAMA 4 'seluruh "
          "deviasi' TANPA 'SO baru'",
          [fp for fp, _r in done16b] == [fp16b]
          and "seluruh deviasi" in r16b and "SO baru" not in r16b,
          f"reason={r16b!r}")

    # --- cleanup isolasi -------------------------------------------
    fu._BASE = _orig_base
    shutil.rmtree(_tmp_base, ignore_errors=True)

    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL")
    if _FAIL == 0:
        print("  SEMUA TES AUTO-RESOLVE SO BARU SETELAH JENDELA "
              "v3.23.51 LULUS ✓")
    print("=" * 64)
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
