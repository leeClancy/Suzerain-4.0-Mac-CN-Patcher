#!/bin/bash
set -euo pipefail

GAME_OSX="$HOME/Library/Application Support/Steam/steamapps/common/Suzerain/SuzerainMac.app/Contents/Resources/Data/StreamingAssets/aa/StandaloneOSX"
BACKUP_OSX="$HOME/Library/Application Support/Steam/steamapps/common/Suzerain/_patch_backup_4.0.0.2.220/StandaloneOSX"

if [ ! -d "$BACKUP_OSX" ]; then
  echo "错误：未找到备份目录 $BACKUP_OSX"
  exit 1
fi

count=0
for f in "$BACKUP_OSX"/*.bundle; do
  base="$(basename "$f")"
  cp -pf "$f" "$GAME_OSX/$base"
  count=$((count + 1))
done

echo "还原完成：已从 ${BACKUP_OSX} 恢复 ${count} 个原版资源包。"
