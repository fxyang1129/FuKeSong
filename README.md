# PauseLab 广告识别 - 老人端 + 家人端

> 完整的广告识别与家庭协作系统:老人上传图片、视频、音频或纯文字,后端 OCR/ASR 识别 +
> A1 风险判定,再通过同一台中心服务器同步给已绑定的家人。

> 📖 **用户使用指南**:看 [使用指南.md](./使用指南.md) — 老人/家人端分步使用、流程演练、API 参考、故障排查
> 📖 **老人端识别后端**:看 [elder/README.md](./elder/README.md) + [elder/README_OCR.md](./elder/README_OCR.md)
> 📖 **A1 广告风险检测**:看 [elder/a1_extension/README_A1.md](./elder/a1_extension/README_A1.md)

## 目录结构

```
D:\FuKeSong\
├── README.md                                    ← 本文件(总览)
├── README_OCR.md                                  ← 老人端 OCR/ASR/Video 详细
├── elder\
│   ├── README.md                                  ← 老人端 README(顶层说明)
│   ├── OCR_v2\                                    ← 识别 + A1 后端(Python/FastAPI)
│   │   ├── ocr_service.py                         ← FastAPI 服务入口
│   │   ├── user_store.py                           ← 用户/家人绑定/历史(本次新增)
│   │   └── ...                                    ← 其它 OCR/ASR/Video 模块
│   ├── a1_extension\                              ← A1 广告风险检测
│   ├── web-app\                                   ← 老人端网页版(单文件,可直接打开)
│   └── android-app\                               ← 老人端 Android 源码 + 构建脚本
│       ├── app\
│       ├── build.gradle.kts
│       ├── gradlew.bat
│       ├── gradle\libs.versions.toml
│       └── build_apk.bat                          ← 一键构建 release APK
├── family\
│   ├── web-app\                                   ← 家人端网页版
│   └── android-app\                               ← 家人端 Android 源码 + 构建脚本
│       ├── build_apk.bat
│       └── ...
├── server\admin-web\                            ← 服务器管理台(账户、绑定、虚假广告统计)
├── web-common\                                  ← 老人端/家人端共享的 SVG 图标与页面组件
├── desktop_client\                              ← 老人端/家人端 EXE 启动器与打包脚本
├── deploy\                                      ← 公网 HTTPS 部署、反向代理、备份模板
├── docs\                                          ← 路演 PPT / 合规声明
└── samples\                                       ← 测试图片/音频/视频
```

## 后端启动

```powershell
cd D:\FuKeSong\elder\OCR_v2
conda activate fukesong
python ocr_service.py --host 0.0.0.0 --port 8000 --preload
```

启动后,以下端点可用:

| 端点 | 方法 | 用途 | 认证 |
| --- | --- | --- | --- |
| `/api/v1/users/register` | POST | 注册老人/家人账号 | 否 |
| `/api/v1/users/login` | POST | 按 elder/family 校验后登录 | 否 |
| `/api/v1/password-reset/request` | POST | 提交忘记密码申请 | 否 |
| `/api/v1/password-reset/status/{id}` | GET | 查询密码重置结果 | 否 |
| `/api/v1/users/me` | GET/PATCH | 查/改个人资料 | Bearer |
| `/api/v1/users/me/password` | POST | 改密码 | Bearer |
| `/api/v1/users/me/family` | GET/POST | 列出/添加家人绑定 | Bearer |
| `/api/v1/users/me/family/{id}` | DELETE | 解除绑定 | Bearer |
| `/api/v1/history` | GET | 老人端历史记录 | Bearer |
| `/api/v1/history/{id}` | GET | 历史详情 | Bearer |
| `/api/v1/messages` | GET | 老人端未读消息队列 | Bearer |
| `/api/v1/messages/pop` | POST | 拉取并清空消息 | Bearer |
| `/api/v1/detect` | POST | 上传文件 + OCR/A1 一站式 | Bearer |
| `/api/v1/detect/text` | POST | 纯文字广告识别 | Bearer |
| `/api/v1/feedback` | POST | 家人端推 feedback | Bearer |
| `/api/v1/media/{id}/{variant}` | GET | 鉴权读取原图或视频封面 | Bearer/Token |
| `/api/v1/admin/*` | GET/PATCH | 服务器管理台开发统计 | 开发环境 |
| `/api/v1/ocr` 等 | - | 原始 OCR/ASR/Video(无需登录) | 否 |

## 网页版运行

跨设备使用时应由同一台电脑运行中心服务器,老人端和家人端都通过服务器地址打开:

```powershell
cd D:\FuKeSong\elder\OCR_v2
python ocr_service.py --host 0.0.0.0 --port 8000 --preload
```

同一台电脑:

- 老人端:`http://127.0.0.1:8000/web-app/`
- 家人端:`http://127.0.0.1:8000/family-web/`
- 服务器管理台:`http://127.0.0.1:8000/server-admin/`

另一台电脑或手机:

- 老人端:`http://<服务器电脑局域网IP>:8000/web-app/`
- 家人端:`http://<服务器电脑局域网IP>:8000/family-web/`

两台设备必须在“设置 → 服务器连接”看到同一个服务器地址。Windows 防火墙需要放行 8000 端口。
相机和麦克风的实时采集受浏览器安全策略限制:本机地址或 HTTPS 可直接使用;局域网 HTTP 环境可继续使用“本地文件”上传。

需要在另一台电脑直接使用相机/麦克风时,准备证书后启用 HTTPS:

```powershell
python ocr_service.py --host 0.0.0.0 --port 8443 `
  --ssl-keyfile D:\certs\pauselab-key.pem `
  --ssl-certfile D:\certs\pauselab-cert.pem
```

## 公网连接：Cloudflare Tunnel 完整流程

当前正式公网地址：

```text
https://app.pauselab.dpdns.org
```

跨设备链路：

```text
老人端 EXE ─┐
            ├─ HTTPS ─> app.pauselab.dpdns.org
家人端 EXE ─┘                  │
                              ▼
                    Cloudflare Tunnel
                              │
                              ▼
              服务器本机 http://127.0.0.1:8000
```

这里不是把服务器的 `8000` 端口直接暴露到公网。FastAPI 只监听服务器电脑本机，
Cloudflared 主动连接 Cloudflare，因此不需要公网 IP、路由器端口映射，也不需要
在防火墙开放 `8000`。Cloudflare Tunnel 使用的是本地管理模式，不需要激活
Zero Trust，也不需要绑定银行卡。

### 1. 启动并验证 8000 服务

服务器电脑使用 `fukesong` 环境：

```powershell
conda activate fukesong
cd D:\FuKeSong\elder\OCR_v2
python ocr_service.py --host 127.0.0.1 --port 8000 --preload --proxy-headers
```

检查：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

返回 `code: 0` 才继续下一步。

### 2. 获取 Cloudflare Tunnel

安装 cloudflared：

```powershell
winget install --id Cloudflare.cloudflared
```

重新打开 PowerShell，登录 Cloudflare，并选择 Zone：

```powershell
cloudflared tunnel login
```

创建 Tunnel：

```powershell
cloudflared tunnel create pauselab-server
```

当前 Tunnel 信息：

```text
名称：pauselab-server
UUID：f1753bc1-60c4-4bb2-abe6-7cd064ff2756
```

把公网域名路由到 Tunnel：

```powershell
cloudflared tunnel route dns pauselab-server app.pauselab.dpdns.org
```

成功后 Cloudflare DNS 中会新增：

```text
CNAME app xxxxxxxx.cfargotunnel.com Proxied
```

不要手工把 `app` 指向某个服务器 IP。

### 3. Tunnel 配置文件

项目内配置文件：

```text
D:\FuKeSong\deploy\cloudflare\config.yml
```

内容：

```yaml
tunnel: f1753bc1-60c4-4bb2-abe6-7cd064ff2756
credentials-file: C:/Users/杨馨贻/.cloudflared/f1753bc1-60c4-4bb2-abe6-7cd064ff2756.json

ingress:
  - hostname: app.pauselab.dpdns.org
    path: ^/(server-admin|api/v1/admin)(/.*)?$
    service: http_status:404
  - hostname: app.pauselab.dpdns.org
    service: http://127.0.0.1:8000
    originRequest:
      connectTimeout: 30s
      noHappyEyeballs: true
  - service: http_status:404
```

第一条规则会在公网屏蔽服务器管理台。管理台仍可从服务器本机访问：

```text
http://127.0.0.1:8000/server-admin/
```

验证配置：

```powershell
cloudflared tunnel --config D:\FuKeSong\deploy\cloudflare\config.yml ingress validate
```

返回 `OK` 后启动：

```powershell
cloudflared tunnel --config D:\FuKeSong\deploy\cloudflare\config.yml run
```

公网检查：

```powershell
Invoke-RestMethod https://app.pauselab.dpdns.org/api/v1/health
```

### 4. Windows 自动启动

项目提供稳定启动脚本：

```text
D:\FuKeSong\deploy\windows\start-public-server.cmd
D:\FuKeSong\deploy\cloudflare\config.yml
```

当前 Windows 已注册两个登录启动任务：

```text
PauseLab Server
PauseLab Cloudflare Tunnel
```

查看状态：

```powershell
Get-ScheduledTask -TaskName 'PauseLab Server','PauseLab Cloudflare Tunnel' |
  Select-Object TaskName,State
```

重启两个任务：

```powershell
Stop-ScheduledTask -TaskName 'PauseLab Server','PauseLab Cloudflare Tunnel'
Start-ScheduledTask -TaskName 'PauseLab Server','PauseLab Cloudflare Tunnel'
```

等待 OCR 模型加载完成后检查：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Invoke-RestMethod https://app.pauselab.dpdns.org/api/v1/health
```

两个接口都应返回 `code: 0`。

### 5. Error 1033 / 502 排障

Error 1033 表示 Cloudflare 找不到在线 Tunnel；502 通常表示 Tunnel 在线但
本机 `127.0.0.1:8000` 服务没有运行。

先检查本机服务：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

如果本机失败，启动 Server 任务：

```powershell
Start-ScheduledTask -TaskName 'PauseLab Server'
```

如果本机正常但仍然 1033，清理僵死 Tunnel 并重启：

```powershell
Get-Process cloudflared -ErrorAction SilentlyContinue | Stop-Process -Force

Start-ScheduledTask -TaskName 'PauseLab Cloudflare Tunnel'

Start-Sleep -Seconds 15
Invoke-RestMethod https://app.pauselab.dpdns.org/api/v1/health
```

Cloudflare 网页后台可以关闭，不需要一直打开。只要服务器电脑联网，并且
`PauseLab Server` 与 `PauseLab Cloudflare Tunnel` 正在运行，公网服务就会保持。

### 6. EXE 构建

老人端和家人端 EXE 默认连接：

```text
https://app.pauselab.dpdns.org
```

重新构建：

```powershell
conda activate fukesong
cd D:\FuKeSong
.\desktop_client\build_exes.ps1 -ServerUrl "https://app.pauselab.dpdns.org"
```

输出：

- `dist\PauseLab-Elder.exe`
- `dist\PauseLab-Family.exe`

EXE 内置 Python 运行时、本地页面服务和默认公网服务器地址。新电脑无需安装项目环境，
双击后即可连接服务器。

## Android APK 构建

### 前置条件
1. 安装 JDK 17+,设置 `JAVA_HOME`
2. 安装 Android SDK,设置 `ANDROID_HOME`,运行 `sdkmanager "platforms;android-35" "build-tools;35.0.0"` 安装 platform 35 + build-tools 35
3. 把 `platform-tools` 加到 PATH

### 老人端
```powershell
cd D:\FuKeSong\elder\android-app
.\build_apk.bat
```
脚本会自动:
1. 第一次跑生成 `app/keystore.jks`(密码 pauselab123)
2. 准备 gradle-wrapper.jar(若缺失会从 GitHub 下载)
3. 跑 `gradlew assembleRelease`
4. 输出:`app\build\outputs\apk\release\app-release.apk`

### 家人端
```powershell
cd D:\FuKeSong\family\android-app
.\build_apk.bat
```

> ⚠️ **首次构建需要联网**(下载 Gradle 8.10.2 + Android 依赖,约 500MB)。后续构建可离线。

## 关键设计

### 老人端流程
1. **首页**:相机支持拍照/录像,麦克风支持现场录音,另有本地文件、视频、图片和纯文字入口
2. **检测页**:上传文件 → 后端 OCR 识别文字 + A1 风险判定 → 显示风险等级 + 证据标签
3. **检测结果**:风险结论放在详情顶部;原图、视频封面、音频类型和识别文字一起保存
4. **朗读**:默认不自动播放,点击扬声器开始,再次点击停止
5. **同步家人**:上传记录只同步给与当前老人已建立绑定关系的家人
6. **家人回复**:老人端首页/列表页出现消息条 + 列表项上的小红点徽标
7. **头像/权限/字号**:老人端和家人端都支持头像、字体缩放和相机/麦克风权限重新授权

### 家人端流程
老人账户和家人账户使用同一张全局唯一 ID 表,但 `kind` 严格区分:

- 老人账号不能登录家人端,家人账号也不能登录老人端。
- 绑定只能发生在老人与家人之间。
- 绑定申请双方都可在首页和列表处理;任意一方解绑,另一方会收到提醒。
- 老人与多个家人绑定后,各家人只看到该老人的记录,家人之间不互通。
- 忘记密码时,老人在老人端提交、家人在家人端提交“用户ID + 用户名”;服务器按账户类型核实后可重置为 `0000`,用户端会自动弹出提示。
- 服务器管理台转换账户类型时,如果该账户存在绑定,系统会自动解除冲突绑定并通知对方。
- 家人修改原来的同意/不建议意见时,老人端看到的是同一条消息更新,不会产生重复提醒。

## 已知限制

- **MacBERT 依赖**:`fukesong` 默认环境没装 torch,`/detect` 自动降级到纯规则分类器。生产环境装 `torch+transformers` 即可启用完整模型。
- **文件大小**:`.gitignore` 已排除大模型(每个 ~390MB),只提交代码 + 配置。重新训练或获取模型请联系维护者。
- **局域网 HTTP 媒体权限**:浏览器可能阻止相机/麦克风实时采集,可改用本地文件上传;正式远端部署建议使用 HTTPS。

## 端口与 URL 默认值

- 局域网开发可用:`0.0.0.0:8000`
- Cloudflare Tunnel 生产模式使用:`127.0.0.1:8000`
- 公网地址:`https://app.pauselab.dpdns.org`
- 同源网页默认使用当前服务器地址;直接打开 HTML 时默认 API:`http://127.0.0.1:8000`
- Android 模拟器访问宿主机:`http://10.0.2.2:8000/`(Android 端默认值)
- Android 真机/打包后:在"设置 → 后端地址"里改成局域网 IP(如 `http://192.168.x.x:8000/`)

## 测试账号

启动后端后可直接调用:
```bash
# 注册
curl -X POST http://127.0.0.1:8000/api/v1/users/register -H "Content-Type: application/json" \
  -d '{"user_id":"grandpa_li","password":"1234","nickname":"李爷爷","kind":"elder"}'

# 登录获取 token
curl -X POST http://127.0.0.1:8000/api/v1/users/login -H "Content-Type: application/json" \
  -d '{"user_id":"grandpa_li","password":"1234","kind":"elder"}'
```

## 报错自查表

| 现象 | 排查 |
| --- | --- |
| 网页打不开后端 | 后端是否启动?`curl http://127.0.0.1:8000/api/v1/health` 是否 200 |
| 公网 Error 1033 | `cloudflared` 未运行或连接已断开,重启 `PauseLab Cloudflare Tunnel` |
| 公网 Error 502 | Tunnel 在线但本机 8000 未运行,重启 `PauseLab Server` |
| 公网管理台 404 | 这是 Tunnel 的安全规则,管理台只能从服务器本机访问 |
| Android 端报 401 | Token 失效或缺失,在"设置"页重新登录 |
| Android 端 detect 报 503 | 后端没装 torch,会降级到纯规则(不影响使用) |
| `gradle` 报网络错误 | 首次构建需联网;若公司代理,设 `set HTTPS_PROXY=...` |
| APK 安装后打开白屏 | 检查后端地址;真机要改成局域网 IP,模拟器用 10.0.2.2 |

## 后续 TODO

1. 后端补 `GET /api/v1/family/pending`(列出需家人反馈的 record)
2. MacBERT 完整 fine-tune 训练
3. 家人端 Android 增加"待办列表"页(等 1 完成后)
4. 增加端到端集成测试
5. 上线前切换 HTTPS + 增加 Basic Auth / JWT
