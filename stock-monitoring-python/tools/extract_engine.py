"""tools/extract_engine.py — EKSTRAKTOR method/konstanta class view Tk
menjadi Mixin business engine (v3.23.0 — DECOUPLING P1).

Prinsip: VERBATIM (potongan source dipindah apa adanya — TIDAK ada
penulisan ulang formula), SATU SUMBER (class Tk lama mewarisi Mixin;
definisi aslinya DIHAPUS dari file Tk; UI Qt mengimpor Mixin langsung),
DIVERIFIKASI (compile + identitas fungsi + laporan referensi utk review).

Pemakaian: konfigurasi per-class ditulis di CONFIGS bawah file ini,
lalu ``python tools/extract_engine.py`` dari stock-monitoring-python/.

Closure otomatis: referensi self.X dari method terpilih menarik method
class lain (rekursif); nama global menarik fungsi/konstanta module-level.
Method yang menyentuh widget Tk (tk./ttk.) MEMICU ABORT — bukan kandidat
ekstraksi. Referensi yang tak terselesaikan otomatis dilaporki utk
review manual (kontrak atribut duck-typed — sudah terbukti jalan di
instance Qt karena method ini dijalankan duck-typed sejak v3.21.0).
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]

WIDGET_MODULES = ("tkinter", "ttk", "PySide6")


def _seg(lines: list[str], node: ast.AST) -> tuple[int, int]:
    """Baris [start, end) segmen termasuk decorator + komentar menempel.

    Backtrack memeriksa baris TEPAT di atas posisi saat ini (lines[s-1]
    — FIX off-by-one v2: dulu lines[s-2] melewatkan baris di atas node,
    komentar milik node SEBELUMNYA ikut tersedot → duplikasi komentar
    di hasil ekstraksi). Blank pemimpin dibuang (kosmetik)."""
    start_1b = min([node.lineno] + [d.lineno for d in
                                    getattr(node, "decorator_list", [])])
    s = start_1b - 1                     # index 0-based baris node
    blanks = 0
    while s - 1 >= 0:
        prev = lines[s - 1].strip()      # baris TEPAT di atas s
        if not prev:
            blanks += 1
            if blanks > 1:
                break
            s -= 1
        elif prev.startswith("#"):
            s -= 1
        else:
            break
    while s < start_1b - 1 and not lines[s].strip():
        s += 1                           # buang blank pemimpin
    return s, node.end_lineno


def _name_of(n: ast.AST) -> str | None:
    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return n.name
    if isinstance(n, ast.Assign):
        t = n.targets[0]
        return t.id if isinstance(t, ast.Name) else None
    if isinstance(n, ast.AnnAssign):
        return n.target.id if isinstance(n.target, ast.Name) else None
    return None


def _refs(node: ast.AST) -> tuple[set[str], set[str]]:
    """(nama_global, self_attrs) yang dirujuk segmen."""
    globs: set[str] = set()
    selfs: set[str] = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            globs.add(n.id)
        elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
            if n.value.id == "self":
                selfs.add(n.attr)
            else:
                globs.add(n.value.id)
    return globs, selfs


class Extractor:
    def __init__(self, cfg: dict) -> None:
        self.cfg = cfg
        self.src_path = HERE / cfg["src"]
        self.lines = self.src_path.read_text(
            encoding="utf-8").splitlines(keepends=True)
        self.tree = ast.parse("".join(self.lines))
        cls_name = cfg.get("class")
        if cls_name:
            self.cls = next(n for n in self.tree.body
                            if isinstance(n, ast.ClassDef)
                            and n.name == cls_name)
            self.methods: dict[str, ast.AST] = {
                _name_of(n): n for n in self.cls.body if _name_of(n)}
        else:  # mode module-level: TIDAK ada class — semua dari module
            self.cls = None
            self.methods = {}
            # method_from_class: seed method diambil dari class LAIN
            # (mis. staticmethod formatter DeviasiPopup) — diekstrak ke
            # module-level TANPA decorator, referensi Class.m diganti m.
            for mname, cname in cfg.get("method_from_class", {}).items():
                other = next(n for n in self.tree.body
                             if isinstance(n, ast.ClassDef)
                             and n.name == cname)
                node = next(n for n in other.body if _name_of(n) == mname)
                self.methods[mname] = node
        self.mod_defs: dict[str, ast.AST] = {
            _name_of(n): n for n in self.tree.body if _name_of(n)}
        # ImportFrom top-level re-export (mis. kategori_* dari pipeline) —
        # nama di-import ULANG di business (passthrough), TIDAK diekstrak.
        self.mod_imports: dict[str, ast.ImportFrom] = {}
        for n in self.tree.body:
            if isinstance(n, ast.ImportFrom):
                for a in n.names:
                    self.mod_imports[a.asname or a.name] = n
        self.queue: list[str] = list(cfg["names"])
        self.sel_methods: set[str] = set()
        self.sel_mods: set[str] = set()
        self.sel_imports: dict[str, ast.ImportFrom] = {}
        self.report_unresolved: dict[str, set[str]] = {}

    def run(self) -> None:
        exclude = set(self.cfg.get("exclude", ()))
        mfc = self.cfg.get("method_from_class", {})
        while self.queue:
            name = self.queue.pop()
            if name in exclude:
                # hook widget-op (dipaksa tetap di class Tk; Qt punya
                # override sendiri) — catat sebagai kontrak hook.
                self.report_unresolved.setdefault(
                    "@<hook-tk>", set()).add(name)
                continue
            if name in self.methods:
                if name in self.sel_methods:
                    continue
                self.sel_methods.add(name)
                node = self.methods[name]
                globs, selfs = _refs(node)
                for s in selfs:
                    if s in self.methods and s not in exclude:
                        if s not in self.sel_methods:
                            self.queue.append(s)
                    elif s in self.methods:
                        self.report_unresolved.setdefault(
                            f"@{name}", set()).add(s)
                    else:
                        self.report_unresolved.setdefault(
                            f"@{name}", set()).add(s)
                for g in globs:
                    if g in self.cfg.get("self_refs", ()):
                        continue  # self-class-ref — ditransform di emit
                    if g in self.mod_defs and g not in self.sel_mods or g in self.mod_imports and g not in self.sel_imports:
                        self.queue.append(g)
                    elif g in mfc and g not in self.queue:
                        self.queue.append(g)  # Class.method via module fn
            elif name in self.mod_defs:
                if name in self.sel_mods:
                    continue
                self.sel_mods.add(name)
                globs, _ = _refs(self.mod_defs[name])
                for g in globs:
                    if g in self.cfg.get("self_refs", ()):
                        continue
                    if g in self.mod_defs and g not in self.sel_mods or g in self.mod_imports and g not in self.sel_imports:
                        self.queue.append(g)
            elif name in self.mod_imports:
                self.sel_imports[name] = self.mod_imports[name]
            else:
                self.report_unresolved.setdefault("@<seed>", set()).add(name)

        # validasi: tidak ada yang menyentuh widget toolkit
        for m in sorted(self.sel_methods):
            globs, _ = _refs(self.methods[m])
            bad = globs & set(WIDGET_MODULES)
            if bad:
                raise SystemExit(
                    f"[extract] ABORT: {self.cfg['class']}.{m} menyentuh "
                    f"{bad} — review manual dulu")
        for m in sorted(self.sel_mods):
            globs, _ = _refs(self.mod_defs[m])
            bad = globs & set(WIDGET_MODULES)
            if bad:
                raise SystemExit(
                    f"[extract] ABORT: modul-level {m} menyentuh {bad}")

        self._emit_business()
        self._rewrite_tk_class()

    # ----------------------------------------------------------------
    def _emit_business(self) -> None:
        out = HERE / self.cfg["out"]
        mixin = self.cfg.get("mixin", "")

        cls_nodes = ([n for n in self.cls.body if _name_of(n)
                      in self.sel_methods] if self.cls else [])
        # (node, segmen) — transform per-segmen: instance-method → self.,
        # STATICMETHOD → MixinName. (staticmethod tidak punya self!
        # bug v1: semua diganti self. → NameError runtime di _fu_num)
        node_segs: list[tuple[ast.AST, str]] = []
        for n in cls_nodes:
            s, e = _seg(self.lines, n)
            node_segs.append((n, "".join(self.lines[s:e]).rstrip() + "\n"))
        segs = [sg for _n, sg in node_segs]

        def _is_static(nd: ast.AST) -> bool:
            return any(isinstance(d, ast.Name) and d.id == "staticmethod"
                       for d in getattr(nd, "decorator_list", []))

        mixin_name = self.cfg.get("mixin", "")
        for cls_name in self.cfg.get("self_refs", ()):
            for nd, sg in list(node_segs):
                new = re.sub(rf"\b{cls_name}\.",
                             (mixin_name + ".") if _is_static(nd) else "self.",
                             sg)
                if new != sg:
                    node_segs[node_segs.index((nd, sg))] = (nd, new)
            segs = [sg for _n, sg in node_segs]

        mod_nodes = [n for n in self.tree.body if _name_of(n)
                     in self.sel_mods]
        mod_segs = []
        for n in mod_nodes:
            s, e = _seg(self.lines, n)
            mod_segs.append("".join(self.lines[s:e]).rstrip() + "\n")
        # fungsi MODULE-LEVEL yang meref Class.method → Mixin.method
        # (module fn tak punya self; tanpa ini: NameError runtime —
        # kasus radar _tooltip AnomaliRadarView._fmt_z)
        for cls_name in self.cfg.get("self_refs", ()):
            mod_segs = [re.sub(rf"\b{cls_name}\.", f"{mixin_name}.", sg)
                        for sg in mod_segs]
        # method_from_class: referensi Class.m → m (fungsi module-level)
        mfc = self.cfg.get("method_from_class", {})
        if mfc:
            for cls_name in set(mfc.values()):
                _mnames = "|".join(map(re.escape, mfc))
                pat = re.compile(
                    rf"\b{cls_name}\.({_mnames})\b")
                segs = [pat.sub(r"\1", sg) for sg in segs]
                mod_segs = [pat.sub(r"\1", sg) for sg in mod_segs]

        # import yang dibutuhkan (hanya nama terpakai)
        need: set[str] = set()
        for n in cls_nodes + mod_nodes:
            globs, _ = _refs(n)
            need |= globs
        imports: list[str] = []
        covered: set[str] = set()
        # passthrough ImportFrom re-export (dari seed/closure) — hanya
        # nama yang BELUM disuplai import loop utama; satu baris per node.
        by_node: dict[int, tuple[ast.ImportFrom, set[str]]] = {}
        for name, node in self.sel_imports.items():
            by_node.setdefault(id(node), (node, set()))[1].add(name)
        for _id, (node, names) in by_node.items():
            mod = node.module or ""
            if node.level >= 2:
                target = f"from {'.' * node.level}{mod} import"
            elif node.level == 1:
                bmod = self.cfg.get("import_map", {}).get(mod, mod)
                if (HERE / "src" / "business" / f"{bmod}.py").exists():
                    target = f"from .{bmod} import"
                else:
                    target = f"from ..ui.{mod} import"
            else:
                target = f"from {mod} import"
            parts = ", ".join(
                (a.name + (f" as {a.asname}" if a.asname else ""))
                for a in node.names if (a.asname or a.name) in names)
            imports.append(f"{target} ({parts})  # noqa: F401")
            covered |= names
        for n in self.tree.body:
            if isinstance(n, ast.Import):
                keep = [a for a in n.names
                        if a.asname in need
                        or a.name.split(".")[0] in need]
                if keep:
                    parts = ", ".join(
                        a.name + (f" as {a.asname}" if a.asname else "")
                        for a in keep)
                    imports.append(f"import {parts}")
            elif isinstance(n, ast.ImportFrom):
                keep = [a for a in n.names
                        if (a.asname or a.name) in need
                        and (a.asname or a.name) not in covered]
                if not keep:
                    continue
                mod = n.module or ""
                if n.level == 1:  # src/ui → business
                    # mapping alias module ui → business (mis. widgets →
                    # widgets_base) bila dikonfigurasi
                    bmod = self.cfg.get("import_map", {}).get(mod, mod)
                    if (HERE / "src" / "business" / f"{bmod}.py").exists():
                        target = f"from .{bmod} import"
                    else:
                        target = f"from ..ui.{mod} import"
                elif n.level >= 2:
                    target = f"from {'.' * n.level}{mod} import"
                else:
                    target = f"from {mod} import"
                parts = ", ".join(
                    a.name + (f" as {a.asname}" if a.asname else "")
                    for a in keep)
                imports.append(f"{target} ({parts})  # noqa: F401")

        hdr = [
            f'"""{Path(self.cfg["out"]).name} — '
            + (f"{mixin}: engine KOMPUTASI murni" if mixin
               else "module KOMPUTASI murni")
            + " (v3.23.0 — DECOUPLING P1).",
            "",
            "Ekstraksi VERBATIM dari "
            + (f"``{self.cfg['class']}``" if self.cls else "module")
            + f" ({self.cfg['src']}) —",
            "formula TIDAK ditulis ulang: potongan source dipindah apa "
            "adanya.",
        ]
        if self.cls:
            hdr += [
                "class Tk lama MEWARIS Mixin ini (definisi tunggal — "
                "tidak ada duplikasi),",
                "UI PySide6 mengimpor Mixin langsung (berhenti impor class "
                "widget Tk).",
                "Kontrak atribut duck-typed: instance Tk & Qt sama-sama "
                "menyediakan",
                "atribut instance yang dirujuk method (terbukti jalan "
                "duck-typed sejak",
                "v3.21.0; daftar lengkap di laporan ekstraksi tools/).",
            ]
        else:
            hdr += [
                "pemanggil lama (src.ui.*) memakai re-export shim — "
                "satu sumber kebenaran.",
            ]
        hdr += [
            '"""',
            "from __future__ import annotations",
            "",
        ]
        if mixin:
            hdr += [f'__all__ = ["{mixin}"]', ""]
        body: list[str] = []
        if mod_segs:
            body += ["# ==================== helper module-level "
                     "(verbatim) ====================", ""]
            body += mod_segs + [""]
        if self.cls:
            body += ["", f"class {mixin}:",
                     '    """' + self.cfg["doc"] + '"""', ""]
            # Segmen class-member ASLI sudah ber-indent 4 (member class
            # Tk) — emit APA ADANYA (verbatim, tanpa re-indent).
            body += [s.rstrip() + "\n" for s in segs]
            body += [""]
        else:
            body += segs + [""]
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            "\n".join(hdr) + "\n".join(imports) + "\n"
            + "\n".join(body), encoding="utf-8")
        print(f"[extract] {out} ← {len(segs)} member + "
              f"{len(mod_segs)} module-level")

    # ----------------------------------------------------------------
    def _rewrite_tk_class(self) -> None:
        if not self.cls:
            # mode module-level: hapus defs terpilih, sisip re-export
            kill: set[int] = set()
            for n in self.tree.body:
                if _name_of(n) in self.sel_mods:
                    s, e = _seg(self.lines, n)
                    kill.update(range(s, e))
            new_lines = [ln for i, ln in enumerate(self.lines)
                         if i not in kill]
            text = "".join(new_lines)
            names = "".join(f"    {n},\n" for n in
                            sorted(self.sel_mods))
            imp = (f"from ..business.{Path(self.cfg['out']).stem} "
                   f"import (  # noqa: F401 — v3.23.0 DECOUPLING P1\n"
                   + names + ")\n")
            if f"from ..business.{Path(self.cfg['out']).stem}" not in text:
                first_def = re.search(
                    r"^(class |def |[A-Z_][A-Z0-9_]* = )", text, re.MULTILINE)
                pos = (first_def.start() if first_def else len(text))
                while pos > 0 and text[pos - 1] != "\n":
                    pos -= 1
                text = text[:pos] + imp + text[pos:]
            self.src_path.write_text(text, encoding="utf-8")
            print(f"[extract] {self.src_path} — {len(kill)} baris "
                  "dilepas (module-level) + shim re-export")
            if self.report_unresolved:
                print("[extract] REVIEW (nama eksternal):")
                for k in sorted(self.report_unresolved):
                    print(f"    {k}: {sorted(self.report_unresolved[k])}")
            return

        mixin = self.cfg["mixin"]
        kill: set[int] = set()
        for n in self.cls.body:
            if _name_of(n) in self.sel_methods:
                s, e = _seg(self.lines, n)
                kill.update(range(s, e))
        for n in self.tree.body:
            if _name_of(n) in self.sel_mods:
                s, e = _seg(self.lines, n)
                kill.update(range(s, e))
        new_lines = [ln for i, ln in enumerate(self.lines) if i not in kill]
        text = "".join(new_lines)

        m = re.search(
            rf"class {self.cfg['class']}\(([^)\n]*)\)", text)
        if not m:
            raise SystemExit(f"[extract] bases {self.cfg['class']} "
                             "tidak ketemu")
        old_bases = m.group(1).strip()
        new_bases = old_bases
        if mixin not in old_bases:
            if self.cfg.get("tk_bases_insert", "first") == "first":
                new_bases = f"{mixin}, {old_bases}" if old_bases else mixin
            else:
                new_bases = f"{old_bases}, {mixin}" if old_bases else mixin
            text = (text[:m.start()]
                    + f"class {self.cfg['class']}({new_bases})"
                    + text[m.end():])

        imp = (f"from ..business.{Path(self.cfg['out']).stem} "
               f"import {mixin}  # v3.23.0 — engine murni (DECOUPLING P1)\n")
        # module-level names yang ikut terekstrak → shim re-export
        # (pemanggil lama file Tk tetap menemukannya via module asli)
        if self.sel_mods:
            names = "".join(f"    {n},\n"
                            for n in sorted(self.sel_mods))
            imp += (f"from ..business.{Path(self.cfg['out']).stem} "
                    f"import (  # noqa: F401 — v3.23.0 DECOUPLING P1\n"
                    + names + ")\n")
        # KONSTANTA class-attr yang terekstrak → alias module-level
        # ``X = Mixin.X`` (SATU definisi tetap di mixin; alias menjaga
        # tiga jalur akses: class-body file Tk dievaluasi SEBELUM MRO
        # terbentuk (bare COLUMNS di class body = NameError), method
        # file Tk yang memakai bare name, dan pemanggil lama
        # ``from src.ui.x import COLUMNS``).
        const_alias = "".join(
            f"{n} = {mixin}.{n}  # noqa: F401 — v3.23.0 (alias konstanta engine)\n"
            for n in sorted(self.sel_methods)
            if isinstance(self.methods[n], (ast.Assign, ast.AnnAssign)))
        if f"from ..business.{Path(self.cfg['out']).stem}" not in text:
            first_def = re.search(r"^(class |def |[A-Z_][A-Z0-9_]* = )",
                                  text, re.MULTILINE)
            pos = first_def.start() if first_def else len(text)
            while pos > 0 and text[pos - 1] != "\n":
                pos -= 1
            text = text[:pos] + imp + const_alias + text[pos:]
        self.src_path.write_text(text, encoding="utf-8")
        print(f"[extract] {self.src_path} — {len(kill)} baris dilepas; "
              f"bases: ({new_bases})")
        if self.report_unresolved:
            print("[extract] REVIEW (atribut duck-typed/nama eksternal):")
            for k in sorted(self.report_unresolved):
                print(f"    {k}: {sorted(self.report_unresolved[k])}")


CONFIGS: list[dict] = [
    # ---------------------------------------------------------------
    # CEK-FILTER-BASE — konstanta+helper label CEK murni (dari
    # cek_filter.py Tk — dialog multi-pilih tetap di sisi UI)
    # ---------------------------------------------------------------
    {
        "src": "src/ui/cek_filter.py",
        "class": None,
        "names": [
            "TANPA_CEK", "CEK_LABEL_COLORS", "_cek_segment_color",
            "cek_label_hit",
        ],
        "out": "src/business/cek_filter_base.py",
        "doc": "",
    },
    # ---------------------------------------------------------------
    # WIDGETS-BASE — helper filter/format murni dari widgets.py (Tk)
    # (dipakai engine pivot; module widgets.py Tk tetap memegang widget)
    # ---------------------------------------------------------------
    {
        "src": "src/ui/widgets.py",
        "class": None,
        "names": [
            "KATEGORI_BLANK_LABEL", "fmt_int_id", "filter_disp_mask",
            "kategori_blank_mask", "kategori_filter_mask",
            "kategori_passthrough", "zero_row_filter_message",
        ],
        "out": "src/business/widgets_base.py",
        "doc": "",
    },
    # ---------------------------------------------------------------
    # PIVOT — seed: alias yang dipakai Qt + export_sheets
    # ---------------------------------------------------------------
    {
        "src": "src/ui/pivot_view.py",
        "class": "PivotTableView",
        "names": [
            "METRICS", "METRIC_BG", "GROWTH_HEAT_BG",
            "_compute_payload", "_compute_growth", "_compute_com",
            "_compute_row_tags", "_format_num", "_format_pct",
            "_growth_heat_tag", "_metric_tag",
        ],
        "out": "src/business/pivot_engine.py",
        "mixin": "PivotEngineMixin",
        "import_map": {"widgets": "widgets_base"},
        "doc": (
            "Engine pivot (matrix per resto/tanggal + % growth + heatmap "
            "+ COM) — ekstraksi verbatim dari PivotTableView Tk; dipakai "
            "Tk & Qt."),
    },
    # ---------------------------------------------------------------
    # SHARED-STATE — 12 singleton lintas-tab + load/save settings
    # (module-level deviasi_view; dipakai ui_qt/state.py)
    # ---------------------------------------------------------------
    {
        "src": "src/ui/deviasi_view.py",
        "class": None,
        "names": [
            "SharedTanggalH", "SharedACRThreshold", "SharedComAmbang",
            "SharedSaldoSistemMode", "SharedDrastisAmbang",
            "SharedManualAmbang", "SharedCekRingkas", "SharedKategori",
            "SharedPivotCache",
            "load_acr_threshold", "save_acr_threshold",
            "load_cek_ringkas", "save_cek_ringkas",
            "load_com_ambang", "save_com_ambang",
            "load_drastis_ambang", "save_drastis_ambang",
            "load_h_preset", "save_h_preset",
            "load_manual_ambang", "save_manual_ambang",
            "load_saldo_sistem_mode", "save_saldo_sistem_mode",
            "acr_settings_path",
        ],
        "out": "src/business/shared_state.py",
        "doc": "",
    },
    # ---------------------------------------------------------------
    # DEVIASI — engine komputasi utama (seed = alias yang dipakai Qt)
    # ---------------------------------------------------------------
    {
        "src": "src/ui/deviasi_view.py",
        "class": "DeviasiView",
        "names": [
            "COLUMNS", "HIGHLIGHT_COLS", "HIGHLIGHT_BG",
            "_CEK_FILTER_LABELS", "_CEK_CHECK_LABELS",
            "ANALISA_NAIK_TXT", "ANALISA_TURUN_TXT", "ANALISA_ARAH_TXT",
            "_ANALISA_PCT_RE", "_LALU_TOL_ABS", "_LALU_TOL_REL",
            "_compute_pivot", "_prepare_rows", "_filtered_pivot",
            "_default_h_from_data", "_col_display_name",
            "_legacy_fp_index", "_pair_key_index", "_pair_matched_keys",
            "_followup_keys_for", "_fp_stable", "_cek_display_text",
            "_format_col_series", "_diag_nominal_kosong",
            "_fmt_num", "_fmt_pct", "_fmt_int", "_fmt_dev_lalu",
            "_parse_num_id", "_pair_key_parts",
            "_analisa_parse", "_sort_analisa",
        ],
        "out": "src/business/deviasi_engine.py",
        "mixin": "DeviasiEngineMixin",
        "exclude": [
            # hook widget-op (Treeview Tk) — tetap didefinisikan di class
            # DeviasiView Tk; Qt punya implementasi sendiri di view-nya.
            "_sort_by", "_reapply_render_decorations",
            "_reapply_cell_tags", "_apply_group_zebra",
            "_row_snap_save", "_row_snap_restore",
        ],
        "import_map": {
            "widgets": "widgets_base", "export_sheets": "export_sheets",
            "nominal_common": "nominal_common", "anomali_shift":
            "anomali_shift", "followup": "followup", "cek_filter":
            "cek_filter_base",
        },
        "doc": (
            "Engine deviasi GR/PCS (pivot pasangan · filter · CEK label · "
            "analisa · formatting) — ekstraksi verbatim dari DeviasiView "
            "Tk; dipakai Tk & Qt."),
    },
    # ---------------------------------------------------------------
    # IN-SELIH — rekap selisih IN + audit + analisa
    # ---------------------------------------------------------------
    {
        "src": "src/ui/in_selisih_view.py",
        "class": "InSelisihView",
        "names": [
            "COLUMNS", "_STATUS_TAG", "_STATUS_TAG_CFG",
            "_compute_base", "_prepare_rows", "_compute_analisa_rows",
            "_ensure_maps", "_build_audit_notes", "_detail_for",
        ],
        "out": "src/business/in_selisih_engine.py",
        "mixin": "InSelisihEngineMixin",
        "import_map": {"export_sheets": "export_sheets", "widgets": "widgets_base", "doc_codes": "doc_codes", "po_keterangan": "po_keterangan"},
        "doc": (
            "Engine rekap selisih IN (base compute · analisa · audit "
            "notes · detail) — ekstraksi verbatim dari InSelisihView Tk."),
    },
    # ---------------------------------------------------------------
    # NOMINAL — per resto + tanpa harga (NominalRestoView) & saldo
    # sistem minus (SaldoMinusView)
    # ---------------------------------------------------------------
    {
        "src": "src/ui/nominal_resto_view.py",
        "class": "NominalRestoView",
        "names": [
            "COLUMNS", "NOHARGA_COLUMNS", "NOHARGA_COL_TO_DF",
            "_compute_resto", "_prepare_rows", "_result_cols",
            "_format_col_series", "_assign_lalu_column",
            "_noharga_ket", "_safe_float",
        ],
        "out": "src/business/nominal_resto_engine.py",
        "mixin": "NominalRestoEngineMixin",
        "import_map": {
            "export_sheets": "export_sheets", "nominal_common":
            "nominal_common", "widgets": "widgets_base",
        },
        "doc": (
            "Engine nominal deviasi per resto + tanpa harga — ekstraksi "
            "verbatim dari NominalRestoView Tk."),
    },
    {
        "src": "src/ui/saldo_minus_view.py",
        "class": "SaldoMinusView",
        "names": [
            "_compute", "_col_to_df", "_format_col_series",
        ],
        "out": "src/business/saldo_minus_engine.py",
        "mixin": "SaldoMinusEngineMixin",
        "import_map": {"nominal_common": "nominal_common", "widgets": "widgets_base", "po_keterangan": "po_keterangan"},
        "doc": (
            "Engine saldo sistem minus (pasangan Eksternal/Campuran) — "
            "ekstraksi verbatim dari SaldoMinusView Tk."),
    },
    # ---------------------------------------------------------------
    # FOLLOW-UP — pembentuk baris tabel + format
    # ---------------------------------------------------------------
    {
        "src": "src/ui/followup_view.py",
        "class": "FollowUpView",
        "names": [
            "COLUMNS", "_fu_row_values", "_fu_num", "_fu_pct",
            "_fu_isblank",
        ],
        "out": "src/business/followup_engine.py",
        "mixin": "FollowUpEngineMixin",
        "import_map": {"followup": "followup", "widgets": "widgets_base"},
        # method memanggil sesama via NAMA CLASS (FollowUpView._fu_x) —
        # di dalam Mixin diganti self._fu_x (semantik identik via
        # inheritance; satu-satunya transform non-verbatim, terdokumentasi)
        "self_refs": ["FollowUpView"],
        "doc": (
            "Engine baris follow-up (snapshot → baris tabel · format "
            "angka/persen) — ekstraksi verbatim dari FollowUpView Tk."),
    },
    # ---------------------------------------------------------------
    # RINCIAN-PO — format + prepare rows + nama resto
    # ---------------------------------------------------------------
    {
        "src": "src/ui/rincian_po_view.py",
        "class": "RincianPoView",
        "names": [
            "PO_COLUMNS", "_resto_name", "_fmt_date", "_fmt_datetime",
            "_fmt_num", "_format_col_series", "_prepare_rows",
        ],
        "out": "src/business/rincian_po_engine.py",
        "mixin": "RincianPoEngineMixin",
        "import_map": {"export_sheets": "export_sheets", "widgets": "widgets_base", "doc_codes": "doc_codes", "po_keterangan": "po_keterangan"},
        "doc": (
            "Engine rincian PO (prepare rows · format tanggal/angka · "
            "peta nama resto) — ekstraksi verbatim dari RincianPoView Tk."),
    },
    # ---------------------------------------------------------------
    # RADAR — anomali shift deviasi (row build + format)
    # ---------------------------------------------------------------
    {
        "src": "src/ui/anomali_radar_view.py",
        "class": "AnomaliRadarView",
        "names": [
            "COLUMNS", "_pair_kategori_map", "_pair_series_maps",
            "_row_build", "_fmt_num", "_fmt_ratio", "_fmt_z",
        ],
        "out": "src/business/radar_engine.py",
        "mixin": "RadarEngineMixin",
        "self_refs": ["AnomaliRadarView"],
        "import_map": {
            "anomali_shift": "anomali_shift", "nominal_common":
            "nominal_common", "followup": "followup",
            "widgets": "widgets_base",
        },
        "doc": (
            "Engine radar anomali (deret pasangan · perhitungan shift · "
            "baris radar) — ekstraksi verbatim dari AnomaliRadarView Tk."),
    },
    # ---------------------------------------------------------------
    # DETAILS-HELPERS — kolom + peta BARANG MASUK popup detail (murni)
    # ---------------------------------------------------------------
    {
        "src": "src/ui/details_popup.py",
        "class": None,
        "names": [
            "COLUMNS", "_BM_COL", "_columns_with_bm", "_barang_masuk_map",
        ],
        "out": "src/business/details_helpers.py",
        "doc": "",
    },
]


def main() -> int:
    only = set(sys.argv[1:])
    for cfg in CONFIGS:
        if only and Path(cfg["out"]).stem not in only:
            continue
        Extractor(cfg).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
