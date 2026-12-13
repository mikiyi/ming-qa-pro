# Changelog

本项目所有值得注意的变更都会记录在此文件。

格式遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/)，
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [2.9.4] - 2026-12-13

> 说明：仓库此前没有单独的 v2.9.3 记录；本节汇总 v2.9.3 之后合入的全部变更。

### Added

- `assert-completion` 输出 enforced scope（生效优先级、已判定/未判定用例数），未覆盖用例不再静默消失
- `init-project --track-reports`：需要跨提交留档时显式把 `reports/` 纳入 Git 跟踪
- CI 增加 ruff 静态检查（E9/F）与 pytest-cov 覆盖率采集（只采集、不设阈值）
- 新增 10 个回归测试文件，覆盖配置解析、端口检测、文件权限、报告跟踪、skill 同步、自检字段、CI 硬化、doctor 副作用等

### Changed

- 安装与分发文档统一指向 `mikiyi/ming-qa-pro`
- `.qa-agent/reports/` 默认改为运行态，不再纳入 Git 跟踪
- `doctor` 发现缺 Playwright Test Agents 时只提示安装命令，不再自动执行 `npx playwright install`
- `qa-self-check` 的 SC-201/202 改为基于产物断言，不再正则扫描自身源码
- CI 补最小权限、并发取消、任务超时，所有 action 固定到 commit SHA
- 同步 `CLAUDE.md`、`USAGE.md`、`SKILL.md`、`artifact-layout.md` 的统计与行为说明
- 内部标识扫描规则词表外置到仓库变量，命中结果不回显敏感词

### Fixed

- `run-loop` 在一条门禁命令都没执行时不再判 `passed`，改为 `skipped`
- 配置解析：`commands: {}` 不再导致 `AttributeError`；YAML/JSON 语法错误显式报错，不再静默降级
- 判定口径：`--priorities` 未覆盖的 P2/P3 用例不再静默跳过，就绪最高只能「有条件就绪」
- `assert-completion` 增加用例层 verified 闸门：全部 blocked/未实现/未执行的用例不再算已验证
- 端口占用检测改为精确匹配，避免 `:3000` 误命中 `:30001`；终止进程默认需确认，非交互环境不杀
- 自动起服务：`Popen` 后及时关闭日志句柄，避免 Windows 下日志文件长期被占用
- POSIX 下 `local/.env` 权限收紧到 600
- skill 同步默认不再写入用户仓库的 `.claude/skills`
- 修正嵌入式解释器、`python -I`、`PYTHONSAFEPATH=1` 下脚本目录导入失败
- 清理源码与文档中的 98 处控制字符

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
