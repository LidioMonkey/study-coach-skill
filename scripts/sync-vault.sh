#!/bin/bash
# sync-vault.sh — Vault 同步工具（供 Hermes Skill 调用）
#
# 用法：
#   bash sync-vault.sh pull          # 从 OSS 拉取到本地
#   bash sync-vault.sh push          # 从本地推送到 OSS
#   bash sync-vault.sh full [path]   # 指定文件：先拉取→再推送

VAULT_LOCAL="/root/obsidian-vault"
OSS_PATH="oss://hyh-note/"

case "$1" in
  pull)
    echo "[sync] Pulling from OSS..."
    ossutil sync "$OSS_PATH" "$VAULT_LOCAL/" -f -u
    echo "[sync] Pull done."
    ;;
  push)
    echo "[sync] Pushing to OSS..."
    bash /root/obsidian-backups/sync.sh
    echo "[sync] Push done."
    ;;
  full)
    # 对指定文件执行完整同步流程：pull → 用户修改 → push
    FILEPATH="$2"
    if [ -z "$FILEPATH" ]; then
      echo "Usage: sync-vault.sh full <relative-path>"
      exit 1
    fi
    echo "[sync] Pull + prepare for: $FILEPATH"
    ossutil sync "$OSS_PATH" "$VAULT_LOCAL/" -f -u
    echo "[sync] Ready. Modify $VAULT_LOCAL/$FILEPATH, then run 'sync-vault.sh push'"
    ;;
  *)
    echo "Usage: sync-vault.sh {pull|push|full <path>}"
    exit 1
    ;;
esac
