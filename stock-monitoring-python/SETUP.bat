@echo off
setlocal
chcp 65001 >nul
title SETUP - Install Dependencies (One-Time)
color 0B
cls
echo ============================================================
echo   SETUP - Install Dependencies (One-Time)
echo ============================================================
echo.
echo  Menginstall dependency dari requirements.txt (PySide6 UI produksi)
echo  (pandas, openpyxl, numpy, python-calamine, pyxlsb, ...)
echo.
echo  python-calamine = Rust-based Excel reader (10-20x faster)
echo.
echo  CATATAN (v3.23.13): SETUP RAMAH OFFLINE - bila semua dependency
echo  sudah terinstall, SETUP sukses TANPA internet. (Versi lama
echo  menampilkan warning "Retrying ... pypi.org" berulang karena
echo  langkah upgrade pip memaksa koneksi - kini best-effort.)
echo.
pause

python --version >nul 2>nul
if errorlevel 1 goto :fail_python

rem ---- v3.23.13 - UPGRADE PIP = BEST-EFFORT, BUKAN GERBANG ----------
rem Dulu: `--upgrade pip` + gerbang errorlevel :fail_pip = SETUP GAGAL
rem total di PC offline, padahal semua dependency sudah terinstall
rem (transkrip user: 5x warning "Retrying ... getaddrinfo failed" lalu
rem dependency tetap "already satisfied" + SELESAI). Fix:
rem   (a) gerbang :fail_pip DIHAPUS - kegagalan upgrade = lanjut;
rem   (b) --retries 1 --timeout 15 = gagal cepat (detik), bukan 5x
rem       retry ber-backoff lama;
rem   (c) --disable-pip-version-check = tanpa cek versi online ekstra;
rem   (d) output dibungkam - online: pip baru senyap; offline: satu
rem       baris [INFO] penjelasan, BUKAN deretan warning merah.
echo  [1/2] Memeriksa pembaruan pip ...
python -m pip install --upgrade pip --disable-pip-version-check --retries 1 --timeout 15 >nul 2>&1
if errorlevel 1 (
    echo        [INFO] Tidak ada koneksi internet / diblokir proxy.
    echo        Upgrade pip DILEWATI - aman, lanjut ke instalasi
    echo        dependency.
)

rem ---- v3.23.13 - INSTALASI DEPENDENCY --------------------------------
rem Baris pip "Defaulting to user installation because normal
rem site-packages is not writeable" = INFO WAJAR Python Microsoft
rem Store (paket diinstall ke folder user C:\Users\...\LocalCache -
rem BUKAN error, aplikasi tetap jalan normal). Baris itu DISARING
rem dari tampilan supaya tidak dikira warning; output pip LENGKAP
rem tetap disimpan ke file log untuk diagnosa.
set "SM_LOG=%TEMP%\stock_monitoring_setup.log"
echo  [2/2] Menginstall dependency dari requirements.txt ...
python -m pip install -r requirements.txt --disable-pip-version-check >"%SM_LOG%" 2>&1
if errorlevel 1 (
    type "%SM_LOG%"
    goto :fail_dep
)
type "%SM_LOG%" | findstr /V /C:"Defaulting to user installation because normal site-packages is not writeable"

echo.
echo  Log lengkap pip: %SM_LOG%
echo.
echo ============================================================
echo   SELESAI! Jalankan MULAI.bat untuk membuka aplikasi.
echo ============================================================
echo.
pause
endlocal
exit /b 0

:fail_python
color 0C
echo.
echo [ERROR] Python tidak ditemukan di PATH.
echo   - Install Python dari https://python.org (centang "Add to PATH")
echo   - Atau jalankan: python --version  untuk mengecek
echo.
pause
endlocal
exit /b 1

:fail_dep
color 0C
echo.
echo [ERROR] Instalasi dependency GAGAL. Aplikasi belum siap!
echo   - Cek koneksi internet / proxy (mirror alternatif:
echo     python -m pip install -r requirements.txt -i https://pypi.org/simple)
echo   - Atau install manual satu per satu, lalu jalankan ulang
echo     SETUP.bat sampai sukses.
echo.
echo Log lengkap pip: %SM_LOG%
echo.
pause
endlocal
exit /b 1
