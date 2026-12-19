# Mosaico Iris 安装包校验

## 2026-12-19 软件重启复测

同一块 ESP-Mosaico 使用 Vibe Mode 0.4.1、Recovery ABI 2 和布局版本 5。两次安装均通过 System Update 写入相同的分区表和各自的应用。设备回报的 bootloader 摘要未变。Bridge 保持使用 macOS arm64 版 `1.3.1-rc.1`。

### 复现条件和定位

- `1.3.1-rc.1` 首次安装通过健康检查。用户确认用量可见、翻页和旋转正常，Bridge 的 Mosaico 菜单有显示组合且隐藏固件更新。断电再开机及 Vibe Mode 往返均成功。
- 保持 Bridge 加密连接，通过 USB 执行两次官方 `iris restart`，均使用默认 250 ms 延迟。两次 Gateway 操作用时 13.408 和 13.439 秒。新会话均报告 `ESP_RST_WDT`（7），崩溃计数从 0 升至 1。首次诊断没有核心转储，未取得故障 PC。稳定运行 30 秒后计数会清零，复测须在此之前采样。
- `1.3.1-rc.2` 使用官方 `f58f4f9e` 的 ESP-Iris 运行时，恢复适配器、底座、SDK、PSRAM XIP、看门狗配置及其他锁定依赖版本保持一致。两次构建的有效配置和分区表逐字节相同。反汇编确认原版 `esp_restart_noos_inner` 直接调用 `esp_cpu_reset`，新版经 `esp_iris_s31_restart_cpu_reset` 判断重启来源，Iris 发起的本核复位调用 `esp_rom_software_reset_system`。实现范围见 [Iris 依赖说明](../../firmware/targets/esp_mosaico/IRIS_UPSTREAM.md)。

### 构建和主机检查

普通版使用干净的 ESP-IDF v6.1，Iris 使用固定提交 `7b9cc1ac`。应用分别为 5,462,704 和 5,833,424 字节。普通版没有链接 ESP-Iris。官方固件和社区包校验均通过，单独生成的固件与社区包中的固件一致。ESP-Iris 现有的复位、运行时、崩溃恢复、Gateway、USB 关机及崩溃诊断测试共 83 项通过。

### 实机结果

对同一设备安装一次 `1.3.1-rc.2`，固件包 SHA-256 为 `949a3391e3dcc3809284976f73cf77d23bfc19f02e4fc469b45e1c1f0073b9aa`。系统回执为 `healthy=true`、`validated=true`，运行应用的 ELF 摘要与本地构建匹配。

| 固件 | `iris restart` 用时（秒） | 复位原因 | 启动后首次读取的崩溃计数 |
| --- | --- | --- | --- |
| 1.3.1-rc.1 | 13.408、13.439 | 两次均为看门狗复位 7 | 均为 1 |
| 1.3.1-rc.2 | 4.310、4.366、4.356、4.352、4.353 | 五次均为软件复位 3 | 均为 0 |

用时取 Gateway 操作创建至完成的时间。每次复测均确认启动编号变化。新版在开机约 2.1 秒首次读回复位原因，随后确认主应用 VALID、Bridge 加密重连、`update.vibe.v1` 存在、`ota.folder.v1` 缺失且应用写入器关闭。未连接 UART0。对照支持 S31 软件复位路径的判断，无法还原旧固件触发看门狗时的精确指令。

### Vibe Mode 返回应用时的 USB 异常

第四次软件重启后进入 Vibe Mode 0.4.1 成功，复位原因 3。执行 `iris run-app` 后用户确认屏幕回到 QuotaFrame，Bridge 加密重连。Mac 未重新枚举 USB，Gateway 等待超时。重新插线后未立即恢复。约四分钟后两个串口重新出现，设备回报上电复位 1，应用有效，崩溃计数 0。在此期间主机未再发出重启命令。无法据此确定供电变化的原因或失联期间的复位次数。第五次软件重启在 USB 恢复后执行，启动前设备已运行 44.6 秒。

保留已安装的 `1.3.1-rc.2`，在同一台 Mac 上用 `iris test enter-recovery` 和 `iris run-app` 单独复测三轮。互相核对 macOS USB 设备树、两个 CDC 串口、Iris 控制与数据会话及 Bridge 日志。第一、三轮在确认 Vibe Mode 状态后立即返回，第二轮额外停留 30 秒。

| 轮次 | 从 Vibe Mode 断开到两个应用串口出现 | 从发出返回命令到收到健康回执 |
| --- | --- | --- |
| 1 | 约 3.7 秒 | 约 8.1 秒 |
| 2 | 约 3.7 秒 | 约 8.9 秒 |
| 3 | 约 3.7 秒 | 约 8.1 秒 |

三轮均自动恢复 USB 和加密 BLE 连接。每轮往返的启动编号按预期变化，复位原因均为 3，崩溃计数为 0。应用 ELF 摘要、分区表、bootloader 和上次安装操作编号保持一致，回读主镜像为 VALID。复测没有重刷、拔插数据线或手工复位。先前一次 USB 超时未复现，原因未确定。若再次超时，保留设备现场并检查 USB 枚举及 Gateway 会话，避免重发命令覆盖证据。

## 2026-12-12 候选 1.3.1-rc.1

基于 QuotaFrame `6ec0de8`，保留 1.3.0 的显示组合功能。两个目标均为 ESP32-S31、16 MiB。实现与复现步骤见[生成社区包](../../firmware/targets/esp_mosaico/README.md#生成社区包)。以下结果来自本地构建、主机测试和官方工具的本地模拟服务。

| 项目 | 结果 |
| --- | --- |
| 普通版 | 干净 ESP-IDF v6.1，应用 5,462,704 字节，原双槽各 7 MiB。原始 OTA BIN 与 full 中的应用逐字节一致 |
| Iris 版 | 干净 ESP-IDF `7b9cc1ac`，应用 5,832,688 字节，`main_app` 容量 7,274,496 字节 |
| 桌面端 | Bridge 639 项测试，632 通过、7 跳过。Apple Silicon DMG 只读挂载后核对 ad hoc 签名、架构及版本 |
| 其他构建 | 其余五款普通固件、协议测试应用与 Mosaico 逻辑测试应用编译通过，未在板上执行测试 |
| 包格式 | 两个固定版本的官方工具生成相同的 `.irisfw`。官方 CLI 验证社区 ZIP，含 13 个文件，内嵌固件与独立包逐字节一致 |
| 错误输入 | 构建目录混用、旧版点子中心工具、应用摘要损坏、夹带 bootloader 或 ZIP 多余文件均被拒绝 |

- `.irisfw` 的 SHA-256 为 `e2a54202921f2ab338317167d6fc56fc2518f249ab7cc164abdc434fbc9228a6`。写入计划为 `0x8000` 的分区表和 `0x210000` 的应用。
- 社区项目 ZIP 的 SHA-256 为 `7ea4b5b6116eb04e19ebd868131192597d4d76c4cdeb9179cde8884e39488006`。官方本地测试服务以旧版 `1.2.1-iris.10-channel` 重新打包的项目模拟升级，确认草稿不可见、旧快照可读、模拟安装码沿用、重复版本返回 409。用 0.2.0、0.2.1、0.4.1 三种恢复系统版本参数请求设备资源，核对中英文分发文件及摘要。0.1.9 和 8 MiB 的不兼容请求被拒绝。
- 在主机运行实际 `ble_identity.cpp` 并用 Bridge 解析两种渠道在健康确认前后的状态。使用普通版完整应用通过模拟传输发送 1,897 个固件分块，重组结果一致。相同输入遇到 Iris 或同时声明两种渠道的设备时均未发送 OTA 命令。Bridge 和通用发布装配器均拒绝 Iris 原始 BIN。

### 打包时的验收清单

1. 先保存原应用数据，确认已有兼容 Vibe Mode。仅用候选 `.irisfw` 通过 System Update 安装，记录首次启动、健康回执、版本和屏幕状态。
2. 用同版 Bridge 确认配对或自动重连、真实用量和时间同步、显示组合、触控、AI 键、自动旋转。检查无该设备的升级菜单或通知。多设备场景再核对普通设备仍有升级入口。
3. 冷启动并重新进入 Vibe Mode，确认可返回应用。普通版 BLE 双槽切换需在普通设备上独立验收。
4. 正式投稿后再确认服务端受理、审核、真实安装码与设备网络升级。12 月 19 日的实机记录见本文开头。

最近一次有实机证据的版本为 `1.2.1-iris.10-channel`，见下文。以下早期记录采用当时的构建配置，当前两种渠道已分开使用不同分区表与 SDK。

## 2026-11-06 初版候选包本地校验

- ESP-IDF v6.1 分别编译普通版和 Iris 版；两个构建使用同一分区布局和版本号，Iris 版固定启用 `CONFIG_MOSAICO_VIBE_MANAGED`，普通版关闭该设置。两种应用均可放入各 `0x6f0000` 的应用槽。
- 原生 `flash`、`bootloader-flash` 清单指向固定 utils 子模块中的官方 bootloader；完整镜像包含与官方 manifest 摘要一致的 Vibe Mode 0.2.1。合并后逐段核对输入字节。
- 官方 Iris 构建器及 Ideas 固件校验器接受 `.irisfw`。包内仅有分区表和应用两个组件，目标地址分别为 `0x8000`、`0x210000`；不包含 bootloader、Vibe Mode、NVS 或 sysmeta 镜像。
- 官方 Ideas 发布包生成器和校验器接受社区 ZIP，包括封面、简介、字体许可及独立的中英文展示文件。
- 主机执行实际 `ble_identity.cpp` 状态生成代码，并交给 Bridge 状态解析及 OTA 准入检查：普通版允许更新，Iris 版因没有 OTA 能力被拒绝；Iris 版保留用量、时间同步及屏幕控制能力。
- 将普通构建同时用于两个渠道、将 Iris 构建同时用于两个渠道，以及交换两个构建目录，均在生成输出前被打包器拒绝。归档内应用逐字节对应 Iris 构建，普通 OTA BIN 对应普通构建，两者摘要不同。
- 现有协议测试应用连同新增的禁用 OTA 状态用例编译通过；测试镜像未在设备执行。
- 错误应用摘要、社区包中的 bootloader、旧版 QuotaFrame 分区表及外层 ZIP 未声明文件均被官方工具拒绝。
- Bridge 现有 626 项测试执行完成，7 项跳过；包含目标 registry、OTA 容量、完整镜像及 Release 装配检查。另核对变更文档的本地链接和 Git whitespace。

## 2026-11-08 实机安装

- 在 ESP-Mosaico Vibe Mode 0.2.1、Recovery ABI 2 / layout version 5 上通过官方 System Update 安装候选包。Vibe Mode 再次进入后，读回的持久化结果为 `0`，操作 ID 与本次写入一致，分区表摘要与包内目标摘要一致，bootloader 摘要未变。
- 写入后的应用启动验收失败：用户观察到黑屏，macOS 未枚举 QuotaFrame USB CDC，BLE 扫描未发现 QuotaFrame 广播。Iris 返回 `outcome_unknown`；应用无 Iris 健康回执与实机无运行信号是两项独立证据。
- 按 AI 键复位可恢复 Vibe Mode 0.2.1。随后只执行普通重启，未重写固件，仍未观察到 QuotaFrame USB 枚举。BLE 同步和 OTA 拒绝未能进入实机测试。
- 重新插线并按 BOOT 开机后，ROM 下载模式识别到同一块板。通过同一次只读连接核对了分区表和 `main_app`，分区表 SHA-256 与包一致，ROM 计算的完整应用 MD5 与包内应用一致。
- `otadata` 中唯一有效 CRC 的记录为 `seq=1`、`state=0x4 (ABORTED)`，另一条为空。双槽布局下序号 1 指向 `ota_0`。该记录表明应用启动尝试未完成 OTA 启动确认，具体停止位置尚待启动日志确认。

### PSRAM XIP 对照

- FluidBox 和 Webcam 的有效配置均关闭 PSRAM XIP，应用都从 `0x210000` 启动。FluidBox 在显示验证后由 Iris 运行时报告健康，Webcam 在摄像头初始化后直接调用 ESP-IDF 的 OTA 确认接口。[固定版本的官方示例](../../firmware/targets/esp_mosaico/vendor/esp-mosaico-utils/mosaico-tools/templates/hello_world/sdkconfig.defaults) 启用 PSRAM XIP。
- 对照固件 `1.2.1-iris.3-xipoff` 使用同一份 QuotaFrame 源码、ESP-IDF v6.1 及其本地链接脚本修改。有效配置的差异仅涉及 PSRAM XIP 及其三个关联选项。分区表逐字节一致，应用大小为 5,457,120 字节，官方固件校验通过。
- 在同一台设备上通过 Vibe Mode 0.2.1 安装对照包。Iris 报告写入后重启，45 秒内未收到健康回执。macOS 未枚举 QuotaFrame USB CDC，随后 12 秒 BLE 扫描未发现 QuotaFrame 广播。关闭 PSRAM XIP 未恢复这两个运行信号，项目构建配置保留原值。

### UART0 启动诊断

- UART0 记录到关闭 XIP 的固件在识别 16 MB PSRAM 后重复触发 `CPU_LOCKUP_RESET`。首次异常 PC `0x402c3f16` 对应该构建中 `esp_cpu_configure_region_protection()` 的取指，发生在 ESP-IDF 6.1 清零 PMA 第 7 项地址寄存器后。
- 固定版本 bootloader 的反汇编确认 PMA 第 7、8、9 项分别描述 Flash、未映射区间和 PSRAM，清零第 7 项地址会改变第 8 项的区间下界。应用的 ESP-IDF 6.1 兼容代码检测到这组配置时保留 bootloader 的配置，其他情况下调用 SDK 原初始化函数。
- `1.2.1-iris.4-pma` 的 UART0 日志确认软件重启及冷启动均通过该位置并开始应用启动。两次均在 TinyUSB 的 DWC2 `reset_core()` 等待复位完成时触发 CPU1 任务看门狗，未完成整机启动验收。
- `1.2.1-iris.5-nocdc` 对照包在上述修复基础上关闭 USB CDC 自动初始化。构建及官方固件校验通过，分区表保持一致。通过 Iris 安装后，应用越过此前的 USB 卡点，随后在 CO5300 面板初始化阶段触发 CPU0 任务看门狗。该构建的 ELF 将异常采样位置解析为 `spi_device_polling_end()` 和 `spi_hal_usr_is_done()`，显示和 BLE 启动验收均未完成。
- `1.2.1-iris.6-sdk62` 使用 Webcam 固定的 ESP-IDF 6.2 开发提交 `383dda6c182e3dabf6355160166fe007df775629` 构建，沿用该 SDK 工作目录中的 DVP 修改。临时项目仅将 ESP-DL 的 GCC 16 `non-c-typedef-for-linkage` 诊断降为告警。构建保留 USB CDC 自动初始化、PSRAM XIP、相同的托管组件版本与逐字节相同的分区表，官方固件校验通过。通过 Iris 安装后，TinyUSB 驱动能够完成安装，随后仍反复重启。一次看门狗重启的 Core0 保存 PC 位于 `modem_clock_coex_configure()`，UART 日志在标准流切换到 CDC 后中断，具体异常待完整日志确认。
- `1.2.1-iris.7-uartlog` 在 6.2 临时构建中保留 CDC 设备初始化，并将标准流留在 UART0。官方固件校验通过。Iris 首次重启后，UART 确认 CDC、CO5300 和触控完成初始化，随后发生 `HP_SYS_HP_WDT1_RESET`。该次保存的 Core0 PC 对应 `modem_clock_coex_configure()` 读取共存时钟寄存器。后续多次启动完成 BLE 广播及应用启动，随后启动确认返回 `ESP_ERR_INVALID_STATE`，应用主动重启。该版本的 `otadata` 未读回，启动确认错误对应的具体 OTA 状态仍待核对。
- `1.2.1-iris.8-official` 在同一 6.2 诊断环境接入官方应用适配组件。有效配置关闭 BLE 固件接收及 Iris 写入路径，应用 ELF 链接 `esp_iris_mark_healthy()`，不再链接 `BleService::verify_boot()`。官方固件校验通过。普通版用 ESP-IDF v6.1 构建并通过打包器的渠道配置检查。
- 官方 CLI 安装该包后，首次启动仍在 `modem_clock_coex_configure()` 读取共存时钟寄存器时发生一次 watchdog。第二次启动完成显示和 BLE 初始化。官方健康确认返回失败后应用继续运行，macOS 枚举到 QuotaFrame USB，并独立扫描到 BLE NUS 广播。
- 通过官方应用只读状态 RPC 读回 `running=main_app`、`image_state=4 (ABORTED)`、`ota_execution=recovery`、`ota_writer=false`。Iris 写入完成，首次启动健康验收仍失败。旧版在回滚状态下反复调用 `esp_restart()` 的路径已移除。
- `1.2.1-iris.9-nocoex` 关闭软件无线共存及其派生配置。官方固件校验通过，实机通过官方 RPC 回到 Vibe Mode 并安装该包。首次启动仍在 `modem_clock_coex_configure()` 触发 watchdog，第二次启动后应用继续运行。该对照未解决首次启动故障。
- `1.2.1-iris.10-channel` 使用干净的官方固定提交 `7b9cc1ac79f865983f59bb8ff3ff43eb74ff1dbe` 和该提交的蓝牙库，恢复软件无线共存默认配置。由应用官方 RPC 返回 Vibe Mode 后，System Update 安装成功，UART 未出现此前的首次启动 watchdog。官方状态 RPC 读回 `image_state=2 (VALID)`。这轮同时加入了 BLE 更新渠道标识；尚未将底层故障归因到 SDK 的单个变更。

## 证据边界

早期普通版构建沿用本机 ESP-IDF v6.1 已有的 PSRAM 链接脚本修改。12 月交付的普通版已经在独立的干净 v6.1 副本中重新编译。Iris 使用专门固定的 SDK。候选记录 `*-validation.json` 包含 SDK、构建参数对应的应用身份和产物摘要。11 月的首次启动诊断与实测结论仅适用于当时的具体版本。此前用户确认 `1.2.1-iris.8-official` 能通过 Bridge 同步并显示用量。

## 两条更新通路的处理

固定 utils 版本中的 `ideas_library.c` 用已安装镜像和布局摘要确认社区应用，
`ideas_development.c` 从 `main_app/ota_0` 保存开发应用；BLE OTA 则可在双槽间轮换，
不更新这些社区回执。分区共存不足以证明社区升级与 BLE 更新具有一致语义。

因此本项目采用明确的渠道隔离：`.irisfw` 和社区 ZIP 只装入关闭 BLE OTA 的
Iris 版，由 Vibe Mode 管理升级；普通 OTA/full BIN 只装入保留 BLE OTA 的普通版。
打包前检查两种配置、应用/ELF 摘要、相同版本和各自的分区布局，拒绝混用。禁用策略随
固件固定，不依赖可能缺失的 NVS 来源记录。蓝牙同步由应用提供，Iris 版的
启动健康报告使用官方应用适配组件。

Iris 版通过 `update.vibe.v1` 声明固件更新由 Vibe Mode 管理，并继续声明
`usage.v1`。Bridge 跳过这台设备的升级检查和菜单入口，设备的直接更新命令返回
`unsupported`。该直接命令路径和点子中心网络升级仍需实机确认。
