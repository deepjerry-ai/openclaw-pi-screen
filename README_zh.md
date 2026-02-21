# openclaw-pi-screen

[English](README.md) | [中文](README_zh.md)

![OpenClaw 屏幕实拍图](assets/preview.jpg)
![OpenClaw 屏幕实拍图](assets/preview2.jpg)

用于 **OpenClaw** AI 生态的硬件状态显示器。在通过 OpenClaw 打造个人“贾维斯”（“养虾”）的过程中，提供低功耗、无光污染且不烧屏的实时数据视窗，用于追踪 Token 消耗与系统负载。

底层硬件基于 1998 年的 Nokia 5110 (`PCD8544 84x48`) LCD 与 2026 年的树莓派 4。利用老式 LCD 的反射显示特性，实现一种简单、高对比度且无背光干扰的物理质感。



## 核心功能

- **开机动画：** 启动时展示开机 Logo，随后进入人类演进历史滚动动画与向小龙虾致敬段落。
- **状态监控仪：** 实时同屏展示版本、模型名称、CPU 与内存占用率、剩余 Token，以及底部滚动播报消息。
- **开机自走：** 提供了一键部署的 systemd 服务 (`openclaw-pi-screen.service`)。
- **模块化架构：** 代码遵循 Python 最佳实践进行重构，核心逻辑封装在 `src/openclaw_pi_screen` 中。

## 硬件要求

- **Raspberry Pi 4** (推荐，动画流畅度最佳) 或 Pi 3/2。
- **PCD8544 / Nokia 5110** 屏幕模块 (SPI 接口)。
- 稳定的 5V 树莓派电源与若干杜邦线。

## 系统与环境建议

- **操作系统：** 推荐官方 **Raspberry Pi OS**。
- **用户名：** 烧录系统时，强烈建议将默认用户名设置为 `pi`。本项目配套的一键部署脚本和开机自启动服务（Systemd）默认配置在该路径（`/home/pi`）下，使用此用户名能确保启动最顺利。

## 连线指南 (硬件 SPI0 方案)

为了获得无撕裂、最流畅的全屏动画体验，强烈建议使用树莓派上的硬件 SPI0 引脚：

![硬件 SPI0 接线示意图](assets/wiring_diagram.svg)

*   **VCC:** 接 `3V3` (物理引脚 1 或 17) - **警告：仅限 3.3V 供电！**
*   **GND:** 接任意 `GND` (例如引脚 6)
*   **DIN (MOSI):** 接 `GPIO 10` (物理引脚 19)
*   **CLK (SCLK):** 接 `GPIO 11` (物理引脚 23)
*   **CE (CS0):** 接 `GPIO 8` (物理引脚 24)
*   **D/C:** 接 `GPIO 27` (物理引脚 13)
*   **RST:** 接 `GPIO 23` (物理引脚 16)
*   **BL (背光):** 接 `GPIO 4` (物理引脚 7) - *可选*

## 快速开始

### 1. 开启系统 SPI 功能
在树莓派终端执行 `sudo raspi-config`，选择 `Interface Options -> SPI` 并启用。完成后重启树莓派。

### 2. 安装必要依赖包
```bash
sudo apt-get update
sudo apt-get install -y python3-pip python3-spidev
pip3 install -r requirements.txt
```

### 3. 运行测试动画
```bash
git clone https://github.com/deepjerry-ai/openclaw-pi-screen.git
cd openclaw-pi-screen

# 运行开机动画 Demo (指定使用 spi 驱动引擎)
PYTHONPATH=src python3 main.py --demo boot
```

### 4. 配置开机自启动守护进程 (Systemd)
如果想让屏幕在树莓派每次通电时自动运行：
```bash
# 一键安装并在本地启动服务
make install-local
```

你可以通过以下命令检查其运行状态：
```bash
make service-status-local
```
