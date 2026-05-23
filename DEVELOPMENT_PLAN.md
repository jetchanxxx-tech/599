# Python 网页动画直播数据抓取开发思路文档

## 1. 项目背景
针对类似 `599.com` 的体育比分直播网站，其“动画直播”区域通常使用实时渲染技术展示赛场情况。为了实现高频率（如 100ms）的数据监控与抓取，传统的 DOM 解析已失效，需要深入底层渲染逻辑进行数据提取。

## 2. 页面结构分析
- **外层容器**: 页面通过 `<iframe>` 嵌入第三方动画供应商的内容。
- **渲染引擎**: 核心动画区域由 HTML5 `<canvas>` 元素承载。
- **数据来源**: 浏览器通过 WebSocket 或高频 HTTP 轮询获取二进制/JSON 比赛事件数据，随后由 JavaScript 实时绘制到 Canvas 上。

## 3. 技术方案对比

| 方案 | 原理 | 优点 | 缺点 | 建议频率 |
| :--- | :--- | :--- | :--- | :--- |
| **OCR 识别** | 对 Canvas 区域定时截图并运行 OCR 库 | 不依赖内部逻辑，通用性强 | CPU 占用极高，背景干扰大，延迟高 | > 1000ms |
| **JS Hooking** | **劫持浏览器绘图 API (fillText)** | **100% 准确，性能极高，接近 0 延迟** | 需要处理 iframe 跨域注入 | **< 100ms** |
| **网络协议分析** | 拦截并解密 WebSocket 数据包 | 最彻底，不依赖页面渲染 | 协议可能加密/压缩，逆向成本高 | 实时 |


## 4. 核心实现思路 (推荐方案：JS Hooking)

### 4.1 技术栈
- **语言**: Python 3.10+
- **自动化工具**: Playwright (支持异步，性能优于 Selenium)
- **拦截目标**: `CanvasRenderingContext2D.prototype.fillText`

### 4.2 执行流程
1. **初始化**: 使用 Playwright 启动 Chromium，配置 Stealth 插件绕过检测。
2. **脚本注入**: 在页面加载之初（`add_init_script`），向全局注入 Hook 脚本。
3. **API 劫持**:
   - 重写 `fillText(text, x, y)` 方法。
   - 在方法内部将 `text` 内容及其坐标、时间戳推送到一个全局数组 `window._capturedData`。
   - 调用原始 `fillText` 确保动画显示正常。
4. **数据同步**: Python 异步循环读取 `window._capturedData`，处理后清空数组，实现流式抓取。

## 5. 关键挑战与对策
- **WebGL 渲染**: 如果网站使用 WebGL (3D) 渲染而非 2D Canvas，则需 Hook `bufferData` 或特定渲染管线。
- **Iframe 注入**: Playwright 默认会在所有 frame 注入脚本，需确保 `context.add_init_script` 涵盖了子框架。
- **反爬虫检测**: 需伪造 User-Agent、指纹信息，并处理可能的 headless 检测。

## 6. GUI 界面设计

### 6.1 技术选型
- **GUI 框架**: PyQt6 — 信号/槽机制天然支持跨线程安全通信，QTimer 适合定时刷新，Qt 组件丰富。
- **TTS 引擎**: pyttsx3 — 离线可用，底层调用 Windows SAPI5，支持语速/音量/音色调节，独立线程运行不阻塞 UI。

### 6.2 界面布局
```
┌──────────────────────────────────────┐
│  [URL 输入框] [确定] [停止]  [设置]    │  ← 顶部控制栏
├──────────────────────────────────────┤
│                                      │
│   比赛: 湖人 vs 勇士                  │  ← 比赛信息
│                                      │
│   “主队 湖人 请求暂停”                │  ← 文字从底部出现
│   “勇士 三分球 未中”                  │     向上滚动推移
│   “湖人 后场篮板”                     │
│   “比赛 第一节 开始”                   │  ← 最早的消息(顶部)
│                                      │
├──────────────────────────────────────┤
│  状态: 监控中 | 刷新间隔: 300ms | 消息数: 128  │  ← 状态栏
└──────────────────────────────────────┘
```

### 6.3 核心功能模块

#### 6.3.1 URL 输入与监控控制
- 输入框支持输入直播间 URL
- 点击「确定」→ 启动 Playwright 加载页面 + 注入 Hook 脚本
- 点击「停止」→ 关闭浏览器实例，停止数据抓取
- 「设置」按钮 → 弹出配置窗口，调整刷新间隔、TTS 语速、音量等

#### 6.3.2 文字自下而上播报
- 使用 `QListWidget` 实现垂直滚动列表
- 新消息插入列表底部，自动滚动到最新一条
- 每条消息显示时间戳前缀（如 `[14:32:05] 主队 湖人 请求暂停`）
- 支持设置最大保留消息数（如 500 条），超出自动清理顶部旧消息

#### 6.3.3 Windows TTS 语音播报
- 使用 `pyttsx3` 初始化 SAPI5 引擎
- 独立线程运行 TTS，通过 `queue.Queue` 接收待播报文本
- 支持中断当前播报（重要事件优先，如”进球”打断普通播报）
- 消息优先级: 进球/红黄牌 > 一般事件（暂停/换人） > 普通文字
- 可配置语速（默认 180 wpm）、音量（默认 80%）

#### 6.3.4 刷新间隔配置
- 默认 300ms，在设置面板中可调整（范围 100ms ~ 5000ms）
- 使用 `QTimer` 定时从数据队列取数据刷新 UI

## 7. 多线程架构

```
┌──────────────────────────────────────────────────┐
│                    Main Thread (GUI)              │
│  PyQt6 事件循环 | QTimer 300ms | UI 渲染         │
└────────┬──────────────────────────┬──────────────┘
         │ queue.Queue              │ queue.Queue
         ▼                          ▼
┌─────────────────────┐  ┌─────────────────────────┐
│  Worker Thread 1     │  │  Worker Thread 2         │
│  (Playwright 抓取)    │  │  (TTS 语音播报)           │
│                     │  │                         │
│  - 启动 Chromium     │  │  - pyttsx3 引擎         │
│  - 注入 fillText     │  │  - 优先级队列处理        │
│    Hook             │  │  - 可中断当前播报         │
│  - 轮询 capturedData │  │                         │
│  - 推入数据队列       │  │                         │
└─────────────────────┘  └─────────────────────────┘
```

### 线程间数据流
1. **Playwright Worker** → `data_queue` → **GUI Main Thread**: 抓取到的文字 + 时间戳 + 元数据
2. **GUI Main Thread** → `tts_queue` → **TTS Worker**: 筛选后需要播报的文字（带优先级标记）

### 线程安全
- PyQt6 信号/槽 (`pyqtSignal`) 用于跨线程 UI 更新
- `queue.Queue` 用于线程间数据传输
- `QMutex` / `QLock` 保护共享状态（如停止标志位）

## 8. 依赖清单

```txt
# 核心依赖
playwright>=1.40.0
PyQt6>=6.5.0
pyttsx3>=2.90

# Windows 平台无需额外安装 TTS 引擎 (系统自带 SAPI5)
```

## 9. Windows 安装包打包方案

### 9.1 目标
将 Python 程序打包为独立的 Windows 安装程序 (.exe)，用户无需手动安装 Python 环境即可运行。

### 9.2 技术选型

| 工具 | 用途 | 选型理由 |
|------|------|---------|
| **PyInstaller** | Python → .exe 打包 | 成熟稳定，支持 Playwright/ PyQt6 / pyttsx3 打包 |
| **Inno Setup** | 制作 Windows 安装向导 (.exe) | 免费开源，支持环境检测、依赖捆绑、注册表、快捷方式 |

### 9.3 打包流程

```
Python 源码
  │
  ▼
PyInstaller (pyinstaller build.spec)
  │  - 打包 Python 解释器 + 所有 .py → 单个 .exe
  │  - 收集 Playwright / PyQt6 / pyttsx3 的 .dll / .pyd
  │  - 内嵌 hook.js 为 data file
  │
  ▼
dist/直播文字监控/
  │  - 直播文字监控.exe     (主程序)
  │  - chromium/            (Playwright 浏览器, 可选捆绑或在线下载)
  │  - _internal/           (Python 运行时 + 依赖库)
  │
  ▼
Inno Setup (.iss 脚本)
  │  - 将 dist/ 目录打包为安装包
  │  - 添加安装向导页面 (许可协议、安装路径选择)
  │  - 创建桌面快捷方式
  │  - 写入卸载信息到注册表
  │
  ▼
直播文字监控_Setup_v1.0.exe  ← 分发给最终用户
```

### 9.4 PyInstaller Spec 关键配置

```python
# build.spec
a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('hook.js', '.'),               # 钩子脚本
        # Playwright 浏览器文件 (见下方说明)
    ],
    hiddenimports=[
        'pyttsx3.drivers.sapi5',        # Windows TTS 驱动
        'comtypes', 'ctypes',            # pyttsx3 依赖
        'playwright.async_api',          # Playwright
        'PyQt6.sip',
    ],
    hookspath=[],
    ...
)
```

### 9.5 关键挑战与对策

#### 9.5.1 Playwright 浏览器捆绑
- **问题**: Playwright 需要完整的 Chromium 浏览器 (~150MB)，PyInstaller 默认不会打包
- **方案 A (推荐)**: 在安装程序中集成 `playwright install chromium` 步骤
  - Inno Setup 的 `[Run]` 段在安装完成后自动执行
  - 优点: 安装包体积小 (~50MB)，Chromium 版本独立管理
  - 缺点: 需要网络连接
- **方案 B**: 将 Chromium 浏览器一并打包进安装程序
  - 使用 `playwright install chromium` 后拷贝 `%LOCALAPPDATA%/ms-playwright/` 到 dist/
  - 运行时设置 `PLAYWRIGHT_BROWSERS_PATH` 环境变量指向本地目录
  - 优点: 完全离线安装
  - 缺点: 安装包体积大 (~200MB+)

#### 9.5.2 环境检测
Inno Setup 安装脚本中实现:
- 检测操作系统版本 (最低 Windows 10)
- 检测是否有网络连接 (方案 A 需要)
- 检测磁盘空间 (> 1GB 推荐)

#### 9.5.3 运行时依赖清单
打包时需要确保以下运行时组件被正确收集:

| 组件 | 来源 | 用途 |
|------|------|------|
| `python3.dll` + `python313.dll` | Python 安装目录 | Python 解释器 |
| `Qt6Core.dll`, `Qt6Widgets.dll` 等 | PyQt6 包 | GUI 框架 |
| `sapi5.py` | pyttsx3 包 | Windows 语音合成 |
| `playwright/driver/` | playwright 包 | 浏览器驱动协议 |
| `chromium-*/` | playwright install | 浏览器内核 (方案 B) |
| `hook.js` | 项目文件 | Canvas 劫持脚本 |

### 9.6 Inno Setup 脚本模板

```ini
[Setup]
AppName=直播文字监控
AppVersion=1.0
DefaultDirName={pf}\直播文字监控
DefaultGroupName=直播文字监控
OutputDir=.\installer
OutputBaseFilename=直播文字监控_Setup_v1.0
Compression=lzma2
SolidCompression=yes

[Files]
Source: "dist\直播文字监控\*"; DestDir: "{app}"; Flags: recursesubdirs

[Icons]
Name: "{commondesktop}\直播文字监控"; Filename: "{app}\直播文字监控.exe"
Name: "{group}\直播文字监控"; Filename: "{app}\直播文字监控.exe"

[Run]
; 首次运行前安装 Chromium 浏览器
Filename: "{app}\直播文字监控.exe"; Parameters: "--install-browser"; \
    Description: "安装 Chromium 浏览器 (必需)"; Flags: runhidden

[UninstallRun]
; 清理 Playwright 缓存 (可选)
Filename: "{cmd}"; Parameters: "/c rmdir /s /q ""%LOCALAPPDATA%\ms-playwright"""

[Code]
function InitializeSetup: Boolean;
begin
  // 检测 .NET / VC++ 运行库等系统依赖
  Result := True;
end;
```

### 9.7 开发与构建命令

```bash
# 1. 首次构建
pip install pyinstaller
pyinstaller --onefile --windowed --name "直播文字监控" main.py

# 2. 根据报错调整 build.spec 的 hiddenimports 和 datas

# 3. 构建安装包 (安装 Inno Setup 后)
iscc setup.iss

# 4. 输出: installer/直播文字监控_Setup_v1.0.exe
```

### 9.8 CI/CD 自动化构建
- 使用 GitHub Actions，在 Windows runner 上执行:
  1. `pip install -r requirements.txt`
  2. `playwright install chromium`
  3. `pyinstaller build.spec`
  4. `iscc setup.iss`
  5. 上传 installer/ 目录为 release artifact

## 10. 项目当前状态

### 10.1 已实现功能
- PyQt6 GUI 界面：URL 输入、刷新间隔可配（100-5000ms）、文字自下而上滚动
- 实时播报：Windows TTS (pyttsx3 + SAPI5)，支持高优先级事件打断
- 数据源：通过 Hook 脚本直接读取页面 `$nuxt.$store.state.football.liveInfo.matchInfo.matchLive`
- 多线程架构：GUI 主线程 + Playwright 抓取线程 + TTS 播报线程
- 事件增量追踪：基于数组下标计数，不依赖 msgId
- 关键词高亮：进球/红牌/点球等红色加粗显示
- 系统 Chrome 集成：使用 `launch_persistent_context` + `channel=”chrome”` 加载页面

### 10.2 已验证可工作的链路
| 环节 | 状态 |
|------|------|
| Playwright + 系统 Chrome 加载页面 | 通过 |
| Nuxt.js store 数据读取 (matchLive) | 通过 |
| Hook 脚本注入与事件追踪 | 通过 |
| GUI 文字展示与滚动 | 通过 |
| TTS 语音播报 | 通过 |

### 10.3 已知限制（服务端反爬）
- **比分推送 WebSocket** (`wss://score-p.599.com/scorepush/football`) 被 Cloudflare 拦截，返回 520 错误
- 导致 Vuex store 不会实时更新，matchLive 停留在页面初始加载时的快照
- 这是 599.com 服务端的反爬策略，影响所有自动化浏览器（Playwright/Selenium/Puppeteer）
- **当 WebSocket 偶然连通时**，工具能正常实时抓取事件（已验证抓取到”球出底线,主队获得角球”、”客队中场组织进攻”等）

### 10.4 尝试过但未成功的方案
| 方案 | 结果 |
|------|------|
| Canvas fillText Hook | 页面使用 SVG 矢量渲染，不调用 fillText |
| add_init_script 注入 | Nuxt.js 初始化时清除了 setInterval |
| CDP 连接用户真实 Chrome | Windows 下 `--remote-debugging-port` 不稳定 |
| Dispatch Vuex action 刷新数据 | API 调用同样被 Cloudflare 拦截 (Network Error) |

### 10.5 后续优化方向
- **数据结构化**: 将抓取到的散碎文字（如”控球”、”进球”、”主队名称”）结合坐标信息还原为业务逻辑。
- **异常重试**: 针对网络波动导致的页面崩溃或 Iframe 加载失败建立自动重连机制。
- **多进程部署**: 针对多个直播间同时抓取时，利用多进程模型分担渲染压力。
- **历史记录**: 将每次监控的文字存档为 SQLite，支持回放查看。
- **反爬突破**: 研究 WebSocket 签名算法或代理方案，绕过 Cloudflare 520 限制。
