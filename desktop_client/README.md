# PauseLab 桌面客户端打包

两个 EXE 都是“本地界面启动器”，不包含 OCR 模型，也不在本机保存用户数据。
用户数据和识别请求统一发送到公网服务器。

## 运行逻辑

1. EXE 内置对应端的网页和 Python 运行时。
2. 启动本机 `127.0.0.1` 页面服务，并显示一个轻量控制台窗口。
3. 首次运行要求输入公网服务器地址，例如 `https://pauselab.example.com`。
4. 地址保存在 `%APPDATA%\PauseLab\client.json`。
5. 默认浏览器打开页面，关闭控制台窗口即可退出。

## 构建

```powershell
conda activate fukesong
cd D:\FuKeSong
.\desktop_client\build_exes.ps1 -ServerUrl "https://你的域名"
```

如果不传 `-ServerUrl`，EXE 首次运行时会让用户填写并验证服务器地址。

输出：

- `dist\PauseLab-Elder.exe`
- `dist\PauseLab-Family.exe`
