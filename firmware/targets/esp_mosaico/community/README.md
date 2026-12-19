# QuotaFrame

把 ESP-Mosaico 放在显示器旁，随时查看 Codex 和 Claude 已用多少额度、还有多久重置。触摸屏幕或按 AI 键切换总览和详情。闲置时可切换为时钟，横放或竖放都能自动旋转。

![QuotaFrame 在 ESP-Mosaico 上的显示效果](cover.webp)

## 开始使用

1. 在兼容的 Vibe Mode 中安装并运行 QuotaFrame。请先保存原应用需要保留的数据。本包要求 Vibe Mode 0.2.0 或更高版本及兼容的系统分区。
2. 在电脑上安装 [QuotaFrame Bridge](https://github.com/eMUQI/QuotaFrame/releases/latest)，按[数据源配置说明](https://github.com/eMUQI/QuotaFrame/blob/main/bridge/README.md)准备 CodexBar 或 Win-CodexBar。
3. 在 Bridge 中添加名称以 `QF-Mosaico-` 开头的设备，用屏幕上的配对码完成连接。保持电脑端 Bridge 运行，用量才会持续更新。

Bridge 通过加密蓝牙同步用量，不向屏幕发送账号凭据。支持显示组合的固件搭配 Bridge 1.3.0 或更新版本，还可以在设备菜单中选择 Codex + Gemini 或 Claude + Gemini。Gemini 数据需要已登录的 Antigravity CLI 1.1.11 或更新版本。

左槽摄像头扩展板为可选配件。打开设置中的 CAMERA 并保存后，可挥手切页或用点赞手势进入时钟。手势识别默认关闭，图像在设备本地处理。

## 升级

后续请从 Vibe Mode 更新或重新安装。社区版保留蓝牙数据同步，关闭 Bridge 蓝牙固件更新。已安装普通版 QuotaFrame 且没有兼容 Vibe Mode 的设备，需要先完成[系统更新](https://mosaico.ai/zh-hans/guide/install)。更换分区布局可能清除设置和配对记录。

## English

See AI coding usage and reset times on ESP-Mosaico. Install the app from compatible Vibe Mode 0.2.0 or later. Run [QuotaFrame Bridge](https://github.com/eMUQI/QuotaFrame/releases/latest) on your computer, configure your usage sources and pair the QF-Mosaico device using the code on its screen. Keep Bridge running to sync over Bluetooth.

Tap or press the AI button to switch pages. Rotation and clock mode work without a camera. Camera gestures are optional and disabled by default. Use Vibe Mode for firmware updates.

[Source code](https://github.com/eMUQI/QuotaFrame) · [MPL-2.0](https://github.com/eMUQI/QuotaFrame/blob/main/LICENSE) · [Third-party notices](https://github.com/eMUQI/QuotaFrame/blob/main/THIRD_PARTY_LICENSES.md)
