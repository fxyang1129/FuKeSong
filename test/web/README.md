# 前端页面（web/index.html）

单文件、零依赖的 OCR 展示页：上传广告图 → 调用本地 OCR 后端 → 展示版面标注、
全文、JSON 与耗时统计；含同步 / 异步任务两种模式与实时进度，并默认开启
CORS 与明暗双主题。

## 运行方式

1. 先启动后端（另开终端）：

       python ocr_service.py --host 127.0.0.1 --port 8000 --preload

2. 打开页面（任选其一）：

   - 直接用浏览器打开 `web/index.html`（file:// 亦可，后端已开启 CORS `*`）；
   - 或在 `web/` 目录起静态服务：

         python -m http.server 8080
         浏览器访问 http://127.0.0.1:8080/index.html

3. 页面右上角状态点会显示后端连接状态；默认服务地址
   `http://127.0.0.1:8000`，可在工作台「服务地址」输入框中修改（记忆在
   localStorage）。

## 页面能力对照后端

- 同步接口：POST `/api/v1/ocr`（默认）
- 异步接口：POST `/api/v1/ocr/async` + GET `/api/v1/ocr/jobs/{job_id}` 轮询真实
  进度百分比与阶段提示
- 参数透传：`enhance_mode`（艺术字增强）、`read_mode`（阅读顺序）、
  `layout_mode`（版面分析）、`min_confidence`、`max_variants`
- 结果渲染："版面标注"页签用 SVG 按坐标叠加高亮框并可点击联动，
  "JSON"页签可复制给前端使用
- 页面通过 fetch 直接调用后端，无需任何构建工具

## 样式说明

- 明暗双主题：跟随系统（prefers-color-scheme），右上角按钮可手动切换并记忆
- 无外部字体/图标/CDN，全部系统字体 + 内联 SVG，离线可用
- 动效仅 transform/opacity，完整遵守 prefers-reduced-motion
