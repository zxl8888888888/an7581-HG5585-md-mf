# OpenAppFilter 内置源码

来源：`github.com/zxl8888888888/OpenAppFilter`（fork 自 `destan19/OpenAppFilter`），
本地集成版本 7.0.3 / LuCI 7.0。

## 目录

| 目录 | 包 |
| --- | --- |
| `open-app-filter/` | `appfilter` 用户态（`oafd`、`rule_manager`、`hnat.sh`） |
| `luci-app-oaf/` | `luci-app-oaf` 界面 |
| `oaf/` | `kmod-oaf` 内核模块 |

## 与上游的差异

- `src/fwx_feature_online.c` 替换为无 curl 的占位实现；固件不再做在线升级。
- `src/fwx_ubus.c` 增加 `import_feature` API，用于 Web/CLI 单独导入 `feature.bin`。
- `src/main.c` 在无有效特征库时以空库启动，等待导入。
- `src/fwx_client.c` / `fwx_main.c` 使用 `state->in` 和 `lan_dev` 指针判断 FORWARD
  方向，修复 6.18 内核上 `sk_buff`/`net_device` 偏移不一致导致的客户端/应用记录为空。
- `src/sqlite3.c`：内置 SQLite amalgamation，不依赖 feed 的 `libsqlite3`。
- `files/appfilter.init` 默认 `disable_hnat=1`；`files/hnat.sh` 启动即关闭 flow offload。
- `appfilter` 包不安装 `feature.bin`（特征库由 `package/oaf-feature` 单独安装）。

## 版本

- appfilter: 7.0.3-r9
- luci-app-oaf: 7.0-r9
- kmod-oaf: 6.18.60-r9
