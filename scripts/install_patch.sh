#!/bin/bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
PATCH_DIR="${ROOT_DIR}/StandaloneOSX"
META_PATCH="${ROOT_DIR}/Metadata/global-metadata.dat"

GAME_DATA="$HOME/Library/Application Support/Steam/steamapps/common/Suzerain/SuzerainMac.app/Contents/Resources/Data"
GAME_OSX="${GAME_DATA}/StreamingAssets/aa/StandaloneOSX"
GAME_META="${GAME_DATA}/il2cpp_data/Metadata/global-metadata.dat"

BACKUP_ROOT="$HOME/Library/Application Support/Steam/steamapps/common/Suzerain/_patch_backup_4.0.0.2.220"
BACKUP_OSX="${BACKUP_ROOT}/StandaloneOSX"
BACKUP_META="${BACKUP_ROOT}/Metadata/global-metadata.dat"

if [ ! -d "${GAME_OSX}" ]; then
  echo "错误：未找到游戏目录 ${GAME_OSX}"
  exit 1
fi

mkdir -p "${BACKUP_OSX}" "${BACKUP_ROOT}/Metadata"

count=0
for f in "${PATCH_DIR}"/*.bundle; do
  base="$(basename "$f")"
  if [ ! -f "${GAME_OSX}/${base}" ]; then
    echo "警告：游戏目录中不存在 ${base}，跳过（可能游戏版本不匹配）"
    continue
  fi
  if [ ! -f "${BACKUP_OSX}/${base}" ]; then
    cp -p "${GAME_OSX}/${base}" "${BACKUP_OSX}/${base}"
  fi
  cp -f "$f" "${GAME_OSX}/${base}"
  chmod 644 "${GAME_OSX}/${base}"
  count=$((count + 1))
done

meta_msg="未安装元数据补丁"
if [ -f "${META_PATCH}" ] && [ -f "${GAME_META}" ]; then
  if [ ! -f "${BACKUP_META}" ]; then
    cp -p "${GAME_META}" "${BACKUP_META}"
  fi
  cp -f "${META_PATCH}" "${GAME_META}"
  chmod 644 "${GAME_META}"
  meta_msg="并更新 global-metadata.dat"
fi

echo "安装完成：已备份原版至 ${BACKUP_ROOT}，安装 ${count} 个汉化资源包至 ${GAME_OSX} ${meta_msg}"
