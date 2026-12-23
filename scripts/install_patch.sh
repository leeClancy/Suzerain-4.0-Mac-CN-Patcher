#!/bin/bash
set -euo pipefail

PATCH_DIR="$(cd "$(dirname "$0")/StandaloneOSX" && pwd)"
GAME_OSX="$HOME/Library/Application Support/Steam/steamapps/common/Suzerain/SuzerainMac.app/Contents/Resources/Data/StreamingAssets/aa/StandaloneOSX"
BACKUP_OSX="$HOME/Library/Application Support/Steam/steamapps/common/Suzerain/_patch_backup_4.0.0.2.220/StandaloneOSX"

if [ ! -d "$GAME_OSX" ]; then
  echo "错误：未找到游戏目录 $GAME_OSX"
  exit 1
fi

mkdir -p "$BACKUP_OSX"

count=0
for f in "$PATCH_DIR"/*.bundle; do
  base="$(basename "$f")"
  if [ ! -f "$GAME_OSX/$base" ]; then
    echo "警告：游戏目录中不存在 $base，跳过（可能游戏版本不匹配）"
    continue
  fi
  if [ ! -f "$BACKUP_OSX/$base" ]; then
    cp -p "$GAME_OSX/$base" "$BACKUP_OSX/$base"
  fi
  cp -f "$f" "$GAME_OSX/$base"
  chmod 644 "$GAME_OSX/$base"
  count=$((count + 1))
done

echo "安装完成：已备份原版至 ${BACKUP_OSX}，并安装 ${count} 个汉化资源包至 ${GAME_OSX}"
