# 用 cpolar 把图片识别服务暴露到公网（手机任意网络访问）

本文档只讲一件事：**如何把本机的 OCR 网页服务通过 cpolar 穿透到公网**，
让手机/电脑在**不在同一个 WiFi**（4G/5G/别家网络）时也能打开识别页面。

> 前提：OCR 服务（`api_server.py`）已能在本机 `http://127.0.0.1:8080` 访问。
> 不知道这是什么，先看 `README.md`「二、环境准备」和「九、网页版服务」。

---

## 一、整体原理

```
手机(任意网络)  --公网-->  cpolar 公网域名  -->  cpolar隧道  -->  你的电脑:8080  -->  OCR服务
```

- cpolar 会在你电脑上开一条隧道，把本地 `8080` 端口映射到它自己的公网域名。
- 手机连上那个公网域名，实际流量经 cpolar 服务器转到你电脑，无需同一 WiFi。
- 你的电脑需要开机并在运行 OCR 服务 + cpolar 服务。

---

## 二、安装 cpolar 客户端（若未安装）

1. 下载 Windows 版: <https://www.cpolar.com/download>
2. 安装完成后，注册/登录 cpolar 账号，在**个人中心**复制你的 `authtoken`。
3. 首次配置（把 authtoken 写进配置）：
   ```bash
   cd C:\Program Files\cpolar
   cpolar authtoken <你的authtoken>
   ```

---

## 三、在 cpolar 后台建一条到 8080 的隧道

1. 浏览器登录 cpolar Dashboard: <https://dashboard.cpolar.com>
2. **隧道管理 → 创建隧道**，填写：
   - 隧道名称：`fukesong`（可自定义）
   - 协议：`http`
   - 本地地址：`8080`（对应 OCR 服务的端口）
   - 域名类型：免费套餐选「随机域名」
   - 勾选「启用此隧道」
3. 保存。这条隧道会同步到我本地 `~/.cpolar/cpolar.yml`。

---

## 四、启动 OCR 服务（端口必须是 8080）

隧道 `fukesong` 指向本机 `8080`，所以 OCR 服务必须监听 8080：

```bash
cd /d D:\FuKeSong\OCR_service
set PADDLE_PDX_CACHE_HOME=D:\paddle_model_cache
E:\Anaconda\envs\fukesong\python.exe api_server.py --mode text --model-level mobile --port 8080
```

或直接双击 `run_server.bat`（已内置以上命令，端口 8080）。
启动后本机验证：浏览器打开 `http://127.0.0.1:8080` 应能看到识别页面。

> 若启动报“端口被占用”，说明已有实例在跑（可在浏览器访问确认），不用重复启动。

---

## 五、启动 cpolar 隧道

cpolar 安装后默认注册为 **Windows 服务（开机自启）**。
- 若服务已运行：隧道会自动建立，无需操作。
- 手动启动/重启：
  ```bash
  # 管理员身份运行
  net stop cpolar
  net start cpolar
  ```
- 或双击运行 `C:\Program Files\cpolar\cpolar.exe`（前台跑，会打印隧道状态）。

隧道建立成功后，**公网地址**会打印在控制台/日志里，形如：
```
Tunnel established at https://xxxxx.r23.cpolar.top
```

也可以打开本机 cpolar 管理面板查看：浏览器访问 **http://127.0.0.1:9200**
（或登录 Dashboard 官网控制台，在「隧道管理」里看到该隧道的公网地址）。

---

## 六、手机访问

任何网络（4G / 5G / 别的 WiFi）打开手机浏览器，输入上一步的公网地址即可：
```
https://xxxxx.r23.cpolar.top
```
手机页面和电脑一样：选图 → 识别 → 显示文字 + 画框 + 可复制 JSON。

本机快速自测：也直接用浏览器打开 `https://xxxxx.r23.cpolar.top/health`
看到 `{"status":"ok",...}` 即链路正常。

---

## 七、常见问题排查

| 现象 | 原因 | 解决 |
| --- | --- | --- |
| 打开公网地址超时 | OCR 服务(8080)没在运行 | 确认 `run_server.bat` 在跑；`http://127.0.0.1:8080` 能访问 |
| `/health` 报 502/无法访问 | cp 隧道未建立 | 看 cp 日志/面板确认隧道在 Running |
| 手机上打不开但电脑能开 | 免费随机域名有时 CDN 缓存慢 | 换移动网络/等待几秒重试 |
| 重启后地址变了 | 免费版随机域名每次重新分配 | 重新看 cp 日志/面板取新地址 |
| 提示“登录实例超限” | 同时开了多个 cpolar 实例 | 只保留一个 cto 服务实例，关掉多余的命令行窗口 |
| 想让地址固定不变 | 随机域名每次可能变 | 升级固定域名，或在 Dashboard 绑定二级子域名 |

---

## 八、注意事项（安全）

- **公网暴露请慎用**：公开地址让任何人只要能访问 OCR 服务上传图片。仅自己/同事临时用时，用完可停 cp 服务或关闭 OCR 服务。
- 上线/长期使用，建议顺手加访问密码（cpolar 隧道支持 HTTP Basic 认证）或放到有鉴权的网关后。
- cpolar 免费版有带宽/流量限制，图片太大或并发高会变慢，属正常。
- 电脑需保持开机且在可休眠环境运行才能持续访问；长时间不用建议关闭隧道与服务。

---

## 九、cpolar 配置文件参考

本地配置位于 `C:\Users\<用户名>\.cpolar\cpolar.yml`，其中本项目的隧道大致如下：

```yaml
authtoken: <你的authtoken>
tunnels:
  fukesong:
    proto: http
    addr: "8080"
    bind_tls: both
    start_type: enable
```
