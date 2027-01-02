#!/bin/bash
# Compilació manual de l'APK SoundDS (sense Gradle: el sandbox no deixa
# sortir a Java; les dependències es baixen amb curl a ../deps).
# Requereix: JDK 17 a ../tools/jdk-*, SDK a ../tools/sdk (platform 34 +
# build-tools 34), AAR/JAR a ../deps. Genera build/SoundDS-1.0.0.apk signada.
set -euo pipefail
cd "$(dirname "$0")"
export JAVA_HOME="${JAVA_HOME:-$PWD/../../soundds-android/tools/jdk-17.0.21.1+2}"
export PATH="$JAVA_HOME/bin:$PATH"
SDK="${ANDROID_HOME:-$PWD/../../soundds-android/tools/sdk}"
BT="$SDK/build-tools/34.0.0"
ANDROID_JAR="$SDK/platforms/android-34/android.jar"
DEPS="${SOUNDDS_DEPS:-$PWD/../../soundds-android/deps}"
OUT="$PWD/build"
rm -rf "$OUT"; mkdir -p "$OUT"/{aar,res,gen,classes,dex}
# Icona real SoundDS (binari, no va al snapshot GitHub: es copia de la web)
mkdir -p src/main/res/mipmap-xxxhdpi
[ -f src/main/res/mipmap-xxxhdpi/ic_launcher.png ] || cp ../img/icono-512.png src/main/res/mipmap-xxxhdpi/ic_launcher.png
# 1. Descomprimir AAR
for a in "$DEPS"/*.aar; do
  n=$(basename "$a" .aar); mkdir -p "$OUT/aar/$n"
  (cd "$OUT/aar/$n" && "$JAVA_HOME/bin/jar" xf "$a")
done
# 2. Compilar recursos (app + llibreries)
i=0
for d in src/main/res "$OUT"/aar/*/res; do
  [ -d "$d" ] || continue
  "$BT/aapt2" compile --dir "$d" -o "$OUT/res/$i.zip"; i=$((i+1))
done
# 3. Enllaçar: APK base + R.java de l'app i de les llibreries
"$BT/aapt2" link -o "$OUT/base.apk" -I "$ANDROID_JAR" \
  --manifest src/main/AndroidManifest.xml \
  --java "$OUT/gen" \
  --extra-packages androidx.media:androidx.core:androidx.lifecycle.runtime:androidx.annotation.experimental \
  --auto-add-overlay "$OUT"/res/*.zip
# 4. Compilar Java
CP="$ANDROID_JAR"
for j in "$DEPS"/*.jar "$OUT"/aar/*/classes.jar; do CP="$CP:$j"; done
find src/main/java "$OUT/gen" -name '*.java' > "$OUT/sources.txt"
"$JAVA_HOME/bin/javac" -encoding UTF-8 -source 17 -target 17 -cp "$CP" \
  -d "$OUT/classes" @"$OUT/sources.txt"
# 5. Dex (app + dependències)
"$BT/d8" --min-api 26 --lib "$ANDROID_JAR" --output "$OUT/dex" \
  $(find "$OUT/classes" -name '*.class') "$DEPS"/*.jar "$OUT"/aar/*/classes.jar
# 6. Muntar, alinear i signar
cp "$OUT/base.apk" "$OUT/unsigned.apk"
(cd "$OUT/dex" && "$JAVA_HOME/bin/jar" uf "$OUT/unsigned.apk" classes.dex)
"$BT/zipalign" -f 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"
KS="${SOUNDDS_KEYSTORE:-$PWD/../../soundds-android/soundds-release.keystore}"
if [ ! -f "$KS" ]; then
  "$JAVA_HOME/bin/keytool" -genkeypair -keystore "$KS" -alias soundds \
    -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=SoundDS, O=DetectStudio, C=ES" \
    -storepass soundds-detectstudio -keypass soundds-detectstudio
fi
"$BT/apksigner" sign --ks "$KS" --ks-pass pass:soundds-detectstudio \
  --key-pass pass:soundds-detectstudio \
  --out "$OUT/SoundDS-1.0.0.apk" "$OUT/aligned.apk"
"$BT/apksigner" verify --verbose "$OUT/SoundDS-1.0.0.apk"
"$BT/aapt2" dump badging "$OUT/SoundDS-1.0.0.apk" | head -8
ls -lh "$OUT/SoundDS-1.0.0.apk"
