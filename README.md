# AN7581 FTTR 光猫第三方固件

基于 [pbs05/ponwrt](https://github.com/pbs05/ponwrt)（OpenWrt main / 内核 6.18，APK 包管理）为 Airoha AN7581 平台 FTTR 光猫定制的固件，GitHub Actions 全自动构建，产物发布在 [Releases](https://github.com/luxinxin0378-create/an7581-HG5585-md-mf/releases)。

## 支持机型

| 机型 | 平台 | 说明 |
|---|---|---|
| 烽火 XG-040G-MD      | AN7581 | FTTR 主猫 |
| 烽火 XG-040G-MF      | AN7583 | FTTR 主猫 |
| 烽火 HG5382a         | AN7581 | FTTR 主猫 |
| 中兴 HG5585F-CT / CU | AN7581 | FTTR 主猫 |
| 华三 HM2004-DU | AN7581 + MT7916 | FTTR 母猫（首刷前务必备份 factory 分区） |

## 固件版本

| 版本 | 后缀 | 定位 |
|---|---|---|
| 正式版 | `B26` | 五机型全家桶，功能完整 |
| 个人版 | `P26` | MD/MF 专享，QModem 4G/5G 全功能 + 更多插件 |
| 光猫版 | `O26` | 极简 PON 桥接，仅基础光猫功能 |

## 本次构建内容（2026-11-24）

- **代理换装 PassWall**：正式版 / 个人版同步从 PassWall2 换为 PassWall，内置 **Xray 核心**开箱即用（VLESS/VMess/Trojan/SS 全协议）；SingBox/SS-Rust/Haproxy 等多余内核已裁剪（单核省 ~30MB）
- **默认时区 Asia/Shanghai**：开机即北京时间（CST-8），NTP 服务器为国内源（ntp.aliyun.com / ntp.tencent.com / cn.pool.ntp.org），LuCI 时区下拉可正常选择（zoneinfo-core/asia 已入包）——VMess/TLS 握手对时间敏感，已消除时间偏差故障点
- **个人版新增五插件**：
  - **iStore 应用商店**（linkease 官方，ipk/apk 双前端，界面中文，在线一键装插件）
  - **LibreSpeed 测速**（本地 Go 后端，浏览器开箱即测）
  - **ZeroTier 异地组网**（官方中文界面）
  - **USB 打印机共享**（p910nd + kmod-usb-printer）
  - **NFS 共享**（nfs-kernel-server 全家 + LuCI 中文界面）

## 全版本内置

- **远程访问**：不集成 ddnsto（按用户要求移除，请用 WireGuard/Tailscale 等自建方案）
- 常用插件全家桶：SmartDNS / 硬盘休眠 / UPnP / SQM 智能队列（全中文）
- EIP93 硬件加密引擎 + cryptodev、**CPU AES 硬件加速（ARMv8 Crypto Extensions / NEON 位切片，仅 XG-040G-MF）**、CPU 超频（devmem 路径）、airoha NPU 界面
- 概览页 CPU 频率 / 温度 / 编译时间全部正常显示（autocore + 直读内核节点）
- 中文界面（luci-i18n-zh-cn）、Argon 主题、kmod-tcp-bbr、TCP/RPS 调优
- 个人版另有：QModem 全功能 v3.2.0（短信转发 / TTL 修整 / QFirehose）、USB 4G/5G 驱动栈（QMI/PPP/MT7xx）、FileBrowser、SMB 开箱即用、CPU 频率调节界面

## 按需求移除（不回滚）

- PassWall / Xray / sing-box、上网时间控制（accesscontrol）、微信推送（wechatpush）
- ddnsto 远程访问、Tailscale
- 网络唤醒（WOL）、网络带宽监视器（nlbwmon）、AdGuard Home

构建脚本里有反向断言：这些包一旦被依赖残留带入 `CONFIG_PACKAGE_*=y`，构建直接失败，不会悄悄进固件。

## 刷机注意

- **HM2004-DU 首刷必做**：先备份 factory 分区（决定路由模式的原厂数据）
  ```sh
  cat /proc/mtd   # 确认 factory 分区编号
  dd if=/dev/mtd5 of=/tmp/factory.bin   # 编号按实际替换
  ```
- 通用升级：LuCI「系统 → 备份/升级」上传对应 `.itb`，保留配置升级
- 刷机有变砖风险，请自备 TTL 恢复手段

## R11 变更（2026-12-12）

- **HG5382A**：移除 QModem 全家（含短信转发）和打印服务器（p910nd / kmod-usb-printer / printer-support）；MD/MF 保持原有 QModem 与打印功能。
- **HG5382A / MD（AN7581）**：软件 AES 路径更新为 ARM64 + NEON/bit-sliced（BS）+ XTS，关闭 ARMv8 Crypto Extensions 指令路径（AN7581 Cortex-A53 不支持）。
- **XG-040G-MF（AN7583）**：硬件 AES 保持 ARMv8 Crypto Extensions，并补齐 NEON 回退、BS、XTS；构建时新增实际内核 `.config` 断言。
- **OAF**：修正 feed 中 `open-app-filter` 目录漏清理导致旧版 appfilter/kmod 混装的问题；新固件强制使用本地 7.0.3-r10。
- 三机型回归测试与构建前 AES/QModem/打印包断言全部通过后才允许出包，版本升到 **R11**。

## OAF 家长控制（内置）

自 R09 起，HG5382A / MD / MF 固件自动编入 OAF；R10 增加主程序与 LuCI 的接口配对检查，防止旧 `appfilter` 主程序与新版 `fwx/common` 界面混装导致特征库导入失败：

- `package/OpenAppFilter/`：`appfilter`（用户态）、`luci-app-oaf`（界面）、`oaf`（内核模块）源码
- `package/oaf-feature/`：独立特征库 `feature.bin`（887 应用，v4.0）
- `config/seed.config`、`extra/seed-personal.config`、`extra/seed-pon.config` 已选中
  `appfilter` / `kmod-oaf` / `luci-app-oaf` / `oaf-feature` 及依赖
- `scripts/prepare.sh` 会把两个 package 目录复制进 PonWrt 构建树，并调用 `scripts/check-oaf-interface.py` 校验：
  - 内核模块含 FORWARD 方向修复
  - 用户态含 `import_feature` API，并注册 `fwx/common`
  - LuCI 调用 `fwx/common`，不得再调用旧 `appfilter` 对象
  - `appfilter` 包不内嵌 `feature.bin`，不依赖 libcurl
  - LuCI 含“导入特征库”标签
  - 特征库 SHA256 必须匹配
- `tests/` 回归测试在 GitHub Actions 三机型编译前运行，接口不匹配时会直接阻断构建
- 特征库与应用端仍是分开的：升级 `appfilter` 不会覆盖 `feature.bin`；特征库可在
  LuCI「应用过滤 → 特征库 → 导入特征库」或 `ubus call fwx common` 单独导入校验。
- HNAT/flow offload 默认关闭，避免硬件转发绕过 OAF；如改回 `disable_hnat=0`，
  会出现用户列表无应用、应用记录为空。

## 构建

- 推送到 `main`（`config/**`、`scripts/**`、`package/**` 变更）自动触发正式版构建
- 手动触发：Actions 页 `build-personal.yml`（个人版）、`build-pon.yml`（光猫专版）
- 脚本结构：`scripts/prepare.sh`（正式版）、`extra/prepare-personal.sh`（个人版）、`extra/prepare-pon.sh`（光猫版）；包清单见 `config/seed.config`、`extra/seed-*.config`

## 致谢

[pbs05/ponwrt](https://github.com/pbs05/ponwrt) · [Openwrt-Passwall](https://github.com/Openwrt-Passwall) · [linkease/iStore](https://github.com/linkease/istore) · immortalwrt 团队
