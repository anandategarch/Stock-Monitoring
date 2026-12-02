"""business/ — BUSINESS ENGINE NETRAL (v3.23.0 — DECOUPLING P1).

Lapisan komputasi murni Stock Monitoring: pandas/numpy/stdlib TANPA
import tkinter dan TANPA widget Qt — dipakai BERSAMA oleh:

- UI PySide6 produksi (``src/ui_qt`` — jalur produksi v3.22.0), dan
- UI Tkinter legacy (``src/ui`` — referensi pengujian regresi).

Satu sumber kebenaran: formula didefinisikan SEKALI di sini; kedua UI
tinggal menyajikan. Tidak ada duplikasi formula antar toolkit.

Isi (bertahap — ekstraksi verbatim, hasil TIDAK berubah):
- ``export_sheets`` / ``deviasi_file`` / ``nominal_common`` /
  ``anomali_shift`` / ``followup`` / ``kategori_manual`` — modul murni
  era v3.22.x dipindah utuh dari ``src/ui`` (shim re-export menjaga
  pemanggil lama).
- ``cek_filter_base`` — konstanta+helper label CEK (dari cek_filter Tk).
- ``deviasi_popup_rows`` — pembangun baris popup Detail Deviasi (dari
  deviasi_popup Tk).
- ``details_helpers`` — kolom+peta BARANG MASUK popup detail (dari
  details_popup Tk).
- ``shared_state`` — 12 singleton state lintas-tab + load/save settings
  (dari deviasi_view Tk).
- ``*_engine`` — Mixin method komputasi class view Tk (ekstraksi
  verbatim AST; class Tk lama MEWARIS Mixin yang sama — definisi
  tunggal, hasil identik).
"""
