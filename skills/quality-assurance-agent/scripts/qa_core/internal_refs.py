"""内部标识扫描：归一化后比对，避免 CamelCase / 分隔符变体漏扫。

为什么不直接用 grep 一行字：

  * 把业务词写进公开的 workflow，blocklist 本身就成了泄漏源；
  * grep 只认一种分隔形式，同一标识的驼峰写法、下划线写法天然漏网。

所以这里把两件事拆开：

  * 词表不由仓库保管——由环境变量或 gitignored 文件注入；
  * 匹配前把每行归一化（小写 + 去掉空白与 - _ . 分隔符），于是同一标识的
    连字符写法、下划线写法、驼峰写法都落到同一个键上。

代价是极少数跨词边界的误报（相邻两词拼接后恰好等于某个词表项）。
这里接受误报：漏报意味着内部标识被发布出去，误报只多看一眼。

findings 只报「文件:行号:规则」，**不回显命中的词**——CI 日志同样是公开的。
"""

from __future__ import annotations

import datetime as dt
import os
import re
from pathlib import Path
from typing import Any, Iterable

# 参与扫描的文本后缀。二进制与图片不在其列。
SCAN_SUFFIXES = frozenset({
    ".py", ".md", ".json", ".yaml", ".yml", ".sh", ".ps1", ".cmd", ".bat",
    ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".html", ".txt", ".toml",
    ".xml", ".java", ".gradle", ".sql", ".cfg", ".ini", ".env",
})

# 生成物与依赖目录不扫：它们要么是副本，要么不由人维护。
SKIP_DIR_NAMES = frozenset({
    ".git", "node_modules", "target", "dist", "build", ".next", "coverage",
    "test-results", ".qa-agent", "__pycache__", ".venv", "venv",
    ".mypy_cache", ".pytest_cache", ".idea", ".vscode", ".tox",
})

_SEPARATORS = re.compile(r"[\s\-_.·]+")

# 默认跳过的相对路径前缀。docs/superpowers 是 gitignored 的 AI 协作产物，
# 可能合法包含内部词；旧 CI 用 `grep -v '^./docs/superpowers/'` 排除，
# 换成扫描器后必须保留同样的语义，否则只会在开发者本地误报。
DEFAULT_EXCLUDE_PREFIXES: tuple[tuple[str, ...], ...] = (("docs", "superpowers"),)

# 私有网段。用 IPv4 边界（前后不再是数字或点）避免把版本号/时间戳当成 IP。
_PRIVATE_IP = re.compile(
    r"(?<![\d.])("
    r"192\.168\.\d{1,3}\.\d{1,3}"
    r"|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
    r")(?![\d.])"
)


def squash(value: str) -> str:
    """小写，并去掉空白与 `- _ .` 分隔符，得到用于比对的归一化形态。"""
    return _SEPARATORS.sub("", value).lower()


def normalize_sentinels(items: Iterable[str]) -> list[str]:
    """归一化词表：丢空项、去重；ASCII 词短于 3 字符时丢弃（如 `ip` 会命中一切）。"""
    out: list[str] = []
    for item in items:
        key = squash(item)
        if not key:
            continue
        if key.isascii() and len(key) < 3:
            continue
        if key not in out:
            out.append(key)
    return out


def _split_terms(text: str) -> list[str]:
    return [part for part in re.split(r"[,\n\r]+", text) if part.strip()]


def load_sentinels(
    *,
    env_name: str | None = None,
    file: Path | None = None,
    env: dict[str, str] | None = None,
) -> list[str]:
    """从环境变量与词表文件读取哨兵词（逗号或换行分隔）；两处都空则返回空列表。

    调用方负责决定「词表为空」时的策略：CI 在 push 到主干时应当拒绝继续，
    本地排查时只跑通用规则即可。
    """
    environ = os.environ if env is None else env
    raw: list[str] = []
    if env_name:
        raw.extend(_split_terms(environ.get(env_name, "")))
    if file is not None:
        raw.extend(_split_terms(Path(file).read_text(encoding="utf-8", errors="replace")))
    return normalize_sentinels(raw)


def _has_excluded_prefix(relative: Path, prefixes: Iterable[tuple[str, ...]]) -> bool:
    parts = relative.parts
    return any(parts[: len(prefix)] == prefix for prefix in prefixes)


def iter_scan_files(
    paths: Iterable[Path],
    *,
    exclude: Iterable[Path] = (),
    exclude_prefixes: Iterable[tuple[str, ...]] = DEFAULT_EXCLUDE_PREFIXES,
) -> list[Path]:
    """展开待扫描文件：单文件直接收集，目录逐层遍历并剪掉依赖/生成物目录。

    用 os.walk 自上而下遍历，靠改写 dirnames 剪枝——rglob 会先走进
    `.git`、`node_modules` 再过滤，在大仓库上是纯浪费。

    路径不存在时抛 FileNotFoundError——门禁不能因为路径拼错而静默放行。
    """
    skipped = {Path(item).resolve() for item in exclude}
    prefixes = tuple(exclude_prefixes)
    files: list[Path] = []
    # 跨根去重：`check-internal-refs . ./skills` 这类重叠入参不能把同一文件算两次。
    visited: set[Path] = set()
    seen_files: set[Path] = set()

    for raw_root in paths:
        root = Path(raw_root)
        try:
            exists = root.exists()
        except OSError:
            exists = False
        if not exists:
            raise FileNotFoundError(f"扫描路径不存在: {root}")
        if root.is_file():
            try:
                resolved_root = root.resolve()
            except OSError:
                continue
            if root.suffix.lower() in SCAN_SUFFIXES and resolved_root not in skipped:
                if resolved_root in seen_files:
                    continue
                seen_files.add(resolved_root)
                files.append(root)
            continue

        base = root.resolve()
        for current, dirnames, filenames in os.walk(root):
            current_path = Path(current)
            try:
                resolved_dir = current_path.resolve()
            except OSError:
                dirnames[:] = []
                continue
            if resolved_dir in visited:
                # Windows junction 不会被 is_symlink 识别，os.walk 照样会跟进去；
                # 自指 junction 会无限递归，两个链接指向同一目录会重复扫描。
                # 按解析后的真实路径去重，环与重复都能在这里截断。
                dirnames[:] = []
                continue
            visited.add(resolved_dir)
            try:
                relative_dir = resolved_dir.relative_to(base)
            except ValueError:
                # 指向仓库外（例如指向外部目录的 junction）：整枝丢弃。
                dirnames[:] = []
                continue

            # 剪枝：改名 dirnames 即可让 os.walk 不再深入这些子目录。
            dirnames[:] = [
                name
                for name in sorted(dirnames)
                if name not in SKIP_DIR_NAMES
                and not _has_excluded_prefix(relative_dir / name, prefixes)
            ]

            for name in sorted(filenames):
                if Path(name).suffix.lower() not in SCAN_SUFFIXES:
                    continue
                if _has_excluded_prefix(relative_dir / name, prefixes):
                    continue
                child = current_path / name
                try:
                    resolved_file = child.resolve()
                except OSError:
                    continue
                if resolved_file in skipped or resolved_file in seen_files:
                    continue
                seen_files.add(resolved_file)
                files.append(child)

    return files


def _display_path(path: Path, repo_root: Path | None) -> str:
    if repo_root is None:
        return str(path)
    try:
        return str(path.resolve().relative_to(Path(repo_root).resolve()))
    except ValueError:
        return str(path)


def scan_paths(
    paths: Iterable[Path],
    sentinels: Iterable[str],
    *,
    repo_root: Path | None = None,
    exclude: Iterable[Path] = (),
    max_findings: int = 50,
    max_findings_per_file: int = 10,
) -> dict[str, Any]:
    """扫描内部标识，返回结构化结果。

    findings 只包含 file/line/rule，不包含命中文本——避免日志二次泄漏。
    命中数达上限即截断，并以 `truncated` 标记，防止一个文件刷爆日志。
    """
    keys = normalize_sentinels(sentinels)
    files = iter_scan_files(paths, exclude=exclude)
    findings: list[dict[str, Any]] = []
    truncated = False

    for path in files:
        if len(findings) >= max_findings:
            truncated = True
            break
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        per_file = 0
        for number, line in enumerate(text.splitlines(), start=1):
            rule = ""
            squashed = squash(line)
            if any(key in squashed for key in keys):
                rule = "sentinel"
            elif _PRIVATE_IP.search(line):
                rule = "private-ip"
            if not rule:
                continue
            findings.append(
                {"file": _display_path(path, repo_root), "line": number, "rule": rule}
            )
            per_file += 1
            if per_file >= max_findings_per_file or len(findings) >= max_findings:
                truncated = True
                break

    return {
        "version": "1.0",
        "generatedAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "status": "passed" if not findings else "failed",
        "sentinelsLoaded": len(keys),
        "filesScanned": len(files),
        "truncated": truncated,
        "findings": findings,
    }
