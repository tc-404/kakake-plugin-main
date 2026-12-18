#!/usr/bin/env python3
"""把审核通过的 Issue 表单内容同步进 index.json。

子命令：
  prepare  解析 Issue body、下载 zip、读 plugin.json、算 sha256，输出 meta.json
  apply    读取 meta.json + Release 直链，追加或更新 index.json 条目

本地调试可用环境变量 INDEX_FILE 指向 index.json 的副本，避免改动线上文件。
"""

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

INDEX_PATH = Path(
    os.environ.get(
        "INDEX_FILE",
        Path(__file__).resolve().parents[2] / "index.json",
    )
)


def parse_issue_body(body: str) -> dict:
    """解析 YAML Issue Form 提交后生成的 Markdown 正文。

    Issue Form 的每个字段会渲染成 `### 字段名（必填）` + 值的结构。
    """
    fields = {}
    current = None
    buf = []
    for line in body.splitlines():
        if line.startswith("### "):
            if current:
                fields[current] = "\n".join(buf).strip()
            current = line[4:].strip()
            buf = []
        elif current is not None:
            buf.append(line)
    if current:
        fields[current] = "\n".join(buf).strip()
    return {
        k: ("" if v in ("", "_No response_") else v)
        for k, v in fields.items()
    }


def field(fields: dict, *prefixes: str) -> str:
    """按字段名的前缀取值，容忍「（必填）」「（选填）」后缀。"""
    for prefix in prefixes:
        for key, value in fields.items():
            if key == prefix or key.startswith(prefix):
                return value
    return ""


def find_zip_url(body: str) -> str:
    """从 Issue body 里找 zip 附件直链。"""
    match = re.search(r"\[[^\]]*\.zip\]\((https?://[^)]+)\)", body, re.I)
    if match:
        return match.group(1)
    match = re.search(r"https?://[^\s)]+\.zip", body, re.I)
    return match.group(0) if match else ""


def find_download_url(fields: dict, body: str) -> str:
    """优先用表单里的「zip 下载链接」（大文件通道），否则回退到附件链接。

    外链可能不带 .zip 后缀（对象存储签名 URL 等），所以直接读字段全文，
    再从中抽出第一个 URL；附件链接沿用原来的 .zip 匹配规则。
    """
    # 字段标签是「插件 zip · 方式二：下载链接（二选一）」，用包含匹配而非前缀。
    explicit = ""
    for key, value in fields.items():
        if "下载链接" in key:
            explicit = value
            break
    if explicit:
        match = re.search(r"\[[^\]]*\]\((https?://[^)]+)\)", explicit)
        if match:
            return match.group(1)
        match = re.search(r"https?://[^\s)]+", explicit)
        if match:
            return match.group(0)
    return find_zip_url(body)


def parse_github_repo(url: str) -> tuple[str, str] | None:
    """从 GitHub 链接解析出 (owner, repo)，统一小写；非 GitHub 链接返回 None。"""
    try:
        parsed = urllib.parse.urlparse((url or "").strip())
    except ValueError:
        return None
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    parts = [part for part in parsed.path.split("/") if part]
    if host == "github.com" and len(parts) >= 2:
        owner, repo = parts[0], parts[1]
    elif host == "raw.githubusercontent.com" and len(parts) >= 2:
        owner, repo = parts[0], parts[1]
    else:
        return None
    if repo.lower().endswith(".git"):
        repo = repo[:-4]
    if not owner or not repo:
        return None
    return owner.lower(), repo.lower()


def is_direct_asset_url(url: str) -> bool:
    """是否为可直接下载 zip 的 GitHub 直链（Release 资产或 raw 文件）。

    /blob/、/tree/ 这类网页地址不算，避免把下载不了的页面链写进 index.json。
    """
    try:
        parsed = urllib.parse.urlparse((url or "").strip())
    except ValueError:
        return False
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    parts = [part for part in parsed.path.split("/") if part]
    if host == "github.com":
        return len(parts) >= 5 and parts[2] == "releases" and parts[3] == "download"
    if host == "raw.githubusercontent.com":
        return len(parts) >= 4
    return False


def should_use_source_url(homepage: str, source_url: str) -> bool:
    """是否可直接采用投稿者填写的下载链接。

    两个条件缺一不可：
    1. 存在源码仓库地址（含更新时沿用 index.json 里已有的 homepage）；
    2. 投稿填写的下载链接是该仓库下的 GitHub 直链。
    """
    if not (homepage or "").strip() or not (source_url or "").strip():
        return False
    if not is_direct_asset_url(source_url):
        return False
    home_repo = parse_github_repo(homepage)
    source_repo = parse_github_repo(source_url)
    return bool(home_repo and source_repo and home_repo == source_repo)


def find_existing_entry(title: str, plugin_id: str) -> dict | None:
    """在 index.json 里找已收录的对应插件条目（找不到返回 None）。

    更新判定与 homepage 继承都基于它：优先按 plugin_id 匹配；没有匹配时
    再按 title 匹配，但要求原条目没有 plugin_id 或 plugin_id 与本次一致，
    避免「新投稿误用了已有标题」被当成更新而覆盖旧插件。
    """
    try:
        data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    plugins = data.get("plugins") or []
    if plugin_id:
        for item in plugins:
            if item.get("plugin_id") == plugin_id:
                return item
    for item in plugins:
        if item.get("title") == title and (
            not item.get("plugin_id") or item.get("plugin_id") == plugin_id
        ):
            return item
    return None


def download(url: str, dest: Path, token: str = "") -> None:
    request = urllib.request.Request(url)
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=180) as response:
        with dest.open("wb") as out:
            while chunk := response.read(1 << 20):
                out.write(chunk)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def read_plugin_meta(zip_path: Path) -> tuple[str, str]:
    """从 zip 内 plugin.json（或 package.json）读插件标识与自带简介。

    返回 (plugin_id, plugin_description)。
    - plugin_id 取 name / id，只用于标识与类型识别；
    - plugin_description 取 description，只用于「新投稿」的预览介绍兜底。
      详细介绍（description 字段）绝不从插件包自动提取，只能作者自己填。
    """
    with zipfile.ZipFile(zip_path) as archive:
        candidates = [
            name for name in archive.namelist()
            if name.endswith(("plugin.json", "package.json"))
            and not name.endswith("/")
        ]
        # 同层级下 plugin.json 优先于 package.json；层级浅的优先。
        candidates.sort(
            key=lambda name: (
                name.count("/"),
                0 if name.endswith("plugin.json") else 1,
            )
        )
        plugin_id = ""
        plugin_description = ""
        for name in candidates:
            try:
                data = json.loads(archive.read(name))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if not plugin_id:
                candidate_id = data.get("name") or data.get("id")
                if candidate_id:
                    plugin_id = str(candidate_id)
            if not plugin_description:
                desc = data.get("description")
                if isinstance(desc, str) and desc.strip():
                    plugin_description = desc.strip()
            if plugin_id and plugin_description:
                break
        return plugin_id, plugin_description


def detect_type(plugin_id: str) -> str:
    """按 plugin_id 前缀推断插件类型。

    index.json 现有 25 条完全符合此映射，无例外。前缀取自第一个 `-` 之前，
    大小写不敏感。识别不了返回「其他」，仍由维护者在 PR 里最终核对。
    """
    prefix = plugin_id.split("-", 1)[0].upper()
    return {
        "GF": "官方",
        "WX": "微信",
        "TG": "Telegram",
        "SS": "KOOK",
        "SSSX": "双生",
        "KZ": "扩展",
        "KAKAKE": "野生",
    }.get(prefix, "其他")


def cmd_prepare(args: argparse.Namespace) -> None:
    body = Path(args.body).read_text(encoding="utf-8")
    fields = parse_issue_body(body)

    title = field(fields, "插件名")
    version_submit = field(fields, "版本")
    version_update = field(fields, "新版本")
    # 预览介绍（列表卡片）与详细介绍（详情弹窗）是两个独立字段。
    # 括号里保留旧标签名，兼容历史 Issue 与尚未改版的缓存表单。
    summary = field(fields, "预览介绍", "一句话简介", "简介")
    description = field(fields, "详细介绍", "详细说明")
    homepage = field(fields, "源码仓库")
    min_kakake = field(fields, "最低咔咔珂版本", "最低版本", "min_kakake")
    tags_raw = field(fields, "标签")
    tags = [
        tag.strip() for tag in re.split(r"[,，]", tags_raw) if tag.strip()
    ] if tags_raw else []

    if not title:
        sys.exit("ERROR: Issue 中未解析到插件名")
    if not (version_submit or version_update):
        sys.exit("ERROR: Issue 中未解析到版本号")
    if not min_kakake:
        sys.exit("ERROR: Issue 中未解析到「最低咔咔珂版本」，这是必填项（如 0.6.11）")
    if not re.fullmatch(r"\d+(?:\.\d+){1,3}", min_kakake):
        sys.exit(f"ERROR: 最低咔咔珂版本格式不对: {min_kakake}，应形如 0.6.11")

    # 记录 Issue 里作者给的来源链接，作为 Release 直链拿不到时的兜底。
    source_url = find_download_url(fields, body)

    zip_path = Path(args.zip) if args.zip else Path("submitted-plugin.zip")
    if args.zip:
        if not zip_path.is_file():
            sys.exit(f"ERROR: 本地 zip 不存在: {zip_path}")
    else:
        url = find_download_url(fields, body)
        if not url:
            sys.exit(
                "ERROR: Issue 中未找到 zip 附件链接，且未填写「zip 下载链接」。"
                "附件单文件上限 25MB，超过请改用下载链接。"
            )
        download(url, zip_path, args.token)

    plugin_id, plugin_description = read_plugin_meta(zip_path)
    if not plugin_id:
        sys.exit("ERROR: zip 内的 plugin.json 未找到 name / id 字段")

    # 更新判定不依赖表单字段：zip 的 plugin_id / 标题已存在于 index.json 即视为更新
    # （旧投稿表单里的「当前版本」已删除；args.mode 保留给显式调用）。
    existing = find_existing_entry(title, plugin_id)
    # 兼容改版前旧表单里还带「当前版本」字段的历史 Issue。
    is_update = (
        args.mode == "update"
        or existing is not None
        or bool(field(fields, "当前版本"))
    )
    version = version_update if is_update else version_submit
    if not version:
        sys.exit(
            "ERROR: Issue 中未解析到新版本号（更新投稿请填「新版本」）"
            if is_update else "ERROR: Issue 中未解析到版本号"
        )
    notes = field(fields, "更新说明") if is_update else ""

    # 更新投稿的表单没有「源码仓库」字段：本次没填时沿用 index.json 里原条目
    # 已有的 homepage（新投稿没有原条目，只能靠本次表单填写）。
    if not homepage and is_update:
        homepage = (existing.get("homepage") or "").strip() if existing else ""
    # 直链复用规则：有源码仓库 + 填写的下载链接属于同一仓库的 GitHub 直链，
    # 才把投稿者链接和该链接实际文件的 sha256 写进 index.json；否则走本仓库
    # Release 直链（附件上传、其他网盘外链、跨仓库外链都走后者）。
    use_source_url = should_use_source_url(homepage, source_url)

    # 预览介绍选填：新投稿没填时，采用插件包 plugin.json / package.json 里的
    # description 作为兜底；更新投稿没填时保持空值，由 apply 阶段保留旧介绍。
    # 详细介绍只能作者自己填，绝不从插件包提取：新投稿没填就没有该字段，
    # 更新投稿没填就沿用 index.json 里的旧值。
    summary_from_plugin = False
    if not is_update and not summary and plugin_description:
        summary = plugin_description
        summary_from_plugin = True

    meta = {
        "title": title,
        "version": version,
        "plugin_id": plugin_id,
        "name": args.author,
        "summary": summary,
        "summary_from_plugin": summary_from_plugin,
        "description": description,
        "tags": tags,
        "homepage": homepage,
        "min_kakake": min_kakake,
        "update_notes": notes,
        "type": detect_type(plugin_id),
        "source_url": source_url,
        "use_source_url": use_source_url,
        "sha256": sha256_file(zip_path),
        "is_update": is_update,
        "zip_path": str(zip_path),
    }
    Path(args.out).write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "title": title, "version": version, "plugin_id": plugin_id,
        "is_update": is_update,
        "summary_from_plugin": summary_from_plugin,
        "use_source_url": use_source_url,
    }, ensure_ascii=False))


def compact_string_arrays(text: str) -> str:
    """把 json.dumps 展开的字符串数组压回单行，匹配 index.json 现有风格。

    只处理元素全是字符串的多行数组，不会碰 plugins 这种对象数组。
    """
    pattern = re.compile(
        r'\[\n((?:\s+"[^"\n]*",?\n)+)\s+\]',
        re.MULTILINE,
    )

    def collapse(match: re.Match) -> str:
        items = [
            line.strip().rstrip(",")
            for line in match.group(1).strip().splitlines()
        ]
        return "[" + ", ".join(items) + "]"

    return pattern.sub(collapse, text)


def write_conflict(detail: str) -> None:
    """把冲突详情落盘，供 workflow 在 Issue 留言里展示给维护者。"""
    path = Path(os.environ.get("CONFLICT_FILE", "conflict.json"))
    path.write_text(
        json.dumps({"detail": detail}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def cmd_apply(args: argparse.Namespace) -> None:
    meta = json.loads(Path(args.meta).read_text(encoding="utf-8"))
    data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    plugins = data["plugins"]

    entry = {
        "title": meta["title"],
        "version": meta["version"],
        "plugin_id": meta["plugin_id"],
        "name": meta["name"],
        "type": meta.get("type") or "其他",
    }
    # 只写有值的字段。介绍类字段是选填：
    # - 新投稿没填、插件包也没 description → 不写，前端不显示详细介绍；
    # - 更新投稿没填 → 不写，下面 merged.update(entry) 会保留旧介绍。
    # 注意 summary_from_plugin 只是内部标记，绝不写进 index.json。
    for key in (
        "min_kakake", "homepage", "summary", "description",
        "tags", "update_notes",
    ):
        if meta.get(key):
            entry[key] = meta[key]
    # 下载地址决策：
    # - 命中「有源码仓库 + 投稿链接是该仓库直链」时，index.json 直接用投稿者
    #   的链接，sha256 为按该链接实际下载到的文件的哈希（本仓库 Release 仅作备份）；
    # - 其余情况（上传附件、跨仓库/非 GitHub 外链、没有仓库地址）继续用本仓库
    #   Release 直链；Release 直链为空时才回退到 Issue 来源外链，两者都没有则中止。
    release_url = (args.download or "").strip()
    source_url = (meta.get("source_url") or "").strip()
    use_source_url = bool(meta.get("use_source_url")) and should_use_source_url(
        meta.get("homepage", ""), source_url
    )
    if use_source_url:
        download_url = source_url
    else:
        download_url = release_url or source_url
    if not download_url:
        write_conflict(
            "无法确定下载链接：Release 直链为空，且 Issue 里也没有来源外链。"
            "请检查 zip 是否成功上传到 Release，或手动补 download 后处理。"
        )
        sys.exit("ERROR: download 为空，已中止写入，未改动 index.json")
    entry["download"] = download_url
    entry["sha256"] = meta["sha256"]

    final_type = entry["type"]
    if meta["is_update"]:
        for index, existing in enumerate(plugins):
            if (
                existing.get("title") == meta["title"]
                or existing.get("plugin_id") == meta["plugin_id"]
            ):
                # 校验：只有 index.json 里记录的作者本人能提交更新。
                # 转交维护权须由维护者手动改 name，避免署名和下载地址被静默调包。
                owner = existing.get("name", "")
                if owner and owner != meta["name"]:
                    detail = (
                        f"插件「{meta['title']}」（plugin_id: {meta['plugin_id']}）"
                        f"当前归属 @{owner}，但本次 Issue 由 @{meta['name']} 发起。"
                        "只有原作者可提交更新；确需转交请由维护者手动修改 index.json 的 name。"
                    )
                    write_conflict(detail)
                    sys.exit("ERROR: " + detail)
                # 两个介绍字段都是选填：本次没填就不进 entry，
                # 因此这里沿用旧值；填了才覆盖。详细介绍不会被插件包内容顶掉。
                merged = dict(existing)
                merged.update(entry)
                # type: 维护者手动核定过的值优先保留；原来是「其他」但本次
                # 识别出具体类型则顺手修正（修掉早期写死「其他」的历史数据）。
                old_type = existing.get("type", "其他")
                new_type = entry.get("type", "其他")
                merged["type"] = (
                    new_type if old_type in ("", "其他") and new_type != "其他"
                    else old_type
                )
                final_type = merged["type"]
                # min_kakake 现在由表单必填提供，merged.update(entry) 已写入新值。
                # 老 Issue 没这个字段时保留原值，避免误删。
                if not merged.get("min_kakake") and existing.get("min_kakake"):
                    merged["min_kakake"] = existing["min_kakake"]
                plugins[index] = merged
                break
        else:
            detail = (
                f"更新失败，index.json 中未找到匹配条目："
                f"{meta['title']} / {meta['plugin_id']}"
            )
            write_conflict(detail)
            sys.exit("ERROR: " + detail)
    else:
        if any(item.get("title") == meta["title"] for item in plugins):
            detail = f"title「{meta['title']}」已存在，请改用更新投稿"
            write_conflict(detail)
            sys.exit("ERROR: " + detail)
        # 校验：title 不同但 plugin_id 相同，同样不能放行，否则 index.json
        # 会出现两条同 plugin_id 记录，前端「已安装/可更新」判断会被打乱。
        for item in plugins:
            if item.get("plugin_id") == meta["plugin_id"]:
                detail = (
                    f"plugin_id「{meta['plugin_id']}」已存在，现属于 "
                    f"@{item.get('name', '未知')} 的「{item.get('title', '未知')}」。"
                    "同一插件请改用更新投稿；若确为不同插件，请联系维护者调整 plugin_id。"
                )
                write_conflict(detail)
                sys.exit("ERROR: " + detail)
        plugins.append(entry)

    # 同步摘要落盘，供 workflow 在 PR 描述里高亮归属信息，逼合并前核对。
    summary = {
        "title": meta["title"],
        "plugin_id": meta["plugin_id"],
        "name": meta["name"],
        "is_update": meta["is_update"],
        "type": final_type,
    }
    Path(os.environ.get("SYNC_SUMMARY_FILE", "sync-summary.json")).write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    text = compact_string_arrays(
        json.dumps(data, ensure_ascii=False, indent=2)
    )
    INDEX_PATH.write_text(text + "\n", encoding="utf-8")
    print(f"OK: {'更新' if meta['is_update'] else '新增'} {meta['title']}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    prep = sub.add_parser("prepare", help="解析 Issue 并准备元数据")
    prep.add_argument("--body", required=True, help="Issue body 文件")
    prep.add_argument("--author", required=True, help="投稿者 GitHub 用户名")
    prep.add_argument("--out", required=True, help="输出 meta.json 路径")
    prep.add_argument("--zip", help="本地 zip 路径（调试用，跳过下载）")
    prep.add_argument("--token", default="", help="下载附件用的 GitHub token")
    prep.add_argument("--mode", choices=["submit", "update"], default="submit")
    prep.set_defaults(func=cmd_prepare)

    apply = sub.add_parser("apply", help="写入 index.json")
    apply.add_argument("--meta", required=True, help="prepare 输出的 meta.json")
    apply.add_argument("--download", required=True, help="Release zip 直链")
    apply.set_defaults(func=cmd_apply)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
