"""followup.py — SHIM re-export (v3.23.0 — DECOUPLING P1).

Implementasi NETRAL PINDAH ke ``src/business/followup.py`` (modul murni —
pandas/stdlib, tanpa import tkinter; jalur produksi UI PySide6 kini
mengambil langsung dari src.business — modul ini menjaga pemanggil
lama ``src.ui.followup`` [suite Tk regresi, test, tools] tetap hidup tanpa
perubahan: satu sumber kebenaran, dua jalur import).
"""
from src.business.followup import (  # noqa: F401
    CHECK_OFF,
    CHECK_ON,
    DATE_COL_IDS,
    DATE_COL_OFFSETS,
    EXPORT_COLS,
    FollowUpStore,
    HANDOVER_COLS,
    SNAPSHOT_FIELDS,
    _ANALISA_PREFIXES,
    _BASE,
    _CEK_CANONICAL_LABELS,
    _INT_NUMFMT,
    _LOG,
    _PCT_NUMFMT,
    _atomic_save,
    _backup_corrupt,
    _cek_display_text,
    _cek_from_export,
    _closing_so_key,
    _date_heading_label,
    _date_heading_labels,
    _import_cell,
    _norm_num,
    _notify_recovery,
    _pyval,
    followup_path,
    resolved_path,
    row_fingerprint,
)


# v3.23.0 — WRAPPER jalur-lama: path dibaca dari NAMESPACE modul ini
# (kontrak test: pemanggil mempatch ``src.ui.followup.followup_path`` /
# ``resolved_path`` utk isolasi tmp — test_ui_redesign §45/§68/§69).
# Perilaku default (tanpa patch) IDENTIK dengan business.
from src.business import followup as _biz_followup  # noqa: E402


class FollowUpStore(_biz_followup.FollowUpStore):
    """Subclass jalur-lama — delegasi penuh ke engine business, path
    settings dari namespace modul ini (patchable)."""

    def load(self, p=None, pr=None):
        return _biz_followup.FollowUpStore.load(
            self, p=followup_path() if p is None else p,
            pr=resolved_path() if pr is None else pr)

    def save(self, p=None):
        return _biz_followup.FollowUpStore.save(
            self, p=followup_path() if p is None else p)

    def save_resolved(self, p=None):
        return _biz_followup.FollowUpStore.save_resolved(
            self, p=resolved_path() if p is None else p)
