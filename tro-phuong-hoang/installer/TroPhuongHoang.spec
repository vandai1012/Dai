# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Trỏ phượng hoàng (onedir for Inno Setup, or onefile via BUILD_ONEFILE=1)."""

import os
from pathlib import Path

ROOT = Path(SPECPATH).parent
BUILD_ONEFILE = os.environ.get("BUILD_ONEFILE") == "1"


def _collect_runtime_datas() -> list[tuple[str, str]]:
    entries: list[tuple[Path, str]] = [
        (ROOT / "assets" / "app_icon.ico", "assets"),
        (
            ROOT / "assets" / "cursors" / "co_gai_dam_vang" / "animation.webp",
            "assets/cursors/co_gai_dam_vang",
        ),
        (
            ROOT / "assets" / "cursors" / "co_gai_dam_vang" / "metadata.json",
            "assets/cursors/co_gai_dam_vang",
        ),
        (
            ROOT / "assets" / "cursors" / "co_gai_dam_vang" / "thumbnail.png",
            "assets/cursors/co_gai_dam_vang",
        ),
    ]

    ext_cur_dir = ROOT / "assets" / "extended_cursors" / "cursors"
    for cur_file in sorted(ext_cur_dir.glob("*.cur")):
        entries.append((cur_file, "assets/extended_cursors/cursors"))

    ext_prev_dir = ROOT / "assets" / "extended_cursors" / "previews"
    for png_file in sorted(ext_prev_dir.glob("*.png")):
        entries.append((png_file, "assets/extended_cursors/previews"))

    for slug in ("phuong_hoang_2", "phuong_hoang_3", "rong_1"):
        for fname in ("cursor_256.cur", "icon.png", "master.png"):
            entries.append(
                (ROOT / "assets" / "pointers" / slug / fname, f"assets/pointers/{slug}")
            )

    datas: list[tuple[str, str]] = []
    for src, dest in entries:
        assert src.is_file(), f"Missing asset: {src}"
        datas.append((str(src), dest))
    assert len(datas) == 43, f"Expected 43 runtime assets, found {len(datas)}"
    return datas


icon_path = ROOT / "assets" / "app_icon.ico"
assert icon_path.is_file(), f"Missing icon: {icon_path}"

a = Analysis(
    [str(ROOT / "app" / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=_collect_runtime_datas(),
    hiddenimports=[
        "app.config",
        "app.cur_codec",
        "app.main_window",
        "app.overlay",
        "app.win_cursor",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "unittest", "test", "matplotlib", "numpy", "scipy"],
    noarchive=False,
)

pyz = PYZ(a.pure)

if BUILD_ONEFILE:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name="TroPhuongHoang",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=str(icon_path),
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="TroPhuongHoang",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=str(icon_path),
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        upx_exclude=[],
        name="TroPhuongHoang",
    )
