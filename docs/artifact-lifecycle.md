# 产物生命周期（分类 / 轮次 / 清理）

本文定义 QA Agent 在用户仓库里产生的全部文件：哪些是长期资产、哪些是运行态、哪些可以随时删除，以及同一天多次执行时如何区分。

## 一、分类矩阵

| 类别 | 路径 | 入库 | 可删除 | 重建方式 |
|---|---|---|---|---|
| A. 持久化资产 | `.qa-agent/config/` | ✅ | ❌ | 手工 / `init-config` |
| | `.qa-agent/cases/` | ✅ | ❌ | 重新确认用例 |
| | `.qa-agent/spec-tasks/` | ✅ | ❌ | `generate-spec-tasks` |
| | `.qa-agent/knowledge/` | ✅ | ❌ | 经验累积，删了不可恢复 |
| | `.qa-agent/profiles/`、`risk-rules/`、`fixtures/` | ✅ | ❌ | `detect-profile` / 手写 / 模板 |
| | `.qa-agent/tests/api|e2e/` 脚本源码 | ✅ | ❌ | 重新生成（成本高） |
| | `.qa-agent/tests/package.json`、`playwright.config.*` | ✅ | ❌ | `init-project` |
| B. 运行态 | `.qa-agent/current/`（含 `runs/`、`report.html`、`run.json`） | ❌ | ✅ | 重跑阶段 |
| | `.qa-agent/current/runs/*.log`、`*.meta.json` | ❌ | ✅ | 重跑用例 |
| C. 归档 | `.qa-agent/archive/<runId>.zip` | ❌ | ✅（超限自动淘汰） | 无法重建，按策略保留 |
| | `.qa-agent/archive/index.json`、`latest.json` | ❌ | ✅ | 扫描 zip 重建 |
| D. 临时/缓存 | `.qa-agent/tmp/`、`cache/` | ❌ | ✅ 随时 | 自动生成 |
| | `.qa-agent/tests/node_modules/` | ❌ | ✅ 随时 | `npm install` |
| | `.qa-agent/tests/playwright-report/`、`test-results/` | ❌ | ✅ 随时 | 重跑生成 |
| | 旧布局 `.qa-agent/runs/`、`reports/` | ❌ | ✅ 迁移后可删 | 已由 current 取代 |
| E. 协议文件 | `.claude/agents/`、`.codex/agents/`、`.mcp.json` | ✅/可选 | ❌ | `install-playwright-agents` |

判断口诀：**A=资产（删了要重建知识或脚本），B=本轮工作台，C=历史快照，D=随时可清，E=Agent 协议入口**。

## 二、轮次标识与同日多次执行

### runId 规范

```
{module}-{runType}-{YYYYMMDD-HHMMSS}-{seq}
```

| 片段 | 说明 |
|---|---|
| `module` | 模块 slug；未指定时为 `all` |
| `runType` | `acceptance` / `regression` / `incremental` / `hotfix` |
| 时间戳 | 轮次开始时间（本地时区） |
| `seq` | 同秒递增两位（`01`、`02`…），彻底避免覆盖 |

示例：

```
order-acceptance-20261213-090000-01
order-regression-20261213-103000-01
order-regression-20261213-103000-02   ← 同秒第二次执行
```

### 三层区分手段

| 层 | 载体 | 作用 |
|---|---|---|
| 名字 | `archive/<runId>.zip` | 一眼看出模块、类型、时间 |
| 元数据 | `.qa-agent/current/run.json` | runId、gitHead、开始/结束时间、门禁结论、状态 |
| 索引 | `.qa-agent/archive/index.json` | 检索“某模块全部回归及其 readiness” |

`current/run.json` 字段：

```json
{
  "version": "1.0",
  "runId": "order-regression-20261213-103000-01",
  "module": "order",
  "runType": "regression",
  "startedAt": "2026-12-13T10:30:00+08:00",
  "finishedAt": "2026-12-13T11:02:11+08:00",
  "gitHead": "79cf0c2",
  "status": "running | completed",
  "gates": {"completion": "passed", "codeReview": "passed", "readiness": "ready"}
}
```

`archive/index.json` 每项包含 `runId / archive / module / runType / startedAt / finishedAt / status / gates / fileCount / sizeBytes`，按 `startedAt` 排序。

### 单活跃轮约束

同一仓库同一时间只允许一个活跃轮。需要并行时复制仓库或在 CI 使用独立 workspace；不引入 `runs/<runId>/` 多活目录，避免 Agent 固定读取 `current/` 的约定被破坏。

## 三、生命周期

```
collect-context / init-project
   ├─ current/ 有 report.html 或 readiness-check.json
   │    → 归档为 archive/<上一轮 runId>.zip
   │    → 更新 index.json，按 archiveKeep 淘汰
   │    → 清空 current/（重建空 runs/）
   ├─ 生成新 runId → 写 current/run.json（status=running）
   ▼
阶段执行（产物全部写 current/，sidecar 带 runId）
   ▼
render-report → current/report.html，run.json.status=completed + gates
   ▼
下一轮开始或 archive-run → 归档
```

## 四、清理与保留策略

| 动作 | 规则 | 入口 |
|---|---|---|
| 自动归档 | 新一轮开始时，只归档已完成轮（有 report/readiness） | `init-project`、`collect-context` |
| 自动淘汰 | 按 `startedAt` 保留最近 `paths.archiveKeep`（默认 10） | 每次归档时 |
| 手动清理缓存 | 只清 D 类：`--tmp --cache --runtime --legacy` | `clean`（默认 dry-run） |
| 清空历史 | 需显式 `--archive --yes` | `clean --archive --yes` |
| 迁移旧布局 | `runs/`→`current/runs/`、`reports/`→`archive/legacy-reports-*.zip`、QA 生成的 `tests/`→统一测试根 | `migrate-layout`（默认 dry-run） |

安全边界：

- `clean` 永不删除 A 类资产、`current/`、`archive/`（除非显式 `--archive`）以及 `.claude`/`.codex`/`.mcp.json`
- `migrate-layout` 只迁移带 `e2e/lib/e2e-fixture.js` 标志的 QA 测试目录，不碰被测工程自己的 `tests/`
- 所有删除/迁移命令默认 dry-run，必须加 `--yes` 才执行

## 五、命令速查

```bash
# 新一轮（自动归档上一轮）
qa_agent.py collect-context --repo . --module order --run-type regression

# 手动归档当前轮（保留最近 5 个）
qa_agent.py archive-run --repo . --keep 5

# 清理缓存与运行时（先预览，再执行）
qa_agent.py clean --repo . --tmp --cache --runtime
qa_agent.py clean --repo . --tmp --cache --runtime --yes

# 迁移旧布局
qa_agent.py migrate-layout --repo .
qa_agent.py migrate-layout --repo . --yes
```

相关配置：

```yaml
paths:
  testsRoot: ".qa-agent/tests"
  autoArchive: true      # 新一轮自动归档已完成轮
  archiveKeep: 10        # archive/ 最多保留多少个 zip（0=只留最新，负数=不清理）
```
