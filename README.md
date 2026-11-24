# Apelin 20k 指令与 AI 人设源码补丁：私有 rootless 测试

启用时，只把 `.github/workflows/apelin-rootless.yml`、`ci/`、`apelin-0.4.10-instructions-20k.patch`、可选的 `apelin-0.4.10-ai-persona.patch`、`README.md` 和 `.gitignore` 放进你自己的 **GitHub 私有仓库**默认分支。不要加入 `apelin-project.json`、附件、构建目录或设备数据。无需添加 PAT 或自定义 token；工作流用 GitHub 自动提供的令牌只读私有仓库及其 Artifacts，无写入发布权限。

1. 在仓库 **Settings → Secrets and variables → Actions → Variables** 设置 `APELIN_MACOS_RUNNER` 为可用的 **Apple Silicon macOS** runner 标签。可另设 `APELIN_XCODE_DEVELOPER_DIR`（完整的 `…/Contents/Developer`），不设就用 runner 当前 Xcode。官方 v0.4.10 CI 用 `xcode-27` 和 Xcode 27.1；私有仓库不一定有该标签或镜像。runner 要完成 Xcode 首次设置，并有 iPhoneOS、iPhoneSimulator SDK；v0.4.10 的官方 SDK 门槛是 **iPhoneOS 27.1**。自托管建议使用隔离、可重置的 runner，不放设备数据或长期凭据。
2. 初次到 **Actions → Apelin rootless (private test) → Run workflow**，输入 `v0.4.10`。手动指定正式标签会重建，即使已有产物。定时任务在默认分支每天 03:23 UTC 检查，分页遍历从 `v0.4.10` 起发布的正式 `vX.Y.Z` Releases，不只查 `latest`；草稿、预发布和只有 tag 没有 Release 的版本不算。工作流只接受私有仓库的默认分支。GitHub 的排程可能延迟或漏跑；下次重新扫描，不依赖上次游标。若多个运行同时排队，GitHub 可能替换较早的待运行项；手动重试时以实际运行页为准。
3. 工作流先把正式标签解析为提交 SHA，按该 SHA 检出，并依次校验摘要、严格应用补丁。第一层 20k 优先选 `apelin-X.Y.Z-instructions-20k.patch`，否则选原有 `apelin-0.4.10-instructions-20k.patch`；第二层人设只选同版本的 `apelin-X.Y.Z-ai-persona.patch`，不跨版本回退。目前人设只支持已锁定的 v0.4.10；新正式版本仍按原规则跟踪，默认只尝试 20k。`ci/versions.json` 可额外锁定标签提交（锁定的标签若移动会报错）。选中的补丁不能干净应用或测试失败时不生成产物，不自动修补、不跳过失败层，也不取消其他版本。失败且无可用产物的版本会在后续排程重试。主机测试使用 `make harness`，另跑 `make old-runtime`（首次旧运行时下载约 5.4 GB），再用官方 `make deb-rootless` 编译、签名、打包和验包；不会构建官方 CI 的额外扩展包。
4. 成功后到该运行页下载 **Artifacts**，在解压目录运行 `shasum -a 256 -c SHA256SUMS`。产物是试用 `.deb`、`BUILD-INFO.txt`，以及上游构建生成时随附的 dSYM 压缩包。无 GitHub Release、无自动安装。测试包沿用官方的包标识符和版本，**不是能与正式版并装的补丁包**。

定时任务只跳过仍有同键可用产物的版本。键包含上游提交、按应用顺序排列的补丁文件名和 SHA-256、工作流/规划脚本摘要，以及 runner 和 Xcode 路径配置；本次改动会使旧流水线的键失效一次。runner 镜像原地换版本不会自动改变键，可手动重跑。Artifacts 请求保留 30 天（受仓库策略约束）；过期、删除或丢失后会重建，不把过期的成功运行当成有可下载产物。需要长期保留时，请及时下载包、校验和与匹配的 dSYM。若一直失败，先检查 Actions 的失败步骤和注释；修复配置/补丁后用指定标签重跑。若排队长时间不开始，先确认标签确实有可用 runner。

## AI 人设 / AI Persona

- **设置 → 智能体 → AI 人设**：仅一套全局人设，初始为空。保存空白或确认「恢复默认人设」只清空人设，不动普通自定义指令。上限为 20,000 个 Swift 字符和 128 KiB 文件（含末尾换行）；超限不截断、不能保存。
- **Settings → Agent → AI Persona**: one optional persona for all chats. Save an empty draft or confirm **Restore Default Persona** to restore Apelin’s defaults without touching Custom Instructions. The editor allows up to 20,000 Swift characters and 128 KiB per file, including the final newline.
- 固定的名字、身份和行为只在人设层优先；语气、篇幅、语言等默认偏好可由当次明确要求覆盖。工具权限、审批、授权、隐私、文件边界和模型服务规则不变。已打开的聊天在下一条提交的消息收到更新，清空不追溯删除聊天历史或已经发给模型服务的内容。不要把凭据写进人设。
- **源码回退**：从私有补丁仓库移除该版本的 `apelin-0.4.10-ai-persona.patch`，保留 20k 补丁，下一次构建就只应用 20k。回退不删除 App 数据目录中的 `Instructions/persona.md`；如需清除已保存内容，请先在有人设入口的版本里恢复默认。

离线跑 `python3 -B -m unittest ci.test_plan` 验证版本选择和产物判重；把官方 v0.4.10 固定提交的干净源码目录交给 `python3 -B ci/check_patch_chain.py <源码目录>`，可检查精确上下文、补丁顺序、人设回退和修改过的字符串目录是否覆盖上游要求的语言。CI 仍以实际 `git apply --index` 为准，且在运行耗时测试前用官方脚本检查完整本地化资源。完整编译与 Swift 回归需要上面所述的 macOS/Xcode 环境；本仓库只保存源码补丁和工作流。
