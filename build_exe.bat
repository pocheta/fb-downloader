@echo off
REM Construit FBDownloader.exe a partir de fb_downloader.py
REM A faire UNE SEULE FOIS, sur un PC avec Python 3.10+ (cocher "Add Python to PATH").
REM L'exe obtenu contient Python : il fonctionne ensuite sur n'importe quel PC Windows.

cd /d "%~dp0"
python -m pip install --upgrade pyinstaller certifi
python -m PyInstaller --onefile --windowed --name FBDownloader fb_downloader.py

echo.
echo ============================================
echo  Termine ! L'executable est dans : dist\FBDownloader.exe
echo  C'est le seul fichier a garder / partager.
echo ============================================
pause
