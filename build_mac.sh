#!/bin/bash
# Build NoMeterWhat for macOS: .app + plugin + .dmg   (run on a Mac:  bash build_mac.sh)
set -e
cd "$(dirname "$0")"
VER="${1:-1.0.0}"
ARCH="$(uname -m)"          # arm64 or x86_64
OUT="dist"

echo "[1/6] Installing tools..."
python3 -m pip install -r requirements.txt pyinstaller >/dev/null

echo "[2/6] Making the app icon..."
rm -rf build_icon && mkdir -p build_icon/nmw.iconset
for s in 16 32 128 256 512; do
  sips -z $s $s assets/nmw.png --out build_icon/nmw.iconset/icon_${s}x${s}.png >/dev/null
  sips -z $((s*2)) $((s*2)) assets/nmw.png --out build_icon/nmw.iconset/icon_${s}x${s}@2x.png >/dev/null
done
iconutil -c icns build_icon/nmw.iconset -o build_icon/nmw.icns

echo "[3/6] Building the system-audio helper (macOS 14.2+)..."
rm -rf build_tap && mkdir -p build_tap
TAP_ARGS=()
if swiftc -O -swift-version 5 -target "$ARCH-apple-macos14.2" macos/nmwtap/main.swift -o build_tap/nmwtap \
     -framework CoreAudio -framework AudioToolbox -framework Foundation; then
  TAP_ARGS=(--add-data "build_tap/nmwtap:.")
else
  echo "WARNING: nmwtap did not compile; the app would be built without the built-in system-audio source (BlackHole still works)."
  if [ -n "$CI" ]; then exit 1; fi    # on GitHub Actions: fail loudly so the error shows in the log
fi

echo "[4/6] Building the app..."
python3 -m PyInstaller --noconfirm --clean --windowed --name NoMeterWhat \
  --osx-bundle-identifier studio.prbl.nometerwhat --icon build_icon/nmw.icns \
  --add-data "assets:assets" --add-data "docs:docs" "${TAP_ARGS[@]}" \
  --collect-all sounddevice --collect-all soundfile \
  --exclude-module tkinter --exclude-module matplotlib --exclude-module pandas \
  --exclude-module IPython --exclude-module pytest main.py
PLIST="$OUT/NoMeterWhat.app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Add :NSMicrophoneUsageDescription string NoMeterWhat reads audio from your input device (for example BlackHole) to draw the meters." "$PLIST" || true
/usr/libexec/PlistBuddy -c "Add :NSAudioCaptureUsageDescription string NoMeterWhat listens to the system audio only to draw the meters. Nothing is recorded unless you press record." "$PLIST" || true
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $VER" "$PLIST" || true
codesign --force --deep --sign - "$OUT/NoMeterWhat.app"

echo "[5/6] Building the DAW plugin (VST3 + AU)..."
rm -rf build_plugin
cmake -S plugin -B build_plugin -DCMAKE_BUILD_TYPE=Release >/dev/null
cmake --build build_plugin --config Release

echo "[6/6] Making the disk image..."
STAGE="$OUT/dmg_stage"
rm -rf "$STAGE" && mkdir -p "$STAGE/Plugins"
cp -R "$OUT/NoMeterWhat.app" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
V3="$(find build_plugin -name 'NMWSender.vst3' -type d | head -1)"
AU="$(find build_plugin -name 'NMWSender.component' -type d | head -1)"
[ -n "$V3" ] && cp -R "$V3" "$STAGE/Plugins/"
[ -n "$AU" ] && cp -R "$AU" "$STAGE/Plugins/"
cp README_Mac.txt "$STAGE/README_Mac.txt"
cp docs/NMW_Manual_*.html "$STAGE/"
hdiutil create -volname "NoMeterWhat" -srcfolder "$STAGE" -ov -format UDZO "$OUT/NoMeterWhat-mac-$ARCH-$VER.dmg"
echo "Done: $OUT/NoMeterWhat-mac-$ARCH-$VER.dmg"
