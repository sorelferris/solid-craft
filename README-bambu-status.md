# Bambu Status

在终端查看拓竹打印机上报的局域网状态。打印机和电脑需在能互通的局域网内。

## 安装

Linux 或 macOS 使用 Python 3.10+。

```bash
pip install bambu-status
bambu-status
```

也可以直接使用单文件运行包。

```bash
python3 bambu-status.pyz
```

```bash
mkdir -p ~/.local/bin
install -m 755 bambu-status.pyz ~/.local/bin/bambu-status
bambu-status
```

将 `~/.local/bin` 加入 `PATH` 后可以在任意目录运行。也可从源码执行 `uv tool install .`，或用 `python3 -m bambu_monitor` 在当前目录直接启动。

## 首次使用

运行 `bambu-status`，等待局域网发现，选择打印机，再输入打印机网络设置中显示的局域网访问码。返回状态后工具会保存配对，之后直接打开上次选择的设备。

```bash
bambu-status discover
bambu-status pair --host 192.168.1.10
bambu-status devices
bambu-status --printer 192.168.1.10
bambu-status forget 192.168.1.10
```

自动发现收不到设备时，可以在选择菜单按 `m` 输入打印机 IP。不同子网、访客网络和 AP 隔离可能阻止设备发现。

TUI 在同一个面板中自动刷新打印任务、耗材、温度、走势和事件。当前告警在进度旁显示，过期读数标为「上次」。主屏的快捷键为 `v` 启停直播、`d` 打开设备选单和 `q` 退出，也可以按 `Ctrl+C` 退出。

设备选单中用方向键和回车选择设备或「配对新设备」。按 `d` 或 `Esc` 返回，当前直播与监控历史继续保留。

工具通过局域网 TLS/MQTT 读取设备上报的当前任务、温度、进度、耗材、连接与诊断数据。配对保存在 `${XDG_CONFIG_HOME:-~/.config}/bambu-status/` 下，访问码写入只允许当前用户读写的文件，后续连接校验配对时记录的设备证书指纹。HMS 标题随设备上报显示，只有代码时显示原码。

## 网页直播

等「直播地址」区域显示打印机上报的 `rtsps://` 地址后按 `v`。区域会同时显示打印机直连地址和当前可用的网页地址。TUI 会复用已保存的配对访问码。再按 `v`、确认切换设备或退出 TUI 会结束本次播放。直播尚未就绪时，按 `v` 查看原因及可执行的操作。

网页直播优先使用 `PATH` 或 `~/.local/bin/` 中的 go2rtc 1.10 或更新版本。首次按 `v` 时如果缺少兼容版本，TUI 会在后台从 [go2rtc 官方发布页](https://github.com/AlexxIT/go2rtc/releases) 下载并校验程序，在用户目录安装后继续启动直播。自动安装支持 Linux 和 macOS 的 x86-64 与 ARM64。下载需要访问 GitHub，期间可以继续查看打印状态，按 `v` 取消。下载失败后可再次按 `v` 重试。后续直播会复用已安装的版本。

- **局域网内观看**：在同一局域网的电脑或手机上打开 TUI 第一行的「局域网网页」链接。它使用运行 TUI 的电脑或服务器连接打印机时的网卡 IP。知道该链接的人可在本次直播结束前观看。
- **本机观看**：打开 TUI 显示的「本机 / SSH」链接。只想监听 `127.0.0.1` 时，用 `bambu-status --no-liveview-lan` 启动。
- **通过 SSH 观看**：从有浏览器的电脑用 `ssh -L 19841:127.0.0.1:19841 user@server` 登录。在服务器的 TUI 中按 `v`，在本地浏览器打开显示的 `127.0.0.1` 链接。也可在 SSH 配置中为该服务器保存 `LocalForward 19841 127.0.0.1:19841`。

直播端口默认为 `19841`，可用 `--liveview-port` 修改。
