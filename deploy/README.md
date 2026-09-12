# PauseLab 公网部署

目标链路：

```text
老人电脑 EXE ─┐
              ├─ HTTPS ─> 公网域名 ─> Caddy ─> FastAPI:8000
家人电脑 EXE ─┘
```

用户电脑之间不直连，所有数据和消息都经过中心服务器。这样老人、家人和服务器
处于不同网络时仍然可以同步。

## 推荐方案：公网 VPS + 域名 + Caddy

1. 准备一台有固定公网 IP 的 Linux VPS。
2. 把域名 A 记录指向 VPS。
3. 把项目部署到 `/opt/pauselab`，使用 Python 3.11 虚拟环境安装依赖。
4. 创建 `/var/lib/pauselab`，用于 `USER_DATA_FILE` 和 `MEDIA_STORE_DIR`。
5. 安装 Caddy，复制 `Caddyfile.example` 并替换域名和管理员密码哈希。
6. 复制 `pauselab.service` 到 `/etc/systemd/system/`。
7. 复制 `pauselab.env.example` 到 `/etc/pauselab.env` 并修改域名。
8. 执行：

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now pauselab
sudo systemctl enable --now caddy
```

管理台密码哈希：

```bash
caddy hash-password
```

将输出写入 `/etc/pauselab-admin.env`，或直接填入 Caddyfile。

## 家用服务器没有公网 IP

不要暴露裸 `8000` 端口。优先选择：

- Cloudflare Tunnel：绑定自己的域名，免费且稳定。
- Tailscale Funnel：适合私人设备群，但访问域名和管理方式与 Cloudflare 不同。
- cpolar 预留隧道：必须使用付费预留域名；随机免费地址重启后会变化，不能用于正式分发 EXE。

任何方案都必须让 EXE 最终访问一个固定的 `https://` 地址。

## 必须保持的约束

- `WORKERS=1`：当前用户和媒体数据使用单进程 JSON 存储。
- `USER_DATA_FILE` 与 `MEDIA_STORE_DIR` 必须放在持久化磁盘。
- 公网只开放 `80/443`，FastAPI 只监听 `127.0.0.1:8000`。
- 反向代理超时必须大于视频识别时间，模板设置为 300 秒。
- 定期执行 `backup.ps1` 或 Linux 对应备份任务。
- 管理台必须设置密码，不能把无保护的 `/server-admin/` 暴露到公网。

## EXE 访问

EXE 首次运行需要填写公网 HTTPS 地址，例如：

```text
https://pauselab.example.com
```

该地址会保存到 `%APPDATA%\PauseLab\client.json`。之后双击 EXE 即直接打开。

如果打包时已经确定域名：

```powershell
.\desktop_client\build_exes.ps1 -ServerUrl "https://pauselab.example.com"
```
