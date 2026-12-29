#!/usr/bin/env python3
"""根据 index.json 生成 README.md 的「插件作者共享榜」区块与柱形图 SVG。

规则：
1. 作者统一按 GitHub 账号名归属与展示：优先取条目的 name；若 name 不是合法
   GitHub 用户名（例如中文显示名），则回退到 homepage 仓库的 GitHub owner。
   name 为 `*` 的条目视为未署名投稿，单独归入「匿名」一栏，头像为纯白。
2. 不按插件数量排序，严格按作者在 index.json 中首次出现的顺序展示。
3. 柱形高度表示该账号分享的插件数量，柱底显示头像与账号名；区块下方
   按同一顺序列出每位作者分享的插件。
"""

import base64
import html
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
INDEX_PATH = REPO_ROOT / "index.json"
README_PATH = REPO_ROOT / "README.md"
ASSETS_DIR = REPO_ROOT / ".github" / "assets"
CHART_PATH = ASSETS_DIR / "contributors-chart.svg"
START_MARKER = "<!-- CONTRIBUTORS:START -->"
END_MARKER = "<!-- CONTRIBUTORS:END -->"

# name 字段为空视为无效条目，不进共享榜。
PLACEHOLDER_NAMES = {""}
# name 为 * 表示未署名投稿，统一归入「匿名」一栏，头像为纯白。
ANONYMOUS_NAMES = {"*"}
ANONYMOUS_LABEL = "匿名"
# 合法的 GitHub 用户名（字母/数字/连字符）。
GITHUB_LOGIN_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
GITHUB_REPO_RE = re.compile(r"^https?://(?:www\.)?github\.com/([^/]+)/([^/#?]+)", re.I)
BAR_COLORS = [
    "#3b82f6", "#22c55e", "#f59e0b", "#8b5cf6",
    "#ec4899", "#06b6d4", "#f97316", "#84cc16",
]


def md_escape(text: str) -> str:
    """转义 Markdown 表格/文本里的竖线。"""
    return (text or "").replace("|", "\\|").strip()


def resolve_account(plugin: dict) -> str:
    """解析插件条目对应的 GitHub 账号名；返回空串表示跳过。"""
    raw_name = (plugin.get("name") or "").strip()
    if raw_name in ANONYMOUS_NAMES:
        return ANONYMOUS_LABEL
    if raw_name in PLACEHOLDER_NAMES:
        return ""
    homepage = (plugin.get("homepage") or "").strip()
    match = GITHUB_REPO_RE.match(homepage)
    owner = match.group(1) if match else ""
    valid_name = raw_name if GITHUB_LOGIN_RE.fullmatch(raw_name) else ""
    if valid_name:
        # 同名（忽略大小写）以仓库 URL 里的写法为准，统一账号名大小写。
        if owner and owner.casefold() == valid_name.casefold():
            return owner
        return valid_name
    # 不是合法 GitHub 用户名（如中文显示名）：用源码仓库 owner 作为 GitHub 账号。
    if owner and GITHUB_LOGIN_RE.fullmatch(owner):
        return owner
    return raw_name


def collect_authors(data: dict) -> list[dict]:
    """按 index.json 中首次出现顺序收集作者及其插件，不排序。"""
    authors: dict[str, dict] = {}
    for plugin in data.get("plugins") or []:
        account = resolve_account(plugin)
        if not account:
            continue
        key = account.casefold()
        group = authors.get(key)
        if group is None:
            group = {"account": account, "plugins": []}
            authors[key] = group
        group["plugins"].append((plugin.get("title") or "").strip())
    return list(authors.values())


def fetch_avatar(login: str) -> tuple[str, str] | None:
    """下载 GitHub 头像并转成 data URI；失败返回 None（图表里退化为首字母占位）。"""
    url = f"https://github.com/{urllib.parse.quote(login, safe='')}.png?size=96"
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "kakake-plugin-store"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = resp.read()
            if not data:
                continue
            mime = "image/jpeg" if data[:2] == b"\xff\xd8" else "image/png"
            encoded = base64.b64encode(data).decode("ascii")
            return f"data:{mime};base64,{encoded}", "ok"
        except Exception:
            continue
    return None


def build_svg(authors: list[dict]) -> str:
    count = len(authors)
    max_count = max((len(a["plugins"]) for a in authors), default=1) or 1
    slot = 136
    side = 64
    width = max(680, count * slot + side * 2)
    height = 436
    baseline = 300
    max_bar_height = 208
    bar_width = 58
    left = (width - count * slot) / 2

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="插件作者共享榜">',
        "<title>插件作者共享榜：柱形高度表示分享的插件数量</title>",
        '<rect x="0.5" y="0.5" width="%.1f" height="%.1f" rx="12" fill="#ffffff" '
        'stroke="#d0d7de"/>' % (width - 1, height - 1),
        '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#d0d7de" stroke-width="1.5"/>'
        % (side - 14, baseline, width - side + 14, baseline),
        '<defs>',
    ]
    for index, _ in enumerate(authors):
        cx = left + slot * index + slot / 2
        cy = baseline + 52
        parts.append(
            f'<clipPath id="avatar-clip-{index}"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="27"/></clipPath>'
        )
    parts.append("</defs>")

    for index, author in enumerate(authors):
        account = author["account"]
        plugin_count = len(author["plugins"])
        cx = left + slot * index + slot / 2
        bar_height = max(4.0, plugin_count / max_count * max_bar_height)
        x = cx - bar_width / 2
        y = baseline - bar_height
        color = BAR_COLORS[index % len(BAR_COLORS)]
        # 仅顶部圆角的柱子。
        parts.append(
            f'<path d="M {x:.1f} {baseline} V {y + 6:.1f} '
            f'Q {x:.1f} {y:.1f} {x + 6:.1f} {y:.1f} '
            f'H {x + bar_width - 6:.1f} Q {x + bar_width:.1f} {y:.1f} '
            f'{x + bar_width:.1f} {y + 6:.1f} V {baseline} Z" fill="{color}"/>'
        )
        # 柱顶插件数量。
        parts.append(
            f'<text x="{cx:.1f}" y="{y - 10:.1f}" text-anchor="middle" '
            f'font-family="Helvetica, Arial, sans-serif" font-size="18" '
            f'font-weight="700" fill="#1f2328">{plugin_count}</text>'
        )
        # 底部头像。匿名作者不拉取 GitHub 头像，直接画纯白圆、不画首字母。
        cy = baseline + 52
        is_anonymous = account == ANONYMOUS_LABEL
        avatar = None if is_anonymous else fetch_avatar(account)
        parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="28" '
            f'fill="{"#ffffff" if is_anonymous else "#eaeef2"}" '
            f'stroke="#d0d7de" stroke-width="1.5"/>'
        )
        if avatar:
            data_uri, _ = avatar
            parts.append(
                f'<image x="{cx - 28:.1f}" y="{cy - 28:.1f}" width="56" height="56" '
                f'href="{data_uri}" clip-path="url(#avatar-clip-{index})" '
                f'preserveAspectRatio="xMidYMid slice"/>'
            )
        elif not is_anonymous:
            initial = html.escape(account[:1].upper() or "?")
            parts.append(
                f'<text x="{cx:.1f}" y="{cy + 6:.1f}" text-anchor="middle" '
                f'font-family="Helvetica, Arial, sans-serif" font-size="20" '
                f'font-weight="700" fill="#57606a">{initial}</text>'
            )
        font_size = 13 if len(account) <= 13 else 11
        parts.append(
            f'<text x="{cx:.1f}" y="{cy + 46:.1f}" text-anchor="middle" '
            f'font-family="Helvetica, Arial, sans-serif" font-size="{font_size}" '
            f'font-weight="600" fill="#1f2328">{html.escape(account)}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def build_readme_block(authors: list[dict]) -> str:
    total = sum(len(author["plugins"]) for author in authors)
    lines = [
        START_MARKER,
        "<!-- 本区块由 GitHub Actions 根据 index.json 自动生成，请勿手动编辑 -->",
        "## 插件作者共享榜",
        "",
        f"共 {len(authors)} 位插件作者分享的 {total} 个插件；作者统一按 GitHub 账号归并，"
        "未署名（`name` 为 `*`）的插件统一归入「匿名」（头像为纯白），"
        "按 `index.json` 收录顺序展示（柱形高度为分享的插件数量）：",
        "",
        "![插件作者共享榜](./.github/assets/contributors-chart.svg)",
        "",
    ]
    for author in authors:
        account = author["account"]
        titles = "、".join(md_escape(title) for title in author["plugins"])
        if GITHUB_LOGIN_RE.fullmatch(account):
            quoted = urllib.parse.quote(account, safe="")
            label = f"**[@{md_escape(account)}](https://github.com/{quoted})**"
        else:
            label = f"**{md_escape(account)}**"
        lines.append(f"- {label}（{len(author['plugins'])} 个插件）：{titles}")
    lines += ["", END_MARKER]
    return "\n".join(lines)


def main() -> None:
    data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    authors = collect_authors(data)

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    svg = build_svg(authors)
    if not CHART_PATH.exists() or CHART_PATH.read_text(encoding="utf-8") != svg:
        CHART_PATH.write_text(svg, encoding="utf-8")
        print("已更新 .github/assets/contributors-chart.svg")

    text = README_PATH.read_text(encoding="utf-8")
    if START_MARKER not in text or END_MARKER not in text:
        sys.exit("ERROR: README.md 缺少 CONTRIBUTORS 标记，无法自动更新共享榜")
    start = text.index(START_MARKER)
    end = text.index(END_MARKER) + len(END_MARKER)
    block = build_readme_block(authors)
    new_text = text[:start] + block + text[end:]
    if new_text == text:
        print("README.md 共享榜无变化")
    else:
        README_PATH.write_text(new_text, encoding="utf-8")
        print("已更新 README.md 插件作者共享榜")


if __name__ == "__main__":
    main()
