---
name: dsh-upgrade-ops
description: DSH 升级/闪退定位。先分清两条轨：desktop 轨走应用内自更新（不适用双处同步），web/CLI 轨必须同步「全局 CLI @deepseek-ai/dsh」与「profile 的 dsh-base/dsh-web-app」两处，否则 resolveBundleDir 优先加载旧 bundle 必闪退。含本机非标准 pnpm-global 路径、三 store 打架、插件 peer 失配、rc 版 retired bundle 自动摘除等坑。触发词：升级 DSH、DSH 闪退、dsh web 启动失败、配置 dsh-mobile、版本错配。
---

# DSH 升级与运维

> 与官方 DSH 升级文档的区别（防重复造轮子）：官方只讲通用升级，本 skill 记录**本机专属约定**——非标准 pnpm-global 路径、`resolveBundleDir` 导致「只升 profile 不升全局 CLI」必闪退、三个 pnpm store 打架、插件 peerDeps 锁旧版本线。环境专属踩坑清单，非官方文档的重复。

## 两条轨：先分清要升哪一条（2026-11-14 实测）

本机有两套 DSH，**升级姿势完全不同，别套错**：

| 轨 | 装在哪 | 版本怎么变 | 本 skill 的「双处同步」适用吗 |
|---|---|---|---|
| **desktop 轨**（日常在用） | `G:\DSH\Application`（Electron 打包，bundle 全在 `app.asar` 内） | **应用内更新**（下载 installer → 重启安装） | ❌ 不适用：profile 里没有 `@deepseek-ai/*` 核心包，不存在「两处不同步」；**千万别**往 desktop profile 装官方 bundle，那会按 installAnchor 遮挡 app.asar 的新 bundle |
| **web/CLI 轨**（旧的 `dsh web`） | pnpm-global + `profiles\web` | `dsh plugin add` + 全局 pnpm install | ✅ 就是下面「双处同步」那条铁律 |

desktop 轨升级的验证点（0.2.2-rc.1 → rc.3 → rc.5 → 0.3.0-rc.2 实跑过）：

- 版本：`G:\DSH\Application\DeepSeek Harness.exe` 的 FileVersion + `resources\runtime\primary-runtime\runtime.json` 的 `desktopVersion`；
- bundle 版本：`app.asar` 内 `dsh/node_modules/@deepseek-ai/*` 应**全部**等于新版本（解析 asar 头即可，勿解包）；
- **官方会自己改 profile**：rc.3 起 `@deepseek-ai/dsh-official-bundles` 的 `RETIRED_BUNDLES` 含 `@deepseek-ai/dsh-experimental-agent-team-profile`，app-boot 启动时把它从 `dsh.profile.bundles` **自动删掉**——这不是坏了；AgentTeam 能力已并入 `dsh-base`（`dsh-agent-team` + `dsh-tool-agent-team`），升后确认 `plugin_manager list_plugins` 里 `agent-team` / `tool-agent-team` 为 `fiberPhase=active` 即可；
- 插件是否真加载：`plugin_manager list_plugins` 看 `enabled=true` **且** `fiberPhase="active"`，只有 `enabled` 不算；
- 沙箱内 `netstat` / `Get-NetTCPConnection` / `git config` / 子进程 stdout 会被拒（named pipe denied），端口与静态体检要在**提权会话或普通终端**跑。

## 对外接口 / 影响面 / 可验证项

- 输入：用户说「升级 DSH」「DSH 闪退/启动失败」「配置 dsh-mobile」。
- 产出：正确升级命令序列 + 闪退根因定位 + 回滚方案。
- 影响面：只改 DSH 的全局 CLI 与 profile 两处安装，不碰业务数据/凭据。
- 可验证：`dsh --version` 与 profile `package.json` 的 `dsh-base`/`dsh-web-app` 三处版本一致；`dsh web --no-open` 能绑定端口且无 `parameter codec has no create() factory` / `agent-presets` 报错。

## 动手前硬门控（铁律一前置检查）

升级/迁移/改环境是最高优先级硬门控，四项缺一就停下补齐：

1. **检索已知坑与 issue**：同名问题往往早有人踩过——如「内测声明无法保存确认状态」早报在 deepseek-ai/deepseek-harness Discussion #860；「升级必须双处同步」是本 skill 铁律。
2. **检索官方 README/文档的正确姿势**：如 dsh-mobile 的 USAGE.md、DSH 升级说明，先读后动。
3. **备份关键配置 + 明确回滚方案**：至少备份 profile 的 `package.json` + `pnpm-lock.yaml`。
4. **确认版本兼容矩阵**：全局 CLI 与 profile 双处同步；三个 pnpm store 各指向谁；插件 peerDeps 是否锁旧版本线。

## 铁律：升级必须双处同步

DSH 有两处安装，**版本必须一致**：

| 处 | 位置 | 版本字段 |
|---|---|---|
| 全局 CLI | `C:\Users\Razer\Documents\Codex\pnpm-global`（非标准，`PNPM_HOME` 未设） | `global/v11/*/package.json` 里的 `@deepseek-ai/dsh` |
| profile | `C:\Users\Razer\.dsh\profiles\web\` | `package.json` 里的 `@deepseek-ai/dsh-base` + `@deepseek-ai/dsh-web-app` |

**只升一边 → 必闪退**。根因：启动器 `resolveBundleDir` 按 `[installAnchor, profileDir]` 顺序解析 bundle，全局安装目录优先。全局仍 0.1.5 时，会加载 0.1.5 的 `dsh-web-app`（引用已废弃的 `agent-presets` 复数），与 profile 0.1.7 的 `agent-preset`（单数）冲突 → `parameter codec has no create() factory` → 闪退。

## 正确升级姿势

1. 备份 profile：`package.json` + `pnpm-lock.yaml`（回滚用）。
2. 升 profile：
   `dsh plugin --profile web add '@deepseek-ai/dsh-base@<v>' '@deepseek-ai/dsh-web-app@<v>' <新插件@<v>>`
3. 升全局 CLI（**同版本**），并在全局项目目录内、用它自己的 store：
   `pnpm install --force --store-dir "C:\Users\Razer\Documents\Codex\pnpm-global\store" --virtual-store-dir "C:\Users\Razer\Documents\Codex\pnpm-global\store\v11\links"`
4. 验证三处版本一致 → `dsh web --no-open` 能绑端口。
5. 失败回滚：覆盖回备份的 `package.json` + `pnpm-lock.yaml` → `cd ~/.dsh/profiles/web && pnpm install`。

## 常见坑（按踩坑顺序）

1. **三 store 打架**：profile 用 `AppData\Local\pnpm\store\v11`，全局用 `Documents\Codex\pnpm-global\store`。跑 pnpm 务必 `--store-dir` 指对，否则报 `Unexpected store location` 或依赖装「残」（缺包 → Node 向上回退到旧版）。
2. **旧 hoist 残留挡路**：全局项目升级时，旧 0.1.5 的 `node_modules` 是「真实目录」非链接，`--force` 也不替换。需把整个 `node_modules` 改名移开，再干净 `pnpm install`。
3. **插件锁旧版本线**：`dsh-skill-studio` 等 peer 锁 `^0.1.5-rc.1`，升 0.1.7 会告警（`autoInstallPeers:false` 下通常只警告不硬阻断），但代码接缝（如 0.1.6 renderer-v2）只能启动后实测。**已确认翻车**：`dsh-session-ref@0.2.0`（为 0.1.2 构建、无 0.1.7 版）在 0.1.7 报 `unreachable variant in session-reference surface event` 打断本轮——0.1.7 核心已原生含 `session-reference`，该插件既冗余又坏，直接移除即可。仍重点盯 skill-studio / codex-migrate / skill-importer。
4. **闪退报错定位**：`invalid plugin ... received object` / `parameter codec has no create() factory` 往往不是单插件问题，而是「全局旧 bundle + profile 新依赖」错配。先查 `dsh --version` 是否与 profile 一致，再逐个排查缺包。
5. **设置写入全回滚（卡内测声明）**：双处都升到同版本后，若全局 CLI 与 profile 各有一份 `dsh-app-boot`（两个 pnpm store 硬链接），`bootstrapIncludes` 模块级 WeakMap 会分裂，profile 的 `dsh-config-editor` 调 `reconcileProfilePatches` 报 `dsh: profile reload requires the root Include entry` → settings.update 全回滚 → 内测声明锁死 + provider 迁不进。workaround：把 profile 的 `dsh-app-boot` 用 junction 指向全局同版本（脚本见 `redo-dsh-junction.ps1`）。上游已报 Discussion #860。
6. **子进程 Schannel TLS 报 SEC_E_NO_CREDENTIALS（0x8009030e）**：在 DSH sandbox（workspace-write 及更严）下，curl/git/PowerShell 等子进程用 Schannel 后端直连 HTTPS 会报 `AcquireCredentialsHandle failed: SEC_E_NO_CREDENTIALS`——**不是系统 Schannel 坏了，也不是密码套件被清空/根证书缺失，是 sandbox 破坏了子进程的 Schannel TLS**（上游 Discussion #2850；Codex 同款 issue #17459）。判据：Node(openssl)/certifi 直连正常、只有 Schannel 栈报错，且在 sandbox 外（普通终端）跑 curl 正常。workaround 走 openssl 栈：`git -c http.sslBackend=openssl`、curl 换 openssl 后端、Codex 设 `SSL_CERT_FILE`/`CODEX_CA_CERTIFICATE` 指 certifi。**勿删 `SCHANNEL\CipherSuites\Functions`**（不存在是默认态，删了无效，是误诊）。
7. **会话日志查看器 `dsh-session-log-explorer` 在 Windows 白屏**：`serve.mjs` 的 `localFile` 用 `filename.startsWith(directory + "/")` 判断路径前缀，Windows `resolve()` 返回反斜杠 → 前缀不匹配 → 所有静态文件（`/assets/*.js`）fallback 到 `index.html` → 前端 JS 加载成 HTML → 白屏。判据：请求 `/assets/*.js` 返回 HTML（len ≈477）而非 JS。临时修复：改 `pnpm dlx` 缓存包内 `serve.mjs`（在 scripts 子目录）的 localFile，让 `startsWith` 同时匹配 `directory + "/"` 与 `directory + "\\"`。上游待报（检索未见 issue）。
8. **端口 3080 EADDRINUSE → host-webserver 起不来 → 13 插件 pending → plugin tree 加载失败 → 闪退**：残留 DSH 实例占着 3080（重复双击桌面图标/反复重启攒下的僵尸 node）。判据：`netstat -ano | findstr :3080` 有 PID 处于 LISTENING，启动日志报 `listen EADDRINUSE: address already in use 127.0.0.1:3080`。修复：`taskkill /F /PID <占端口PID>` → 确认 `netstat -ano | findstr :3080` 无输出 → 再起 `dsh web`。**只开一个 DSH 实例，别重复双击**；重启走 `restart-dsh.ps1`（轮询等端口释放 + 验证绑定，见 `G:\CodexDS\DSH\INTRO\restart-dsh.ps1`）。
9. **端口 3443 EADDRINUSE（dsh-mobile 移动网关 vs 桌面 DSH 内置移动网关）→ plugin tree 加载失败 → 闪退**：DSHWEB（0.1.5 + `dsh-mobile`）与桌面 DSH（0.2.1 内置移动网关）同时运行、共用 `~/.dsh/mobile-access/setup.json`，DSHWEB 去绑 `10.37.9.159:3443` 撞上桌面已占端口。判据：`netstat -ano | findstr :3443` 有桌面进程 LISTENING，启动日志报 `dsh-mobile: Error: listen EADDRINUSE: address already in use 10.37.9.159:3443`。修复：改 `~/.dsh/mobile-access/setup.json` 的 `listenPort` 3443→3444（或禁用 DSHSWEB profile 里的 dsh-mobile）。注意：setup.json 两实例共用，改端口后桌面下次重启也读 3444、手机移动访问需重配对（二维码带新端口）；另有 bonjour mDNS「Service name already in use」冲突，非致命，3080 直连不受影响。

10. **桌面端「点更新没反应 / 装完版本没变」**：rc.2 时期官方承认的 Windows 应用内更新失败（rc.3 才修）。判据：更新包已在 `%LOCALAPPDATA%\@deepseek-aidsh-desktop-updater\pending\`，但版本不变。兜底：完全退出 DSH（任务管理器确认 `DeepSeek Harness.exe` 全退）→ 先核 `pending\update-info.json` 的 sha512，再手动运行 `pending\deepseek-harness-<ver>-win-x64.exe` → 装完**只开一个实例**（3080 EADDRINUSE 会假闪退）。
## 会话日志排障（DSH 崩溃 / agent 无法自述时）

本地落盘位置 + 离线查看器，不依赖运行中的 DSH、不调 LLM API：

- **完整原始日志**：`~/.dsh/sessions/<工作区>/<session-id>/session.v3.jsonl.zstd`（zstd 压缩 JSONL，含 subagents/）。
- **可读投影**：`~/.dsh/storages/session_projcache/sessions/session-*.json`（`{version, record}`，含 prompt/response）。
- **崩溃日志**：`~/.dsh/logs/startup-*.log`（报错点名的插件名）。

### 保底查看器（当前可用，已验证）

**dsh-replay**（npm，MIT，zoahdev，零依赖 Node 内置 zstd）——唯一能解码 DSH **v3** 格式的离线查看器：

```sh
pnpm dlx dsh-replay --file <session.v3.jsonl.zstd> --out replay.html   # 渲染 timeline
pnpm dlx dsh-replay --file <file> --stats                              # JSON 摘要（turns/steps/toolCalls）
```

- ⚠️ **v3/v4 分代**：桌面端 DSH 0.2.1（dsh-desktop）写 `session.v4.jsonl.zstd`（工具结果是 `tool` 角色一等消息），旧 WEB 0.15 线写 v3；`dsh-replay@0.2.0` 只有 v3 语义，桌面会话须用下面的桌面移植项目。
- **桌面移植项目（推荐，v4+v3 都已支持）**：`G:\DSH\CMAIN\CINTRO\launch-dsh-replay\`——内置 `@mingozhou/dsh-replay@0.4.2` 的 core+viewer（MIT，v4 原生解析、离线单文件 HTML），零依赖、只读；`node render.mjs --list | --latest | --id <id> [--out x.html]`，引导页 127.0.0.1:7781。
- 桌面一键启动：桌面快捷方式「DSH 会话回放」→ 该项目 `launch-dsh-replay.cmd`；`~/.dsh/launch-dsh-replay.cmd` 保留为转发入口（项目不在时回退旧 WEB 版）。
- **只读不覆盖原日志**：输出到 `%TEMP%\dsh-replay-out\`，原 `session.v3.jsonl.zstd` 原地不动。

### 多 agent 统一查看器调研（死局，别再绕）

目标「多 agent（DSH+Codex+Claude）统一罗列对话」的现成轮子全部卡死：

| 轮子 | 障碍 |
|---|---|
| `@gengwg/agentlens`（多 agent + DSH tested） | better-sqlite3 原生编译失败（本机无 VS Build Tools + Node24 缺 prebuilt） |
| `@1agents/session-reader`（多 agent） | 只支持 DSH v2/v4，**不支持 v3** |
| `agent-log-viewer`（多 agent） | 需 Bun + 不支持 DSH |
| 官方 `@deepseek-ai/dsh-session-format-v3-to-v4`（v3→v4 迁移库） | npm 装不了（依赖 `dsh-type-meta` 404） |

结论：多 agent 统一查看器暂无可用的，**保底用 dsh-replay（仅 DSH 但支持 v3）**。要「多 agent」只能自写（dsh-replay 的 v3 解码 + 多 agent 罗列壳）或等上游。

### 坑（保底方案踩过的）

- **不覆盖原日志**：任何迁移/转化只读原日志、输出新文件（`%TEMP%`），绝不原地改 `session.v3.jsonl.zstd`。
- **.cmd 中文编码**：桌面启动 .cmd 必须纯 ASCII/英文，中文会被 cmd GBK 解析成乱码拆断命令。
- **端口占用闪退**：引导服务被占（EADDRINUSE）时，要「打开浏览器 + `process.stdin.resume()` 保持进程」，否则脚本退出导致窗口闪退。

## 已验证版本对

- DSH 桌面端 `0.3.0-rc.3`（2026-12-17 实测）↔ 会话格式**仍 v4** ↔ 内置 Node **24.22.3**（engines 不变）↔ Cordis **4.2.1**（include/loader 1.2.1、timer 1.3.1、schemastery 3.20.1）↔ 10 个第三方插件 + `dsh-ui-fixes` + `deepseek-chat-import`（由 `dsh-web-app` 挂载）全 `active`（game-studio 0.1.0-rc.10 / dsh-mobile 0.8.14 / marktext link 0.1.13）↔ `app.asar` 388 个官方包全 0.3.0-rc.3 ↔ bundle 名单与依赖集合 rc.2↔rc.3 零变化、profile bundles 19 条不变 ↔ **CUA 默认启用**（cua-windows / app-cast / cua-animations active）。
- DSH 桌面端 `0.3.0-rc.2`（2026-12-15 实测）↔ 会话格式**仍 v4**（无 v5）↔ 内置 Node **24.22.3**（engines 要求 `^24.22.3 \|\| >=26.13.1`）↔ 10 个第三方插件 + `dsh-ui-fixes` + `deepseek-chat-import`（由 `dsh-web-app` 挂载）全 `active`（game-studio 0.1.0-rc.9 / dsh-mobile 0.8.14 / marktext link 0.1.13）↔ `app.asar` 388 个官方包全 0.3.0-rc.2 ↔ `dsh-deepseek-chat-import` 从 profile bundles 自动摘除并补入 `dsh-desktop-host`。
- DSH 桌面端 `0.2.2-rc.5`（2026-11-25 实测）↔ 会话格式**仍 v4** ↔ 11 个第三方插件 + `dsh-deepseek-chat-import` 全 `active`（含 game-studio 0.1.0-rc.6 / dsh-mobile 0.8.14）↔ 官方 rc.3↔rc.5 bundle 名单与 dsh-base 依赖集合**零差异**↔ 搜索默认路由变化已实测命中。
- DSH 桌面端 `0.2.2-rc.3`（2026-11-14 实测）↔ 会话格式**仍是 v4**（官方 session-format-status：latestFinalized=4 / latestReleased=4，**无 v5**）↔ 第三方插件 11 个全 active（审计 0 红 5 黄 13 绿；黄=元数据锁旧版本线，非失效）↔ launch-dsh-replay 继续可用。
- DSH 桌面端 `dsh-desktop 0.2.1-rc.5` ↔ 会话格式 **v4** ↔ 桌面移植项目 `launch-dsh-replay`（2026-11-04 实测：v4 会话可列/可渲染，v3 兼容）。
- DSH `0.1.5-rc.2` ↔ 各插件 0.1.5 线（旧稳定组合）。
- DSH `0.1.7-rc.2` ↔ `dsh-mobile@0.5.0` ↔ 全局 CLI `0.1.7-rc.2`（本次目标组合）。

### rc.5 起网页搜索的默认路由（2026-11-25 实测）

- 基础组合**不再设** `web.searchProvider`，由 `dsh-web` 按模型提供方路由选择：`deepseek-official` / `deepseek-account` 路由 → **服务端 Messages 搜索**（不按次收费、按 token 计费，会话日志追加 `web/deepseek-search-llm-request` 事件）；其他路由 → 仍 `deepseek-search-api`。
- 端点**不跟随 provider baseURL**：`web-search-deepseek.baseURL` → `$DEEPSEEK_SEARCH_BASE_URL` → `https://api.deepseek.com/anthropic/v1`。网关/自定义 baseURL 场景按官方指南 `docs/upgrade-guide/v0.2.2-rc.4/web-search-deepseek-model-default` 步骤 2/3 处理（设置页「网页搜索提供方」选 Search API，或选服务端搜索并填网关 Anthropic base）。
- 验证：用默认模型搜一次，会话日志出现 `web/deepseek-search-llm-request` 事件即为新路径生效（本机 2026-11-25 实测命中 1 条）。若搜索报错且无该事件：先查是否自定义了 `web.searchProvider` / `DSH_WEB_SEARCH_PROVIDER`，再查网关 baseURL。
- 沙箱内 `session_event_search` 会报 `session history storage is unavailable`；要验证事件需逐帧解码 `session.v4.jsonl.zstd`（多 zstd frame 拼接，`zstdDecompressSync` 只解第一帧，要按 `28 B5 2F FD` 魔数切帧）。

### 0.3.0 起迁移注意（2026-12-15 实测 0.3.0-rc.2）

- **Node 门槛**：`engines.node` 从 `>=24.9.0` → **`^24.22.3 || >=26.13.1`**；桌面版内置 Node 24.22.3（升后核 `runtime.json` 的 `node`）。Cordis 升 4.2.0（Loader/Include ~1.2、timer ~1.3、schemastery ~3.20）。
- **bundle 名单**：`RETIRED_BUNDLES` 变 4 项（+ `dsh-personalized-recommendations`、`dsh-deepseek-chat-import`）；后者从 profile `dsh.profile.bundles` 自动摘除，功能并入 `dsh-web-app`（入口改「设置 → 通用设置 → 数据管理」），行 id `deepseek-chat-import` 仍 active。rc.5→0.3.0-rc.2 实测：app-boot 自动摘除该行并**补入 `@deepseek-ai/dsh-desktop-host`**。`dsh-cua-bundle` 退役（改内置 `ui-cua.enabled`）。
- **工具注册**：工具执行器改根注册表（`dsh-tool-registry-native|ptc`）；`ctx.tools.register(tool, { when })` 已移除，**`ctx.tools.register(tool)` 单参仍在**；`defineTool` 仍要求 `parameters` DSL + `output.schema/render`；`tools/pre-execute` 与 `{kind:"ask"}` 仍在。
- **Session**：`dsh-session` 从 base 移除，拆为 `dsh-session-store` / `dsh-session-data-persisted`（`dsh-session` 包仍作为 peer 存在）；**格式仍 v4**；`Session.create` 等弃用改 `SessionData`/`SessionStore`；状态迁 `ctx.sessionData.register`；`sessionProjections.snapshot` 弃用但转调 `getProjections` 仍可用。
- **Agent**：移除声明式 `agents` 配置与 `agent-loop` 工厂，统一 `ctx.agents`（rc.2 已兼容旧 `agents` 配置启动）。
- **前端**：React 19；`ui-slots`/`ui-primitives`/`ui-dockkit`/`ui-react` 变插件包，JS/样式隔离、插槽 DOM/全局 Hook 变化 → 客户端插件（dsh-mobile / marktext / game-studio / feiyu-mood）只能升后实测。
- **Office**：工具改名 `document_*`（`/office` 统一），PDF 用 pypdf。
- **worker/工作树**：移除 `working_directory` 与委派 cwd，改 `enter_worktree`/`exit_worktree`；`workspace-write` 边界随会话 cwd；工作树 Git 写需额外授权。
- **新官方 skill**：`dsh-upgrade-plugin`——修复升级后因兼容性被禁的已安装插件；升级后若日志出现 `dsh: skipping profile bundle` / `disabling profile plugin`，先用它排查。
- **已知社区问题**：0.3.0-rc.1 在 Windows Desktop 上插件页启用的 bundle 约 1 秒被自动禁用（Discussion #15530）；旧行 `@deepseek-ai/dsh-tool-office` 只在开 Session 时报错（#15443）；安装目录被占时自动更新改名失败（#15660）。本机 2026-12-15 升 rc.2 实测未复现前两项。

### 0.3.0-rc.3 注意（2026-12-17 实测）

- **小步升级**：无 Breaking、无迁移指南（`docs/upgrade-guide/v0.3.0-rc.3` 404）；bundle 名单与 `dsh-base`/`dsh` 依赖集合与 rc.2 零差异（仅内部包版本号与 Cordis 家族 4.2.0→4.2.1 小版本：include/loader 1.2.1、timer 1.3.1、schemastery 3.20.1、cosmokit 1.10.1）；Node 门槛不变 `^24.22.3 || >=26.13.1`。
- **CUA 默认启用**：`dsh-cua` / `cua-provider-registry` / `cua-windows` / `app-cast` / `cua-animations` 全 active；新增 CUA 投屏预览 + 界面虚拟指针；首次使用有说明引导。电脑操作照旧按需授权；不需要可在插件页关闭。
- **社区已知**：Windows CUA 窗口截图高频报 `WINDOW_CHANGED`（Discussion #15560）在 0.3.0-rc.3 仍复现（整屏截图/无障碍树/输入正常，窗口级截图多数失败）；Windows 桌面自动更新遇安装目录被其他进程占用会失败（#15660，未指版本）→ 升级前先退掉所有 `DeepSeek Harness.exe` 与占目录的 VS Code/Node。
- **升后实测**：`app.asar` 388 个官方包全 rc.3、Cordis 4.2.1；profile `package.json` 与升级前**逐字节一致**（rc.3 不再自动改 bundles，19 条不变）；10 个第三方插件 + `dsh-ui-fixes` + `deepseek-chat-import`（由 `dsh-web-app` 挂载）全 active（Cordis 4.2.1 下无插件被禁，含 game-studio 0.1.0-rc.10）；会话格式仍 v4、`session_scan` 283 会话 header-ok、Agent Teams 正常。
## 多机部署场景（ABC）与三能力适配

### 三台机器部署形态

| 机 | 角色 | 铁律形态 | 事前强制 | 日志查看 |
|---|---|---|---|---|
| A（本机 DSH·Razer） | 主工作机 | AGENTS.md 常驻 | `dsh-retrieval-guard`（ask 弹窗版，`tools/pre-execute` 轮次级） | dsh-replay 保底（解码 v3）+ 引导页 + 桌面一键 |
| B（Codex 部署·LENOVO） | 部署 agent-deploy 框架 | AGENTS.md + config.toml | 待适配（Codex 有 hook：PreToolUse） | 待适配（Codex 日志格式不同） |
| C（提示词学习） | 未部署，仅提示词要求学习 | 对话里一句话 | 无 | 无 |

### 核心教训

- **铁律执行力 = 部署形态**：C（提示词学习）最易跳过铁律；B（原生部署）次之；A（常驻注入 + harness 硬门控）最强。要「保证」先检索，必须 harness 门控，不能靠提示词。
- **「医者无法自医」**：agent 崩溃/无 LLM 时无法自述，必须有无模型 API 依赖的离线日志查看器兜底。
- **检索保底**：`web_search` / `open-source-scout` 为主；不可用时 `web_fetch` 百度搜索（`www.baidu.com/s?wd=`）或人工检索兜底。文心（`wenxin.baidu.com/search`）是 AI 助手界面，web_fetch 只能拿标题、**不能自动化检索**，仅作人工保底。

### 三能力跨机落地状态

1. **事前强制（先检索门控）**：A 已实现（`dsh-retrieval-guard`，`tools/pre-execute` + `{kind:"ask"}` 弹窗 + 轮次级）；B 可适配——Codex 有 hook 机制（官方 `codex-hooks.md`、`vinctor-codex-hook`），用 PreToolUse hook 实现同款「未检索拦截」；C 无法（未部署，无 harness）。
2. **日志查看**：A 已实现（dsh-replay 保底：解码 v3 + 引导页 + 桌面一键）；B 待适配（Codex 日志格式/位置不同）；C 无本地日志。
3. **引导部署（桌面一键 + 引导导入）**：A 已实现（`launch-dsh-log-viewer.ps1` + 桌面快捷方式「DSH 日志查看器」）；B/C 待做。

## 0.1.5-rc.2 稳定态约束（本机实测，勿破坏）

- **三组件显式声明 + 锁精确版**：`@deepseek-ai/dsh-client-runtime` / `dsh-client-ui-slots` / `dsh-client-ui-primitives` 必须显式写在 profile `dependencies` 且**锁 `0.1.0-rc.6` 精确版**（不能用 `^`，会漂移到 `0.1.0-rc.8` → 与 0.1.5 核心版本错位 → `dsh web` 启动永久卡死零输出）。`autoInstallPeers:false` 下 peer 不自动装，显式声明是唯一稳定做法。
- **文件浏览器用 `dsh-file-explorer-kit`（^0.3.8）**，**不用** `@jie-rong-214/dsh-file-explorer`：后者 client 代码硬编码旧架构 `ctx.workspaces`/`ctx.sessions`（复数服务），0.1.5 只有 `ctx.workspaceRegistry`/`ctx.sessionProjections`（单数），加载失败。`dsh-file-explorer-kit` 0.3.4+ 用 `ui-slots`/`ui-workspace`（0.1.5 都有），支持任意绝对路径跳转。
- **patchReload 用 `startup`**（`live` 需要 Cordis HMR 服务，0.1.5 环境无 HMR → `watchUserPatches` 抛错崩溃）。
- **目录选择器只能从 C 盘 home 开始**：browse 后端固定从 `os.homedir()`（`C:\Users\Razer`）列目录，无法逐级浏览到别的盘（G 盘等）。去别的盘 = 弹窗右上角**铅笔图标 → 输入绝对路径（如 `G:\CodexDS\DSH\MAIN`）→ 回车跳转**（官方 issue #256 的恢复入口，图标隐蔽易漏）。native 原生对话框若在后台启动（Codex 启动）下不可见，改普通 PowerShell 前台 `cd C:\Users\Razer\Documents\Codex; dsh web` 即可。
- **换轮子优先于自行修复**：插件因架构重构不兼容时，先找「兼容当前 DSH 版本的同类轮子」替换（file-explorer → dsh-file-explorer-kit），不要 patch 旧插件的 client.js——架构重构后 API 变了，patch 服务名也救不了（`sessions.list()`/`binding` 无对应），且脆弱、下次 pnpm install 就失效。
