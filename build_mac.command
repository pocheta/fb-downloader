#!/bin/bash
# Construit FBDownloader.app a partir de fb_downloader.py
# Necessite Python installe depuis https://www.python.org/downloads/macos/
# (le Python fourni par Apple a une interface graphique trop ancienne : fenetre vide).

cd "$(dirname "$0")"

# 1) Trouver le Python de python.org (prioritaire sur celui d'Apple)
PY=""
for v in 3.14 3.13 3.12 3.11 3.10; do
  p="/Library/Frameworks/Python.framework/Versions/$v/bin/python3"
  if [ -x "$p" ]; then PY="$p"; break; fi
done
[ -z "$PY" ] && PY="$(command -v python3)"

# 2) Verifier que son interface graphique (Tk) est assez recente (8.6.13 ou plus)
TKV=$("$PY" -c "import tkinter; print(tkinter.Tcl().eval('info patchlevel'))" 2>/dev/null)
echo "Python utilise : $PY"
echo "Version de Tk  : ${TKV:-introuvable}"

if ! "$PY" -c "import tkinter,sys; v=tuple(int(x) for x in tkinter.Tcl().eval('info patchlevel').split('.')[:3]); sys.exit(0 if v>=(8,6,13) else 1)" 2>/dev/null; then
  echo
  echo "ERREUR : ce Python a une interface graphique trop ancienne (la fenetre serait vide)."
  echo "Installez Python depuis https://www.python.org/downloads/macos/"
  echo "(bouton 'Download Python 3.x'), puis relancez ce script."
  read -n 1 -s -r -p "Appuyez sur une touche pour fermer..."
  exit 1
fi

# 3) Construire l'application
"$PY" -m pip install --upgrade pyinstaller certifi
"$PY" -m PyInstaller --windowed --noconfirm --clean --name FBDownloader fb_downloader.py

echo
echo "============================================"
echo " Termine ! L'application est dans : dist/FBDownloader.app"
echo " Glissez-la dans votre dossier Applications."
echo "============================================"
read -n 1 -s -r -p "Appuyez sur une touche pour fermer..."
