# ESP-Mosaico

乐鑫 ESP-Mosaico 开发板的移植工程，结构遵循 [Hardware Target Porting Guide](../../../docs/PORTING.md)，功能与实机范围见 [verification.md](../../../docs/verification.md)。普通版已登记到 `bridge/src/quotaframe_bridge/targets.py`，进入 CI 与 Release matrix。发布提供 `espressif-esp-mosaico-ota-v<version>.bin` 和 `espressif-esp-mosaico-full-v<version>.bin`；完整镜像从地址 `0x0` 写入。Web 烧录器安装普通版完整镜像，会覆盖已有的 Vibe Mode。点子中心版请见 [Iris 安装与 BLE OTA](#iris-安装与-ble-ota)。

## 硬件

| 项目 | 参数 |
| --- | --- |
| SoC | ESP32-S31（RISC-V 双核 320 MHz，Wi-Fi 6 / BLE 5.4 / Classic BT） |
| 屏幕 | CO5300 QSPI 480×480 |
| 触控 | CST9217 |
| Flash / PSRAM | 16 MB / Octal |
| 输入 | AI 键、BOOT 键 |
| 电量 | BQ27220 |
| 其他 | ES8311 音频、BMI270 IMU、两路 BMM150、SPI NAND、振动马达、两个热插拔扩展槽 |

板级能力由上游 BSP 提供。该 BSP 未发布到 ESP Component Registry。

## ESP-IDF 版本与 BSP 来源

普通版使用 ESP-IDF v6.1 的 `esp32s31` preview target。BSP 本地快照放宽了上游 SDK 版本约束，并维护显示集成修改；固定提交、原因与同步要求见 [UPSTREAM.md](../../components/esp-mosaico-bsp/UPSTREAM.md)。

```bash
eim run "idf.py -C firmware/targets/esp_mosaico --preview set-target esp32s31" v6.1
eim run "idf.py -C firmware/targets/esp_mosaico build" v6.1
```

普通版产物为 `build/mosaico_usage_panel.bin`。每个应用槽为 7 MiB，Folder Push 总传输上限为 7,340,544 字节，其中 512 字节预留给 manifest。

## Iris 安装与 BLE OTA

两种固件都支持 BLE 配对、用量、时间同步、显示组合和屏幕控制。安装渠道决定以后的升级方式。

| 项目 | 普通版 | Iris 点子中心版 |
| --- | --- | --- |
| 安装 | Web 烧录器或普通 full BIN | 已有兼容 Vibe Mode 时使用 `.irisfw` |
| 后续更新 | Bridge BLE OTA，双槽轮换 | Vibe Mode 写入 `main_app` 并管理安装记录 |
| BLE 能力 | `ota.folder.v1` | `update.vibe.v1` |
| ESP 应用名 | `mosaico_usage_panel` | `mosaico_usage_panel_iris` |
| 分区表 | [partitions.csv](partitions.csv) | [partitions.iris.csv](partitions.iris.csv) |
| 应用位置 | `0x10000`、`0x820000` 各 7 MiB | `0x210000`，容量 `0x6f0000`；保留的 `0x900000` 槽不参与 BLE OTA |
| 应用 NVS | `0x9000` | `0x200000` |
| 启动与 USB | ESP-IDF bootloader、USB HS Console | 官方系统前缀、Iris USB 与健康回执 |

Iris 版通过 `CONFIG_MOSAICO_VIBE_MANAGED=y` 固定更新渠道。Vibe Mode 的点子中心安装记录绑定版本、布局和镜像摘要，BLE 换槽无法更新这些记录。Bridge 对此设备静默跳过固件检查并隐藏升级入口，混连的普通设备仍可更新。Iris 固件不创建 Folder Push 接收器，收到直接更新命令时返回 `unsupported`。首次渲染完成且 BLE 就绪后，应用调用 `esp_iris_mark_healthy()`，成功后才报告 `boot_valid=true`。

**换渠道前先备份。** 普通版和 Iris 版不能经 BLE 互转。普通 full BIN 会覆盖 Vibe Mode 所在区域。已有 Vibe Mode 的设备请使用官方 System Update 或点子中心安装，避免普通 Web 烧录、`idf.py flash` 或手工写入应用 BIN。`.irisfw` 只含分区表和应用，不提供 bootloader、Vibe Mode、sysmeta 或 NVS。它需要兼容的 ESP-Mosaico 16 MiB、Vibe Mode ≥ 0.2.0、Recovery ABI 2、布局版本 5。普通版或旧系统需先按[官方安装指南](https://mosaico.ai/zh-hans/guide/install)配置兼容基础系统，设置与配对记录可能丢失。

### 生成社区包

在仓库根目录操作。普通版独立构建无需 Iris 子模块。联合打包需要 Python 3.12、支持 libraqm 的 Pillow、EIM v6.1 环境及匹配 Iris SDK 的 RISC-V GCC 16 工具链。固定版本和许可见 [IRIS_UPSTREAM.md](IRIS_UPSTREAM.md)。在新环境中准备依赖，已准备好的目录可复用。

```bash
git submodule update --init firmware/targets/esp_mosaico/vendor/esp-mosaico-utils
git clone https://github.com/esp-mosaico/esp-mosaico-utils.git build-mosaico-ideas-utils
git -C build-mosaico-ideas-utils checkout --detach f58f4f9e5363f908b17a8e1ea8fdf4dd77561ef1
python3.12 -m venv build-mosaico-env
build-mosaico-env/bin/python -m pip install -r scripts/requirements-mosaico.txt
git init build-mosaico-idf
git -C build-mosaico-idf remote add origin https://github.com/espressif/esp-idf.git
git -C build-mosaico-idf fetch --depth=1 origin 7b9cc1ac79f865983f59bb8ff3ff43eb74ff1dbe
git -C build-mosaico-idf checkout --detach FETCH_HEAD
git -C build-mosaico-idf submodule update --init --depth 1
```

用 `eim list` 确认环境。下例的 `mosaico-vibe-sdk` 代表已安装的匹配工具链环境。两个构建共用组件下载目录，按顺序执行，分别指定构建目录、配置、锁文件和 SDK。两者使用相同的 SemVer。

```bash
target=firmware/targets/esp_mosaico
version=1.3.1-rc.2
eim run "export IDF_PATH=$PWD/build-mosaico-idf && python $PWD/build-mosaico-idf/tools/idf.py -C $target -B $PWD/$target/build-iris-pinned -D QUOTAFRAME_MOSAICO_IRIS=ON -D SDKCONFIG=build-iris-pinned/sdkconfig -D PROJECT_VER=$version build" mosaico-vibe-sdk
eim run "idf.py -C $target -D QUOTAFRAME_MOSAICO_IRIS=OFF -D SDKCONFIG=sdkconfig -D PROJECT_VER=$version build" v6.1
build-mosaico-env/bin/python scripts/package_mosaico.py --output "release/mosaico/$version/paired"
```

Iris 版从 `build-mosaico-ideas-utils` 引入包含 S31 软件重启修复的 ESP-Iris 组件，应用恢复适配器和参考底座仍来自子模块。若使用其他检出路径，需在 Iris 构建时设置 `-D MOSAICO_IDEAS_UTILS_ROOT=<绝对路径>`，并将同一路径传给打包器的 `--ideas-tools`。

打包器验证两种构建、ESP-Iris 来源和官方产品约束，输出普通版 OTA/full BIN、Iris 固件、社区 ZIP、构建记录与 SHA-256。`--firmware-only` 跳过社区 ZIP 和展示资源生成，仍需上述两个固定版本。此步骤不连接设备或上传项目。

- 网页投稿按[点子中心说明](https://mosaico.ai/zh-hans/faq)在 Iris 固件栏选择 `.irisfw`。将 ZIP 当普通附件上传不会生成安装码。
- `*-community.zip` 是官方项目工具使用的发布归档，包含同一份 `.irisfw`、封面、说明、许可证及中英文设备展示资源。元数据由 [mosaico-ideas.json](mosaico-ideas.json) 与 [community](community/README.md) 维护。
- 实机安装与发布前检查见[候选校验记录](../../../docs/validation/mosaico-iris.md)。本地验证不代表线上审核或设备验收。

## Type-C CDC 自动下载

普通版默认启用官方出厂固件的 [USB HS Console 组件](../../components/usb_hs_console/UPSTREAM.md)，
通过 Type-C USB OTG 提供 CDC 串口日志和 esptool 自动进入 ROM 下载模式的功能。
首次安装仍需按住 BOOT 再开机；安装后，应用正常运行时可由电脑触发下载模式。
USB 复位时串口会重新枚举，必要时重新选择端口。连接日志监视器但不希望重启时使用
`monitor --no-reset`。应用无法启动或 USB 初始化失败时，仍使用 BOOT 手动恢复。

该路径不使用左槽 CameraBoard 占用的 USB Serial/JTAG 引脚。大镜像的分段写入要求
仍见[有线烧录说明](../../../docs/validation/mosaico-gestures.md#有线烧录)。
2026-10-03 已在 macOS 使用 esptool 5.3.1 验证独立 CDC 固件（`a5eaff0`）：
从应用 CDC 免按键进入 ROM，将 5,461,504 字节应用分为六段写入当前应用槽，
逐段及完整应用校验均通过；复位前确认 bootloader、分区表、NVS、PHY 和
OTA 元数据未被改写。新固件启动后，再次完成应用 CDC → ROM 下载模式 →
看门狗复位 → 应用 CDC，全程无需按键。

两次启动均检测到 SC101IOT 并持续采集；分别读取 CDC 日志 30 秒、20 秒，
未见崩溃或串口断连。
应用 CDC 与 ROM 使用不同的 USB 标识，端口会变化；此项验证不代表单条
`idf.py flash` 命令已自动处理端口切换。

## 当前实现

界面、用量数据路径、BLE 与 OTA 都已接入，UI 从 ESP32-S3-Touch-AMOLED-2.16 移植而来（同为 480×480 CO5300 + CST9217）：

- 与屏幕无关的面板行为由 `usage_panel_state` 共享；`display_ui.*` 和带板级标定的 `orientation.*` 由本目标维护；
- 显示、触控、旋转、亮度和 LVGL 锁全部交给乐鑫 BSP：`bsp_display_start_with_config()` 一次性完成 esp_lvgl_adapter 初始化、CO5300 注册、CST9217 注册与区域对齐，`bsp_display_set_rotation()` 同时旋转面板和触控；
- `usage_core` / `usage_protocol` / `usage_ble` / `usage_ota` 与其他目标共用，BLE 广播前缀 `QF-Mosaico-`，状态身份 `ESP-Mosaico`，型号标识 `esp_mosaico`；
- 触控标签与左右滑动切页之外，板载 AI 键单击可唤醒并切换到下一页。

### 实验性本地手势

左槽 CameraBoard（OV3640 或 SC101IOT）支持本地手势，默认关闭。在设置中打开 `CAMERA` 并点击 `SAVE` 后启用，关闭并保存即可停止采集。图像只在设备内处理，不上传、不保存；识别效果受光线、距离和手部是否完整入镜影响。

- 用量页：向任意方向挥手或左右招手切到下一页，按总览 → Codex → Claude 循环。
- 进入时钟：👌 OK 或 👍 点赞稳定保持约半秒。
- 唤醒：在时钟页面挥手或左右招手，恢复原页面。
- 预览：点击顶栏摄像头标识显示或隐藏画面与手部定位框；默认隐藏，重启后恢复隐藏。关闭预览不影响识别。

一段连续挥动只执行一次，手停稳后再做下一次动作。设置、配对和 OTA 期间暂停手势输入，隐藏预览。触摸和 AI 键继续可用；时钟中摄像头仍工作，开启手势会增加耗电。

亮度、自动时钟超时和相机开关作为一条 NVS 记录保存；记录缺失或无效时关闭相机，亮度和自动时钟超时沿用旧版固件保存的值，没有则使用默认值。模型内嵌于应用，随当前渠道的固件共同更新。使用、安装和故障处理见[手势指南](../../../docs/validation/mosaico-gestures.md)，实现结构见[手势设计](../../../docs/design/mosaico-gesture-input.md)，固定版本、参考仓库和模型摘要见 [CAMERA_UPSTREAM.md](CAMERA_UPSTREAM.md)。

### 显示刷新

默认保留 CO5300 TE 输出，使用局部刷新和单个 PSRAM 绘图缓冲。BSP 在每轮
LVGL 刷新的第一次像素传输前等待新的 TE 上升沿，同轮其余区域连续提交；
DMA 完成及缓冲释放仍由适配器处理。缓冲保留全屏容量，不代表强制整屏重绘。
TE 信号缺失时最多等待 25 ms 后继续刷新，并在超时、恢复状态变化时记录日志。

启动日志应包含 `partial refresh: PSRAM single buffer`。硬件验收应比较导航条、
用量条动画和整页切换的帧间隔，并检查四个旋转方向、休眠唤醒后的撕裂与触控。
40 MHz 四线 QSPI 传输整屏 RGB565 的理论下限约为 23 ms；整页更新仍可能跨越
屏幕扫描周期，按帧 TE 同步不等于所有更新均无撕裂。

### 与 AMOLED 目标的板级差异

| 项目 | AMOLED 2.16 | ESP-Mosaico |
| --- | --- | --- |
| IMU | QMI8658 | BMI270（`bsp_imu_get_accel()` 直接返回 g） |
| 电量 | AXP2101（含 PWR 键） | BQ27220 电量计，无 PMIC，无电源键 |
| 时钟 | PCF85063A RTC | 无 RTC 芯片，见下 |

- 外部供电判定：BQ27220 只看得到电池，读不到 USB 轨。`power_monitor.cpp` 以「电池未在放电」作为外部供电的代理判据，OTA 电量门控也用这一判据。
- 时钟：板上没有 RTC 芯片，`local_clock.*` 把 Bridge 下发的本地日历写入 SoC 系统时间再读回，libc 负责日历换算。掉电后日历丢失，需要 Bridge 重新下发。
- 旋转：BMI270 相对面板轴旋转了 180°，`orientation.cpp` 的四个分支把这个偏移固定折进映射里，已在实机核对四个方向。板级偏移只放在这里，不动 BSP 的 `BSP_LCD_BASE_*`/`BSP_TOUCH_BASE_*`——那是面板与触控共用的安装基准，只改一边会让触控和画面错开。

## 测试

```bash
eim run "idf.py -C firmware/targets/esp_mosaico/test_apps/logic build" v6.1
```

覆盖本目标独有的 `local_clock`、`orientation`、手势轨迹/动作路由、图像坐标转换和设置持久化。共享面板行为由 `firmware/test_apps/panel_state` 覆盖。没有实机时该命令只证明测试镜像编译通过。

## 后续步骤

1. 实机验证触控方向、AI 键，以及 OTA 断电恢复与回滚；
2. 按实测结果校准 BQ27220 的外部供电判据。
