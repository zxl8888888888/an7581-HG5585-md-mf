#!/usr/bin/env bash
# 下载全部源码包并编译单机型固件，产物按机型分目录收集。
set -euo pipefail

MODEL="${1:?缺少机型名}"
PROFILE="${2:?缺少 target profile}"
SUBTARGET="${3:-an7581}"
case "$SUBTARGET" in
  an7581|an7583) ;;
  *) echo "::error::不支持的 Airoha 子目标: ${SUBTARGET}"; exit 1 ;;
esac
REPO="${GITHUB_WORKSPACE:?缺少 GITHUB_WORKSPACE}"
SRC="$REPO/ponwrt"
BIN="bin/targets/airoha/${SUBTARGET}"
cd "$SRC"

group(){ echo "::group::$*"; }
endg(){ echo "::endgroup::"; }

group "下载源码包"
# 首次并行下载，个别源失败时用单任务重试补齐
make -j"$(nproc)" download || make -j1 download
endg

group "编译固件 ($MODEL / $SUBTARGET)"
set +e
make -j"$(nproc)" V=s > "$REPO/build-${MODEL}.log" 2>&1
RC=$?
set -e
tail -n 25 "$REPO/build-${MODEL}.log"
if [ "$RC" -ne 0 ]; then
  echo "::error::编译失败，关键错误："
  grep -nE "Error [0-9]|error:|failed to build|No such file|fatal:|Killed" \
    "$REPO/build-${MODEL}.log" | tail -n 60 || true
  echo "::error::末尾 200 行日志："
  tail -n 200 "$REPO/build-${MODEL}.log"
  exit "$RC"
fi
endg

# ---------------------------------------------------------------
# 校验：CPU AES 加速是否真的编进了内核
#   prepare.sh 只改了 target 的 config-6.18，若上游内核 Kconfig 里符号
#   改名/合并，kconfig 会静默丢弃，固件就等于没加速。这里读真实生成的
#   内核 .config 复核；缺失只告警不阻塞出包，但会把结果打进日志，
#   刷机后可据此核对 /proc/crypto。
# ---------------------------------------------------------------
group "校验内核 AES 加速"
if [ "$MODEL" != "xg-040g-mf" ]; then
  echo "跳过：$MODEL 按需求未启用 AES 加速（仅 XG-040G-MF 加）"
else
  KCFG_BUILT="$(find "$SRC/build_dir" -maxdepth 4 -type f -path '*linux-airoha*/linux-*/.config' 2>/dev/null | head -1)"
  if [ -n "$KCFG_BUILT" ]; then
    echo "内核配置: ${KCFG_BUILT#$SRC/}"
    if grep -qE '^CONFIG_CRYPTO_AES_ARM64_CE_BLK=y$' "$KCFG_BUILT"; then
      echo "AES 硬件加速: 已编入（ARMv8 Crypto Extensions）"
    elif grep -qE '^CONFIG_CRYPTO_AES_ARM64_BS=y$' "$KCFG_BUILT"; then
      echo "::warning::仅 NEON 位切片生效（无 CE），仍快于通用 C 实现"
    else
      echo "::warning::内核配置里没有 AES 加速项，本次固件未加速"
    fi
    grep -E '^CONFIG_CRYPTO_(AES_ARM64|GHASH_ARM64_CE)' "$KCFG_BUILT" || true
    grep -qE '^CONFIG_CRYPTO_DEV_EIP93=' "$KCFG_BUILT" && echo "EIP93 独立加密引擎: 已启用"
  else
    echo "::warning::未定位到内核 .config，跳过校验"
  fi
fi
endg

group "收集产物并按规则重命名"
OUT="$REPO/output/$MODEL"
mkdir -p "$OUT"
find "$BIN" -maxdepth 1 -type f \
  \( -name "*${PROFILE}*sysupgrade*" -o -name "*${PROFILE}*squashfs*" \) \
  -exec cp -v {} "$OUT/" \;
# 兜底：若 profile 名未出现在文件名里，收集该机型全部 sysupgrade 固件
if [ -z "$(ls -A "$OUT")" ]; then
  find "$BIN" -maxdepth 1 -type f \
    -name "*sysupgrade*" -exec cp -v {} "$OUT/" \;
fi
if [ -z "$(ls -A "$OUT")" ]; then
  echo "::error::未找到 sysupgrade 固件"
  exit 1
fi

# 命名规则：arioha-<机型>-R<NN 递加>-B26-<月>-<日>
# R 号来自 config/REVISION（每轮发版 +1），日期按北京时间
source "$REPO/scripts/name-firmware.sh"
FWNAME="$(firmware_basename "$MODEL" "$REPO/config/REVISION")"
MAIN="$(find "$OUT" -maxdepth 1 -type f -name '*sysupgrade*.itb' -print -quit)"
[ -n "$MAIN" ] || MAIN="$(find "$OUT" -maxdepth 1 -type f -name '*sysupgrade*' -print -quit)"
if [ -z "$MAIN" ]; then
  echo "::error::未定位到 sysupgrade 主固件"
  exit 1
fi
mv -v "$MAIN" "$OUT/${FWNAME}.itb"
echo "固件名: ${FWNAME}.itb"

{
  echo "固件名:   ${FWNAME}.itb"
  echo "机型:     $MODEL"
  echo "Profile:  $PROFILE"
  echo "子目标:   airoha/$SUBTARGET"
  echo "原始产物: $(basename "$MAIN")"
  echo "源码:     $(git -C "$SRC" log -1 --format='pbs05/ponwrt %h %cd' --date=short 2>/dev/null || echo pbs05/ponwrt)"
  echo "构建:     GitHub Actions run ${GITHUB_RUN_NUMBER:-local}"
} > "$OUT/${FWNAME}-BUILD-INFO.txt"
# 只保留统一命名后的固件与构建信息，避免旧名产物混进 Release
find "$OUT" -maxdepth 1 -type f \
  ! -name "${FWNAME}.itb" ! -name "${FWNAME}-BUILD-INFO.txt" -delete
ls -lh "$OUT"
endg
