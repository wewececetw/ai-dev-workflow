#!/usr/bin/env bash
# ai-dev-workflow 安裝腳本（bash 3.2 相容）
#
#   ./install.sh --global
#       第 0 層：把 global/claude-settings.deny.json 的 deny 規則合併進 ~/.claude/settings.json。
#       先備份，保留既有 allow 與其他設定，重複執行不會產生重複規則。
#
#   ./install.sh --project <path> [--stack dotnet|laravel|python] [--dry-run]
#       第 1～5 層：把 template/ 安裝到目標專案。已存在的檔案不覆蓋，只列出略過項目。
#
# 需要 python3。
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODE=""
PROJECT=""
STACK="dotnet"
DRY_RUN=0

usage() {
  sed -n '2,12p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --global) MODE="global" ;;
    --project) MODE="project"; shift; PROJECT="${1:-}" ;;
    --project=*) MODE="project"; PROJECT="${1#*=}" ;;
    --stack) shift; STACK="${1:-}" ;;
    --stack=*) STACK="${1#*=}" ;;
    --dry-run) DRY_RUN=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "未知參數：$1" >&2; usage; exit 2 ;;
  esac
  shift
done

if ! command -v python3 >/dev/null 2>&1; then
  echo "找不到 python3，無法安裝。" >&2
  exit 1
fi

if [[ "${MODE}" == "global" ]]; then
  TARGET="${HOME}/.claude/settings.json"
  python3 - "${SRC}/global/claude-settings.deny.json" "${TARGET}" "${DRY_RUN}" <<'PY'
import datetime, json, os, shutil, sys

src, target, dry = sys.argv[1], sys.argv[2], sys.argv[3] == "1"
deny_add = json.load(open(src, encoding="utf-8"))["permissions"]["deny"]

if os.path.exists(target):
    with open(target, encoding="utf-8") as f:
        text = f.read()
    try:
        data = json.loads(text) if text.strip() else {}
    except ValueError as e:
        print("settings.json 不是合法 JSON，未做任何修改：%s" % e, file=sys.stderr)
        sys.exit(1)
else:
    data = {}

perms = data.setdefault("permissions", {})
deny = perms.setdefault("deny", [])
added = [r for r in deny_add if r not in deny]
if not added:
    print("第 0 層 deny 規則已全部存在，不需修改：%s" % target)
    sys.exit(0)
deny.extend(added)

if dry:
    print("[dry-run] 會新增 %d 條 deny 規則：" % len(added))
    for r in added:
        print("  + " + r)
    sys.exit(0)

os.makedirs(os.path.dirname(target), exist_ok=True)
if os.path.exists(target):
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = target + ".backup-" + stamp
    shutil.copy2(target, backup)
    print("已備份：%s" % backup)
tmp = target + ".tmp"
with open(tmp, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
    f.write("\n")
os.replace(tmp, target)
print("已新增 %d 條 deny 規則到 %s" % (len(added), target))
for r in added:
    print("  + " + r)
PY
  exit 0
fi

if [[ "${MODE}" == "project" ]]; then
  if [[ -z "${PROJECT}" ]]; then
    echo "--project 需要指定路徑" >&2
    exit 2
  fi
  if [[ ! -f "${SRC}/stacks/${STACK}/workflow.json" ]]; then
    echo "不支援的 stack：${STACK}（可用：dotnet、laravel、python）" >&2
    exit 2
  fi
  mkdir -p "${PROJECT}"
  PROJECT="$(cd "${PROJECT}" && pwd)"

  copied=0
  skipped=0
  while IFS= read -r rel; do
    src_file="${SRC}/template/${rel}"
    dst_file="${PROJECT}/${rel}"
    if [[ -e "${dst_file}" ]]; then
      echo "略過（已存在）：${rel}"
      skipped=$((skipped + 1))
      continue
    fi
    if [[ "${DRY_RUN}" == 1 ]]; then
      echo "[dry-run] 會建立：${rel}"
    else
      mkdir -p "$(dirname "${dst_file}")"
      cp "${src_file}" "${dst_file}"
      case "${rel}" in
        .claude/hooks/*) chmod +x "${dst_file}" ;;
      esac
    fi
    copied=$((copied + 1))
  done < <(cd "${SRC}/template" && find . -type f ! -path './.claude/workflow.json' ! -name '.DS_Store' ! -path '*__pycache__*' | sed 's|^\./||' | sort)

  wf="${PROJECT}/.claude/workflow.json"
  if [[ -e "${wf}" ]]; then
    echo "略過（已存在）：.claude/workflow.json"
    skipped=$((skipped + 1))
  elif [[ "${DRY_RUN}" == 1 ]]; then
    echo "[dry-run] 會建立：.claude/workflow.json（stack=${STACK}）"
    copied=$((copied + 1))
  else
    mkdir -p "${PROJECT}/.claude"
    cp "${SRC}/stacks/${STACK}/workflow.json" "${wf}"
    echo "已建立：.claude/workflow.json（stack=${STACK}）"
    copied=$((copied + 1))
  fi

  # 本機檔案不進 git
  if [[ -d "${PROJECT}/.git" && "${DRY_RUN}" != 1 ]]; then
    ex="${PROJECT}/.git/info/exclude"
    mkdir -p "${PROJECT}/.git/info"
    for pat in "CLAUDE.local.md" ".claude/TEST_LOCK" ".claude/RED_PHASE" ".claude/acceptance-state.json" ".claude/maintenance-scope.md" ".claude/review-state.json"; do
      if [[ ! -f "${ex}" ]] || ! grep -qxF "${pat}" "${ex}"; then
        echo "${pat}" >> "${ex}"
        echo "已加入 .git/info/exclude：${pat}"
      fi
    done
  fi

  echo "完成：新增 ${copied} 個檔案，略過 ${skipped} 個已存在的檔案。目標：${PROJECT}"
  echo "下一步：編輯 CLAUDE.md 的專案名稱與領域規則，並確認 .claude/workflow.json 的指令符合專案。"
  exit 0
fi

usage
exit 2
