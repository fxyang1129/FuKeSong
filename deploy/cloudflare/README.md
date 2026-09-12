# Cloudflare Tunnel 本地管理模式

该模式不使用 Zero Trust 控制台的远程管理 Tunnel，也不需要绑定银行卡。

已经创建的配置：

```text
Tunnel: pauselab-server
UUID: f1753bc1-60c4-4bb2-abe6-7cd064ff2756
Hostname: app.pauselab.dpdns.org
Origin: http://127.0.0.1:8000
```

本地配置：

```text
D:\FuKeSong\deploy\cloudflare\config.yml
```

启动：

```powershell
cloudflared tunnel --config D:\FuKeSong\deploy\cloudflare\config.yml run
```

校验配置：

```powershell
cloudflared tunnel --config D:\FuKeSong\deploy\cloudflare\config.yml ingress validate
```

公网验证：

```powershell
Invoke-RestMethod https://app.pauselab.dpdns.org/api/v1/health
```

## 管理台保护

公网请求中的 `/server-admin` 和 `/api/v1/admin` 被 Tunnel 规则返回 `404`。
管理台仍可在服务器电脑访问：

```text
http://127.0.0.1:8000/server-admin/
```

以后配置 Cloudflare Access 或服务器管理密码后，可以取消这条规则。

## 自动启动

当前 Windows 用户的登录启动目录包含：

```text
PauseLab Cloudflare Tunnel.cmd
PauseLab Server.cmd
```

用户登录 Windows 后会自动隐藏启动 Tunnel 和 FastAPI。若需要“开机未登录也运行”，
请用管理员 PowerShell 安装系统服务。
