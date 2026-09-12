# Windows 服务器接入 Cloudflare Tunnel

## 结果

- FastAPI 只监听 `127.0.0.1:8000`。
- 服务器电脑主动连接 Cloudflare，不需要公网 IP、路由器端口映射或开放 8000 端口。
- 固定公网地址使用 `https://app.pauselab.dpdns.org`。
- 老人端、家人端 EXE 填写该地址后，可以从任意网络连接。

## Cloudflare 控制台操作

1. 打开 Cloudflare Zero Trust。
2. 进入 `Networks -> Tunnels`。
3. 点击 `Create a tunnel`，选择 `Cloudflared`。
4. 隧道名称填写 `pauselab-server`。
5. 选择 `Windows`，复制安装命令中的 Token。
6. 在 `Public Hostnames` 中新增：

```text
Subdomain: app
Domain: pauselab.dpdns.org
Service Type: HTTP
URL: localhost:8000
```

最终地址为：

```text
https://app.pauselab.dpdns.org
```

如果直接使用根域名 `pauselab.dpdns.org`，也可以把 Subdomain 留空，但推荐使用
`app.pauselab.dpdns.org`，便于以后放官网或其他服务。

## Windows 服务器执行

以管理员身份打开 PowerShell：

```powershell
cd D:\FuKeSong\deploy\windows

.\setup-cloudflare-tunnel.ps1 `
  -TunnelToken "从 Cloudflare 控制台复制的 Tunnel Token" `
  -PublicUrl "https://app.pauselab.dpdns.org"

.\install-server-task.ps1 `
  -PythonPath "E:\Anaconda\envs\fukesong\python.exe" `
  -ServerRoot "D:\FuKeSong\elder\OCR_v2" `
  -DataRoot "D:\FuKeSong\elder\OCR_v2" `
  -PublicUrl "https://app.pauselab.dpdns.org"
```

检查：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Invoke-RestMethod https://app.pauselab.dpdns.org/api/v1/health
```

两个命令都返回 `code: 0` 即表示链路正常。

## EXE 重新构建

```powershell
conda activate fukesong
cd D:\FuKeSong
.\desktop_client\build_exes.ps1 -ServerUrl "https://app.pauselab.dpdns.org"
```

这样生成的 EXE 不需要首次输入服务器地址。

## 注意

- 服务器电脑不能休眠，电源计划应设为“从不睡眠”。
- Cloudflare Tunnel 服务会随 Windows 启动。
- `PauseLab Server` 计划任务会随 Windows 启动，失败后自动重启。
- 管理台必须在 Cloudflare Zero Trust 中增加 Access 策略，或在 Caddy 层加密码。
- 数据目录为 `D:\FuKeSong\elder\OCR_v2`，至少定期备份 `.user_data.json` 和 `media_store`。
