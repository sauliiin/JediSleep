#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
arch=$(uname -m)
build=$PWD/build
appdir=$build/JediSleep.AppDir
tool=$build/appimagetool-$arch.AppImage
mkdir -p "$build"
if [[ ! -x "$build/venv/bin/python" ]]; then
    python3 -m venv "$build/venv"
fi
py=$build/venv/bin/python
"$py" -m pip install --disable-pip-version-check -r requirements.txt
"$py" -m unittest discover -s tests
"$py" -m PyInstaller --clean --noconfirm --windowed --onedir --name JediSleep \
    --distpath "$build/dist" --workpath "$build/work" --specpath "$build" \
    --collect-all customtkinter --hidden-import PIL._tkinter_finder \
    --add-data "$PWD/assets:assets" --add-data "$PWD/timers.sh:." --add-data "$PWD/askpass.sh:." app.py
rm -rf "$appdir"
mkdir -p "$appdir/usr"
cp -a "$build/dist/JediSleep" "$appdir/usr/bin"
chmod 755 "$appdir/usr/bin/_internal/askpass.sh"
cp assets/jedisleep.png "$appdir/"
ln -s jedisleep.png "$appdir/.DirIcon"
cat > "$appdir/jedisleep.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=JediSleep
Comment=Programe a suspensão e o despertar do computador
Exec=JediSleep
Icon=jedisleep
Categories=Utility;Clock;
Terminal=false
StartupWMClass=JediSleep
DESKTOP
cat > "$appdir/AppRun" <<'RUN'
#!/bin/sh
exec "$(dirname "$(readlink -f "$0")")/usr/bin/JediSleep" "$@"
RUN
chmod 755 "$appdir/AppRun"
if [[ ! -x "$tool" ]]; then
    curl -fSL "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-$arch.AppImage" -o "$tool"
    chmod +x "$tool"
fi
runtime=()
if [[ -f "$build/runtime-$arch" ]]; then
    runtime=(--runtime-file "$build/runtime-$arch")
fi
ARCH="$arch" "$tool" --appimage-extract-and-run "${runtime[@]}" "$appdir" "$PWD/JediSleep-$arch.AppImage"
