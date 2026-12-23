#!/bin/bash
set -euo pipefail

GAME_DATA="$HOME/Library/Application Support/Steam/steamapps/common/Suzerain/SuzerainMac.app/Contents/Resources/Data"
GAME_OSX="${GAME_DATA}/StreamingAssets/aa/StandaloneOSX"
GAME_META="${GAME_DATA}/il2cpp_data/Metadata/global-metadata.dat"

BACKUP_ROOT="$HOME/Library/Application Support/Steam/steamapps/common/Suzerain/_patch_backup_4.0.0.2.220"
BACKUP_OSX="${BACKUP_ROOT}/StandaloneOSX"
BACKUP_META="${BACKUP_ROOT}/Metadata/global-metadata.dat"

if [ ! -d "${BACKUP_OSX}" ]; then
  echo "错误：未找到备份目录 ${BACKUP_OSX}"
  exit 1
fi

count=0
for f in "${BACKUP_OSX}"/*.bundle; do
  base="$(basename "$f")"
  cp -pf "$f" "${GAME_OSX}/${base}"
  count=$((count + 1))
done

if [ -f "${BACKUP_META}" ]; then
  cp -pf "${BACKUP_META}" "${GAME_META}"
fi

echo "还原完成：已从 ${BACKUP_ROOT} 恢复 ${count} 个原版资源包及 global-metadata.dat。"
