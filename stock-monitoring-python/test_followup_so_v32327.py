"""test_followup_so_v32327.py — REGRESI v3.23.27.

Gate permanen ROUTE "SALDO SO BERBEDA" auto-resolve follow up (user:
"pada tab follow up gak bisa detect kalo follow up nya sudah selesai?
selesai dalam arti misal nilai saldo so pada folder deviasi weekly
berbeda itu sudah bisa dianggap selesai. kerjakan dan cari ide dan push
to repo stock monitoring"):

§0   Kontrak — _SO_WINDOW_FIELDS ada; label parity DATE_COL_IDS;
     offset parity DATE_COL_OFFSETS; semua field ∈ SNAPSHOT_FIELDS.
§1   Core — saldo SO revisi @25 berbeda (30→45) + jendela lain sama →
     SELESAI; alasan "saldo SO rekap Deviasi Weekly berbeda dari
     snapshot (T 30→45)"; info PIC AUTO · auto · Selisih -55 ·
     Selisih Deviasi 15; return [(fp, reason)].
§2   Kontrol tanpa perubahan — revisi identik snapshot + dev ≠ 0 →
     TIDAK resolved (MENUNGGU); resolved tetap kosong.
§3   Regresi jalur lama — SO tak berubah + dev==0 + basis konsisten →
     resolved via jalur LAMA (alasan "deviasi H=25 kini 0", TANPA
     "saldo SO") — zero-regression.
§4   Tepi jendela — (a) hanya T+1 berubah → "T+1 40→41"; (b) hanya
     T-2 berubah → "T-2 10→11"; (c) h==1: T-1 dipetakan ke tanggal
     PENUTUPAN (−30), T-2 artifisial di-skip (revisi tetap memuat
     1.SO@−1=7 ≠ 0 artifisial → cek skip DISKRIMINATIF); (d) h==2:
     T-2 dipetakan ke penutupan (tak berubah) → hanya "T" di alasan.
§5   Tanggal absen — T+2 absen di revisi ≠ 'berbeda' (MENUNGGU);
     H tak tercakup + semua dev 0 → jalur LAMA 4 "seluruh deviasi"
     (tanpa "saldo SO").
§6   Epsilon 1e-6 — selisih 1e-6 = tak berbeda (MENUNGGU); 2e-6 =
     berbeda → resolved "T 0→2e-06" (render :g).
§7   Snapshot pra-v3.9.6 tanpa field so_m*/loss_bom — field absen
     di-skip; so tak berubah → MENUNGGU; so berubah → hanya "T".
§8   RADAR kini diproses — (a) so numerik berbeda → resolved;
     (b) so=""/so_p1="" (tanggal tak tercatat) di-skip → TIDAK
     resolved (tanpa false-positive); (c) dev==0 + basis konsisten →
     resolved jalur lama 3 (RADAR masuk cakupan).
§9   Asal eksklusif — LAPORAN-COM / KOMPARASI / IMPORT tak disentuh.
§10  Idempoten — entri yang sudah resolved tak diproses ulang (info
     identik, tak masuk return).
§11  Persistensi + notify — followup_resolved.json tertulis (PIC
     AUTO), listener terpanggil, return benar (patch path level
     modul).
§12  Duplikat baris 1.SO — Σ (20+25=45) via _agg_map vs snapshot 30
     → berbeda → resolved (semantik sum parity).

Pemakaian:
    python test_followup_so_v32327.py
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
    """Snapshot DEVIASI GR standar (resto/barang ejaan ASLI — norm
    v3.11.59 Bug 2: 'Resto A'/'Ayam Broiler' vs data kanonik)."""
    s = {
        "asal": "DEVIASI GR", "resto": "Resto A",
        "barang": "Ayam Broiler", "satuan": "GR", "aktif": "AKTIF",
        "h": 25, "so": 30.0, "sistem": 100.0, "deviasi": -70.0,
        "cek": "", "so_m2": 10.0, "so_m1": 20.0,
        "so_p1": 40.0, "so_p2": 50.0, "loss_bom": 0.0,
        "barang_app": "", "resto_app": "",
    }
    s.update(over)
    return s


# Data kanonik pasangan (norm: RESTO A × AYAM BROILER).
B, R = "AYAM BROILER", "RESTO A"


def window_rows(**over) -> list:
    """Baris 1.SO jendela 23..27 (default sama persis snapshot) +
    baris 2.SALDO AKHIR/3.DEVIASI @25 — override via 'so23'..'so27',
    'saldo25', 'dev25'."""
    v = {"so23": 10.0, "so24": 20.0, "so25": 30.0, "so26": 40.0,
         "so27": 50.0, "saldo25": 100.0, "dev25": -70.0}
    v.update(over)
    return [
        (B, R, "1.SO", 23, v["so23"]),
        (B, R, "1.SO", 24, v["so24"]),
        (B, R, "1.SO", 25, v["so25"]),
        (B, R, "1.SO", 26, v["so26"]),
        (B, R, "1.SO", 27, v["so27"]),
        (B, R, "2.SALDO AKHIR", 25, v["saldo25"]),
        (B, R, "3.DEVIASI", 25, v["dev25"]),
    ]


def main() -> int:
    import src.business.followup as fu

    # --- isolasi file persist (BOTH path fn + _BASE — pola §91
    # test_ui_redesign / test_filter_check_hl_v32326): suite TIDAK
    # boleh membaca/menulis followup.json asli folder proyek.
    _tmp_base = Path(tempfile.mkdtemp(prefix="test_fu_so_v32327_"))
    _orig_base = fu._BASE
    fu._BASE = _tmp_base

    def fresh_store() -> fu.FollowUpStore:
        """Store BARU per seksi — file persist tmp dibersihkan dulu
        supaya load() tak membawa entri resolved seksi sebelumnya
        (auto_resolve menulis followup_resolved.json tiap kali done)."""
        shutil.rmtree(_tmp_base, ignore_errors=True)
        _tmp_base.mkdir(parents=True, exist_ok=True)
        return fu.FollowUpStore()

    print("=" * 64)
    print("  TEST AUTO-RESOLVE FOLLOW UP ROUTE \"SALDO SO BERBEDA\" (v3.23.27)")
    print("=" * 64)

    # ==============================================================
    # §0 KONTRAK _SO_WINDOW_FIELDS
    # ==============================================================
    print("\n§0 Kontrak _SO_WINDOW_FIELDS:")
    check("0.1 konstanta _SO_WINDOW_FIELDS ada",
          hasattr(fu, "_SO_WINDOW_FIELDS"),
          f"tipe={type(getattr(fu, '_SO_WINDOW_FIELDS', None)).__name__}")
    fields = getattr(fu, "_SO_WINDOW_FIELDS", ())
    labels = [lab for lab, _off, _f in fields]
    check("0.2 label parity DATE_COL_IDS",
          labels == list(fu.DATE_COL_IDS), f"labels={labels}")
    offs = {lab: off for lab, off, _f in fields}
    check("0.3 offset parity DATE_COL_OFFSETS",
          offs == dict(fu.DATE_COL_OFFSETS), f"offs={offs}")
    check("0.4 semua field snapshot ∈ SNAPSHOT_FIELDS",
          all(f in fu.SNAPSHOT_FIELDS for _lab, _off, f in fields),
          f"fields={[f for _l, _o, f in fields]}")

    # ==============================================================
    # §1 CORE — saldo SO revisi berbeda → SELESAI
    # ==============================================================
    print("\n§1 Core — saldo SO berbeda → SELESAI:")
    store = fresh_store()
    snap = snap_base()
    fp1 = "fp§1-core"
    store.rows[fp1] = dict(snap)
    df1 = make_df(window_rows(so25=45.0, dev25=-55.0, saldo25=100.0))
    done1 = store.auto_resolve_pending(df1)
    check("1.1 resolved + return [(fp, reason)]",
          [fp for fp, _r in done1] == [fp1], f"done={done1}")
    reason1 = done1[0][1] if done1 else ""
    check("1.2 alasan persis 'saldo SO rekap Deviasi Weekly berbeda "
          "dari snapshot (T 30→45)'",
          reason1 == "saldo SO rekap Deviasi Weekly berbeda dari "
                     "snapshot (T 30→45)", f"reason={reason1!r}")
    info1 = store.resolved.get(fp1, {})
    check("1.3 info PIC=AUTO + auto=True + Selisih==-55 (dev revisi) "
          "+ Selisih Deviasi==15.0 (round(-55-(-70),6))",
          info1.get("PIC") == "AUTO" and info1.get("auto") is True
          and info1.get("Selisih") == -55.0
          and info1.get("Selisih Deviasi") == 15.0,
          f"info={info1}")
    check("1.4 Cek FU 'AUTO-DONE (…)' + auto_reason == alasan",
          str(info1.get("Cek FU", "")).startswith("AUTO-DONE (")
          and info1.get("auto_reason") == reason1,
          f"cek_fu={info1.get('Cek FU')!r}")

    # ==============================================================
    # §2 KONTROL — revisi identik snapshot → TETAP MENUNGGU
    # ==============================================================
    print("\n§2 Kontrol tanpa perubahan:")
    store = fresh_store()
    fp2 = "fp§2-nochange"
    store.rows[fp2] = snap_base()
    df2 = make_df(window_rows())   # 1.SO 23..27 == snapshot, dev -70 ≠ 0
    done2 = store.auto_resolve_pending(df2)
    check("2.1 saldo SO sama + dev ≠ 0 → TIDAK resolved (MENUNGGU)",
          done2 == [] and fp2 not in store.resolved,
          f"done={done2} resolved={sorted(store.resolved)}")
    check("2.2 store.resolved tetap kosong",
          store.resolved == {} and store.resolved_count() == 0,
          f"resolved={store.resolved}")

    # ==============================================================
    # §3 REGRESI JALUR LAMA — SO tak berubah + dev==0 + basis konsisten
    # ==============================================================
    print("\n§3 Regresi jalur lama (zero-regression):")
    store = fresh_store()
    fp3 = "fp§3-oldroute"
    store.rows[fp3] = snap_base()   # so=30 · sistem=100 · dev=-70
    df3 = make_df([
        (B, R, "1.SO", 25, 30.0),          # == snapshot so → tak berbeda
        (B, R, "2.SALDO AKHIR", 25, 100.0),  # == snapshot sistem (basis)
        (B, R, "3.DEVIASI", 25, 0.0),        # dev revisi == 0
    ])
    done3 = store.auto_resolve_pending(df3)
    reason3 = done3[0][1] if done3 else ""
    check("3.1 SO tak berubah + dev==0 + basis konsisten → resolved "
          "via jalur LAMA",
          [fp for fp, _r in done3] == [fp3], f"done={done3}")
    check("3.2 alasan jalur lama 'deviasi H=25 kini 0' — TANPA 'saldo SO'",
          "deviasi H=25 kini 0" in reason3
          and "saldo SO" not in reason3, f"reason={reason3!r}")

    # ==============================================================
    # §4 TEPI JENDELA
    # ==============================================================
    print("\n§4 Tepi jendela H-2..H+2:")
    # (a) hanya T+1 berubah 40→41
    store = fresh_store()
    fpa = "fp§4a-tp1"
    store.rows[fpa] = snap_base()
    donea = store.auto_resolve_pending(make_df(window_rows(so26=41.0)))
    ra = donea[0][1] if donea else ""
    check("4a hanya 1.SO@26 berubah 40→41 → resolved dgn 'T+1 40→41'",
          [fp for fp, _r in donea] == [fpa] and "T+1 40→41" in ra,
          f"reason={ra!r}")
    # (b) hanya T-2 berubah 10→11
    store = fresh_store()
    fpb = "fp§4b-tm2"
    store.rows[fpb] = snap_base()
    doneb = store.auto_resolve_pending(make_df(window_rows(so23=11.0)))
    rb = doneb[0][1] if doneb else ""
    check("4b hanya 1.SO@23 berubah 10→11 → resolved dgn 'T-2 10→11'",
          [fp for fp, _r in doneb] == [fpb] and "T-2 10→11" in rb,
          f"reason={rb!r}")
    # (c) h==1 — T-1 dipetakan ke PENUTUPAN (d 0 → kunci −30); T-2 h==1
    #     artifisial (np.zeros) di-skip
    store = fresh_store()
    fpc = "fp§4c-h1"
    store.rows[fpc] = snap_base(h=1, so=30.0, so_m2=0.0, so_m1=20.0,
                                so_p1=40.0, so_p2=50.0)
    dfc = make_df([
        (B, R, "1.SO", -30, 25.0),     # penutupan bulan lalu (kunci -30)
        (B, R, "1.SO", -1, 7.0),       # T-2 saat h==1 (tgl −1) — 7 ≠ so_m2
                                      # artifisial 0 → cek 4c.2 DISKRIMINATIF
                                      # (tanpa guard → "T-2 0→7" muncul)
        (B, R, "3.DEVIASI", 5, -3.0),  # pasangan punya baris deviasi
    ])
    donec = store.auto_resolve_pending(dfc)
    rc = donec[0][1] if donec else ""
    check("4c h==1: closing −30 berubah 20→25 → resolved 'T-1 20→25'",
          [fp for fp, _r in donec] == [fpc] and "T-1 20→25" in rc,
          f"reason={rc!r}")
    check("4c T-2 h==1 (so_m2 artifisial 0) di-skip meski revisi ada "
          "1.SO@−1=7 — 'T-2' TIDAK di alasan",
          "T-2" not in rc, f"reason={rc!r}")
    # (d) h==2 — T-2 dipetakan ke closing (d 0 → −30, tak berubah);
    #     perubahan di T (tgl 2) saja
    store = fresh_store()
    fpd = "fp§4d-h2"
    store.rows[fpd] = snap_base(h=2, so=30.0, so_m2=10.0, so_m1=20.0,
                                so_p1=40.0, so_p2=50.0)
    dfd = make_df([
        (B, R, "1.SO", -30, 10.0),   # closing — sama dgn snapshot so_m2
        (B, R, "1.SO", 1, 20.0),     # T-1 — sama
        (B, R, "1.SO", 2, 45.0),     # T — BERUBAH 30→45
        (B, R, "1.SO", 3, 40.0),     # T+1 — sama
        (B, R, "1.SO", 4, 50.0),     # T+2 — sama
        (B, R, "3.DEVIASI", 2, -25.0),
    ])
    doned = store.auto_resolve_pending(dfd)
    rd = doned[0][1] if doned else ""
    check("4d h==2: closing tak berubah → hanya 'T' di alasan "
          "('T 30→45', TANPA 'T-2')",
          [fp for fp, _r in doned] == [fpd] and "T 30→45" in rd
          and "T-2" not in rd, f"reason={rd!r}")

    # ==============================================================
    # §5 TANGGAL ABSEN di revisi (absen ≠ berbeda)
    # ==============================================================
    print("\n§5 Tanggal absen di revisi:")
    store = fresh_store()
    fp5 = "fp§5-absent"
    store.rows[fp5] = snap_base()   # so_p2=50 (T+2 @27)
    df5 = make_df([                  # revisi TANPA baris 1.SO @27
        (B, R, "1.SO", 23, 10.0),
        (B, R, "1.SO", 24, 20.0),
        (B, R, "1.SO", 25, 30.0),
        (B, R, "1.SO", 26, 40.0),
        (B, R, "3.DEVIASI", 25, -70.0),   # dev ≠ 0
    ])
    done5 = store.auto_resolve_pending(df5)
    check("5.1 T+2 absen di revisi ≠ 'berbeda' → MENUNGGU (jalur SO "
          "tak terpicu; dev ≠ 0)",
          done5 == [] and fp5 not in store.resolved,
          f"done={done5}")
    # H tak tercakup 3.DEVIASI + semua dev pasangan 0 → jalur LAMA 4
    store = fresh_store()
    fp5b = "fp§5b-route4"
    store.rows[fp5b] = snap_base()
    df5b = make_df([
        (B, R, "1.SO", 25, 30.0),     # T — sama dgn snapshot (tak berbeda)
        (B, R, "3.DEVIASI", 10, 0.0),   # H=25 tak tercakup; semua dev 0
        (B, R, "3.DEVIASI", 20, 0.0),
    ])
    done5b = store.auto_resolve_pending(df5b)
    r5b = done5b[0][1] if done5b else ""
    check("5.2 H tak tercakup + semua dev 0 → resolved jalur LAMA 4 "
          "'seluruh deviasi' — TANPA 'saldo SO'",
          [fp for fp, _r in done5b] == [fp5b]
          and "seluruh deviasi" in r5b and "saldo SO" not in r5b,
          f"reason={r5b!r}")

    # ==============================================================
    # §6 EPSILON 1e-6
    # ==============================================================
    print("\n§6 Epsilon 1e-6:")
    store = fresh_store()
    fp6 = "fp§6-eps"
    store.rows[fp6] = snap_base(so=0.0)
    df6 = make_df([
        (B, R, "1.SO", 25, 1e-6),     # |0 - 1e-6| NOT > 1e-6 → tak beda
        (B, R, "3.DEVIASI", 25, -70.0),
    ])
    done6 = store.auto_resolve_pending(df6)
    check("6.1 selisih 1e-6 = TIDAK berbeda → MENUNGGU (dev ≠ 0)",
          done6 == [] and fp6 not in store.resolved, f"done={done6}")
    store = fresh_store()
    fp6b = "fp§6b-eps"
    store.rows[fp6b] = snap_base(so=0.0)
    df6b = make_df([
        (B, R, "1.SO", 25, 2e-6),     # |0 - 2e-6| > 1e-6 → berbeda
        (B, R, "3.DEVIASI", 25, -70.0),
    ])
    done6b = store.auto_resolve_pending(df6b)
    r6b = done6b[0][1] if done6b else ""
    _g_render = f"{2e-6:g}"
    check(f"6.2 selisih 2e-6 = berbeda → resolved 'T 0→{_g_render}' "
          "(render :g)",
          [fp for fp, _r in done6b] == [fp6b]
          and f"T 0→{_g_render}" in r6b,
          f"reason={r6b!r} :g={_g_render!r}")

    # ==============================================================
    # §7 SNAPSHOT PRA-v3.9.6 (tanpa field so_m*/loss_bom)
    # ==============================================================
    print("\n§7 Snapshot pra-v3.9.6 (field tanggal absen):")
    old_snap = {
        "asal": "DEVIASI GR", "resto": "Resto A",
        "barang": "Ayam Broiler", "satuan": "GR", "aktif": "AKTIF",
        "h": 25, "so": 30.0, "sistem": 100.0, "deviasi": -70.0,
        "cek": "",
    }
    check("7.0 fixture: snapshot TANPA key so_m2/so_m1/so_p1/so_p2/"
          "loss_bom (pra-v3.9.6)",
          not any(k in old_snap for k in
                  ("so_m2", "so_m1", "so_p1", "so_p2", "loss_bom")))
    store = fresh_store()
    fp7 = "fp§7-oldsnap"
    store.rows[fp7] = dict(old_snap)
    done7 = store.auto_resolve_pending(make_df(window_rows()))
    check("7.1 field absen di-skip + so tak berubah + dev ≠ 0 → "
          "MENUNGGU",
          done7 == [] and fp7 not in store.resolved, f"done={done7}")
    store = fresh_store()
    fp7b = "fp§7b-oldsnap"
    store.rows[fp7b] = dict(old_snap)
    done7b = store.auto_resolve_pending(
        make_df(window_rows(so25=45.0, dev25=-55.0)))
    r7b = done7b[0][1] if done7b else ""
    check("7.2 so berubah → resolved dgn HANYA 'T' di alasan (field "
          "absen tak dihitung)",
          [fp for fp, _r in done7b] == [fp7b]
          and r7b == "saldo SO rekap Deviasi Weekly berbeda dari "
                     "snapshot (T 30→45)",
          f"reason={r7b!r}")

    # ==============================================================
    # §8 RADAR kini diproses
    # ==============================================================
    print("\n§8 RADAR:")
    # (a) so numerik berbeda → resolved
    store = fresh_store()
    fp8 = "fp§8-radar"
    store.rows[fp8] = snap_base(asal="RADAR")
    done8 = store.auto_resolve_pending(make_df(window_rows(so25=45.0)))
    r8 = done8[0][1] if done8 else ""
    check("8a RADAR so=30 numerik, revisi 1.SO@25=45, dev ≠ 0 → "
          "resolved 'T 30→45'",
          [fp for fp, _r in done8] == [fp8] and "T 30→45" in r8,
          f"reason={r8!r}")
    # (b) so=""/so_p1="" (RADAR: tanggal tak tercatat) → skip, bukan 0
    store = fresh_store()
    fp8b = "fp§8b-radar-blank"
    store.rows[fp8b] = snap_base(asal="RADAR", so="", so_p1="")
    df8b = make_df([
        (B, R, "1.SO", 23, 10.0),
        (B, R, "1.SO", 24, 20.0),
        (B, R, "1.SO", 25, 99.0),    # ada di revisi — tapi snap "" = ???
        (B, R, "1.SO", 26, 88.0),    # idem so_p1 ""
        (B, R, "1.SO", 27, 50.0),
        (B, R, "3.DEVIASI", 25, -70.0),
    ])
    done8b = store.auto_resolve_pending(df8b)
    check("8b RADAR so=\"\"/so_p1=\"\" (tanggal tak tercatat) di-skip "
          "→ TIDAK resolved (tanpa false-positive)",
          done8b == [] and fp8b not in store.resolved,
          f"done={done8b}")
    # (c) RADAR dev==0 + basis konsisten → resolved jalur lama 3
    store = fresh_store()
    fp8c = "fp§8c-radar-dev0"
    store.rows[fp8c] = snap_base(asal="RADAR")   # sistem=100
    df8c = make_df([
        (B, R, "1.SO", 25, 30.0),          # == snap so → SO tak berbeda
        (B, R, "2.SALDO AKHIR", 25, 100.0),  # == snap sistem
        (B, R, "3.DEVIASI", 25, 0.0),
    ])
    done8c = store.auto_resolve_pending(df8c)
    r8c = done8c[0][1] if done8c else ""
    check("8c RADAR dev==0 + snap sistem == Σ2.SALDO AKHIR@25 → "
          "resolved jalur LAMA 3 ('deviasi H=25 kini 0')",
          [fp for fp, _r in done8c] == [fp8c]
          and "deviasi H=25 kini 0" in r8c and "saldo SO" not in r8c,
          f"reason={r8c!r}")

    # ==============================================================
    # §9 ASAL EKSKLUSIF (LAPORAN-COM / KOMPARASI / IMPORT)
    # ==============================================================
    print("\n§9 Asal eksklusif:")
    store = fresh_store()
    fp9a = "fp§9a-com"
    fp9b = "fp§9b-komp"
    fp9c = "fp§9c-import"
    store.rows[fp9a] = snap_base(asal="LAPORAN-COM X")
    store.rows[fp9b] = snap_base(asal="KOMPARASI Y")
    store.rows[fp9c] = snap_base(asal="IMPORT")
    done9 = store.auto_resolve_pending(
        make_df(window_rows(so25=99.0)))   # saldo SO berbeda + dev ≠ 0
    check("9.1 LAPORAN-COM/KOMPARASI/IMPORT + saldo SO berbeda + dev≠0 "
          "→ TIDAK disentuh",
          done9 == []
          and not {fp9a, fp9b, fp9c} & set(store.resolved),
          f"done={done9} resolved={sorted(store.resolved)}")

    # ==============================================================
    # §10 IDEMPOTEN — entri sudah resolved tak diproses ulang
    # ==============================================================
    print("\n§10 Idempoten:")
    store = fresh_store()
    fp10 = "fp§10-done"
    custom = {"PIC": "BUDI", "Cek FU": "Selesai manual", "ts": "t0"}
    store.rows[fp10] = snap_base()
    store.resolved[fp10] = dict(custom)
    fp10b = "fp§10b-pending"
    store.rows[fp10b] = snap_base()
    done10 = store.auto_resolve_pending(
        make_df(window_rows(so25=45.0)))
    check("10.1 entri pre-resolved tak masuk return; pending lain "
          "tetap diproses",
          [fp for fp, _r in done10] == [fp10b], f"done={done10}")
    check("10.2 info custom entri pre-resolved IDENTIK (tak tersentuh)",
          store.resolved.get(fp10) == custom,
          f"info={store.resolved.get(fp10)}")

    # ==============================================================
    # §11 PERSISTENSI + NOTIFY (patch path level modul)
    # ==============================================================
    print("\n§11 Persistensi followup_resolved.json + listener:")
    _tmp11 = Path(tempfile.mkdtemp(prefix="test_fu_so_v32327_p11_"))
    _fu_p, _res_p = _tmp11 / "followup.json", _tmp11 / "followup_resolved.json"
    _orig_fp_fn, _orig_rp_fn = fu.followup_path, fu.resolved_path
    fu.followup_path = lambda: _fu_p       # type: ignore[assignment]
    fu.resolved_path = lambda: _res_p      # type: ignore[assignment]
    try:
        store = fu.FollowUpStore()         # load() dari tmp (kosong)
        check("11.1 store baru memuat dari tmp (kosong)",
              not store.rows and not store.resolved)
        fp11 = "fp§11-persist"
        store.rows[fp11] = snap_base()
        fired = []
        store.add_listener(lambda s: fired.append(1))
        done11 = store.auto_resolve_pending(
            make_df(window_rows(so25=45.0)))
        ok_ret = [fp for fp, _r in done11] == [fp11]
        check("11.2 return benar [(fp, reason)]", ok_ret,
              f"done={done11}")
        check("11.3 listener _notify terpanggil (counter +1)",
              len(fired) == 1, f"fired={len(fired)}")
        ok_file = _res_p.exists()
        data11 = {}
        if ok_file:
            try:
                data11 = json.loads(_res_p.read_text(encoding="utf-8"))
            except Exception as e:  # pragma: no cover — defensive
                ok_file = False
                data11 = {"err": str(e)}
        rows11 = data11.get("rows", {}) if isinstance(data11, dict) else {}
        check("11.4 followup_resolved.json tertulis berisi fp + "
              "PIC 'AUTO'",
              ok_file and fp11 in rows11
              and rows11.get(fp11, {}).get("PIC") == "AUTO",
              f"rows={list(rows11)}")
        check("11.5 alasan tersimpan di file (auto_reason)",
              "saldo SO" in str(rows11.get(fp11, {}).get("auto_reason",
                                                          "")),
              f"reason={rows11.get(fp11, {}).get('auto_reason')!r}")
    finally:
        fu.followup_path = _orig_fp_fn     # type: ignore[assignment]
        fu.resolved_path = _orig_rp_fn     # type: ignore[assignment]
        shutil.rmtree(_tmp11, ignore_errors=True)

    # ==============================================================
    # §12 DUPLIKAT baris 1.SO — semantik Σ (_agg_map)
    # ==============================================================
    print("\n§12 Duplikat baris 1.SO (semantik Σ):")
    store = fresh_store()
    fp12 = "fp§12-dup"
    store.rows[fp12] = snap_base()
    df12 = make_df([
        (B, R, "1.SO", 25, 20.0),    # duplikat pasangan+tanggal…
        (B, R, "1.SO", 25, 25.0),    # …Σ = 45 (via _agg_map groupby-sum)
        (B, R, "3.DEVIASI", 25, -70.0),
    ])
    done12 = store.auto_resolve_pending(df12)
    r12 = done12[0][1] if done12 else ""
    check("12.1 dua baris 1.SO @25 (20+25=Σ45) vs snapshot so=30 → "
          "berbeda → resolved 'T 30→45'",
          [fp for fp, _r in done12] == [fp12] and "T 30→45" in r12,
          f"reason={r12!r}")

    # --- cleanup isolasi -------------------------------------------
    fu._BASE = _orig_base
    shutil.rmtree(_tmp_base, ignore_errors=True)

    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL")
    if _FAIL == 0:
        print("  SEMUA TES AUTO-RESOLVE SALDO SO v3.23.27 LULUS ✓")
    print("=" * 64)
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
