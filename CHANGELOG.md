# Changelog

本项目所有值得注意的变更都会记录在此文件。

格式遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/)，
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [Unreleased]

### Fixed

- **CI**：Python 3.9 不再安排在 `ubuntu-latest`（24.04+ 的工具缓存已不提供 3.9），
  最低版本单独落到 `ubuntu-22.04` 验证
- **测试**：所有文本模式子进程调用显式指定 UTF-8，修复 windows runner（cp1252）
  上中文断言变乱码导致的 4 个 job 全红；新增 AST 扫描测试防止回归
- **run 证据**：sidecar 缺失时 `aggregate-runs` 能解析 `# run` 头（此前只认
  `# run-with-env`，日志全部落进 `unmatchedLogs`、`totalCases=0`）
- **show-knowledge**：兼容写入端的 `{"module","entries"}` 格式，不再抛
  `AttributeError: 'str' object has no attribute 'get'`
- **run-with-env / run-e2e**：子进程超时不再裸抛 traceback，按 `exit_code=124`
  写日志与 sidecar，聚合层能看到这次执行
- **install.sh**：路径含空格不再被拆成多个参数；`--skills-path` / `--target`
  缺值给出明确报错
- **install-skill**：安装源与目标相同时拒绝执行，避免 `--force` 先删源再复制失败
- **CLI 入口**：`-V/--version` 只在首个参数生效；`OSError` / 子进程超时转成中文
  错误并以退出码 2 结束
- **knowledge / manifest**：自动剥离 BOM；文件损坏时直接报错，不再静默覆盖成空
- **路径穿越**：knowledge 文件名与报告归档副本名统一校验，拒绝 `..` 与非法字符
- **run 文件名**：改用毫秒时间戳 + 去重，同一秒内多次执行不再互相覆盖
- **报告源指纹**：改用「路径 + 内容 hash」（原来只有 name + mtime）；非 git 目录
  渲染时不再把 `fatal: not a git repository` 打到 stderr
- **manifest**：读-改-写加 `manifest.lock` 互斥锁，30 秒陈旧锁自动回收

## [2.0.0] - 2026-09-16

首次公开发布。与内部使用的 1.1.x 相比，主要是分发方式与内部耦合的移除。

### Added

- 三条标准安装渠道：`npx skills add`、Claude Code 插件市场、从源码运行安装脚本
- `.claude-plugin/marketplace.json` 与 `plugin.json`，支持 Claude Code 插件市场
- GitHub Actions CI：3 平台 × 2 Python 版本跑测试，外加 shellcheck、
  插件清单校验、内部标识扫描
- `docs/` 下的安装、配置、架构三篇文档
- 中英双语 README
- MIT 许可证

### Changed

- **仓库结构**：8 个 skill 目录从仓库根迁移到 `skills/` 子目录，
  使其能被 `npx skills` 的容器目录扫描规则发现
- **通知机制**：webhook 从企业微信专用改为通用 markdown POST，
  兼容企业微信与钉钉；配置项 `notify.webhook` 默认留空
- **多模型交叉审查**：不再内置任何默认网关地址，必须通过
  `QA_AGENT_LLM_BASE_URL` 或 `--base-url` 显式配置
- `install.sh` / `install.ps1` 不再修改用户的 shell 配置文件或用户 PATH

### Removed

- **破坏性变更**：删除 `upgrade` 子命令。请改用各安装渠道自带的更新能力：
  `npx skills update` 或 `/plugin update ming-qa@ming-qa`
- 删除 `DEFAULT_WEBHOOK_URL` 常量。此前 `init-project` 生成的配置默认会向一个
  硬编码地址推送告警，现在不会向任何地址发送数据，除非用户显式配置
- 删除 `DEFAULT_BASE_URL` 的内网网关地址
- 删除 `latest.json` 与基于私有 CDN 的自更新机制
