#!/bin/sh
# 编译「Numen 按键补丁」并装进游戏 mods 目录。改完源码跑一次：./build.sh
set -e
cd "$(dirname "$0")"
MC="$HOME/Library/Application Support/minecraft"
JDK="$HOME/Library/Java/JavaVirtualMachines/temurin-17.jdk/Contents/Home/bin"
OUT=build; rm -rf "$OUT"; mkdir -p "$OUT/classes" "$OUT/deps"
# Numen 的引擎 numen_api 是嵌在 numen 主 jar 里的，先取出来当编译依赖
NUMEN=$(ls "$MC"/mods/numen-forge-*-all.jar | head -1)
python3 -I -c "
import zipfile,sys
z=zipfile.ZipFile(sys.argv[1]); n=[x for x in z.namelist() if 'numen_api' in x and x.endswith('.jar')][0]
open(sys.argv[2],'wb').write(z.read(n))" "$NUMEN" "$OUT/deps/numen_api.jar"
CP="$OUT/deps/numen_api.jar:$NUMEN"
for j in ftb-ultimine-forge sophisticatedbackpacks sophisticatedcore architectury; do CP="$CP:$(ls "$MC"/mods/$j*.jar | head -1)"; done
CP="$CP:$(find "$MC/libraries" -name '*.jar' | grep -v -E 'fmlloader-1.20.1-47.4.0|mclanguage-1.20.1-47.4.0|lowcodelanguage-1.20.1-47.4.0|javafmllanguage-1.20.1-47.4.0' | tr '\n' ':')"
"$JDK/javac" --release 17 -nowarn -proc:none -cp "$CP" -d "$OUT/classes" $(find src/main/java -name '*.java')
cp -R src/main/resources/. "$OUT/classes/"
(cd "$OUT/classes" && "$JDK/jar" --create --file ../numen-modkeys.jar .)
cp "$OUT/numen-modkeys.jar" "$MC/mods/numen-modkeys.jar"
echo "已装好：$MC/mods/numen-modkeys.jar（重开游戏生效）"
