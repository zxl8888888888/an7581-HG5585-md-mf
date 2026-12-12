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
# 读取真实生成的内核 .config，防止 Kconfig 静默丢弃加速配置后照常出包。
# ---------------------------------------------------------------
group "校验内核 AES 加速"
KCFG_BUILT="$(find "$SRC/build_dir" -maxdepth 4 -type f -path '*linux-airoha*/linux-*/.config' 2>/dev/null | head -1)"
if [ -z "$KCFG_BUILT" ]; then
  echo "::error::未定位到内核 .config，无法验证 AES 配置"
  exit 1
fi
echo "内核配置: ${KCFG_BUILT#$SRC/}"
if [ "$MODEL" = "xg-040g-mf" ]; then
  for s in CONFIG_CRYPTO_AES_ARM64_CE CONFIG_CRYPTO_AES_ARM64_CE_BLK \
           CONFIG_CRYPTO_AES_ARM64_NEON_BLK CONFIG_CRYPTO_AES_ARM64_BS \
           CONFIG_CRYPTO_GHASH_ARM64_CE CONFIG_CRYPTO_XTS; do
    grep -qE "^${s}=y$" "$KCFG_BUILT" || {
      echo "::error::MF 缺少 ARMv8 AES 硬件/回退配置（${s}=y）"
      exit 1;
    }
  done
  if grep -qE '^CONFIG_KERNEL_MODE_NEON=y$' "$KCFG_BUILT"; then
    echo "MF AES 硬件加速: 已编入（ARMv8 Crypto Extensions + NEON 回退）"
  else
    echo "::error::MF 缺少 CONFIG_KERNEL_MODE_NEON=y，ARMv8 AES 无法启用"
    exit 1
  fi
elif [ "$MODEL" = "xg-040g-md" ] || [ "$MODEL" = "hg5382a" ]; then
  for s in CONFIG_CRYPTO_AES CONFIG_CRYPTO_AEAD CONFIG_CRYPTO_AES_ARM64 \
           CONFIG_CRYPTO_AES_ARM64_NEON_BLK CONFIG_CRYPTO_AES_ARM64_BS \
           CONFIG_CRYPTO_XTS; do
    grep -qE "^${s}=y$" "$KCFG_BUILT" || {
      echo "::error::HG5382A / MD 缺少 ARM64/NEON 软件 AES 配置（${s}=y）"
      exit 1;
    }
  done
  if grep -qE '^CONFIG_CRYPTO_(AES_ARM64_CE|AES_ARM64_CE_BLK|AES_ARM64_CE_CCM|GHASH_ARM64_CE)=y$' "$KCFG_BUILT"; then
    echo "::error::HG5382A / MD 不应启用 ARMv8 Crypto Extensions CE 指令路径"
    exit 1
  fi
  echo "HG5382A / MD AES 软件加速: 已编入（ARM64/NEON/BS，CE 指令关闭）"
fi
grep -E '^CONFIG_CRYPTO_(AES|AEAD|AES_ARM64|GHASH_ARM64_CE)' "$KCFG_BUILT" || true
if grep -qE '^CONFIG_CRYPTO_DEV_EIP93=[ym]$' "$KCFG_BUILT"; then
  echo "EIP93 独立加密引擎: 已启用"
else
  echo "::warning::EIP93 独立加密引擎未启用"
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
