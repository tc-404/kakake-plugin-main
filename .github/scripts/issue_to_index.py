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


def read_plugin_id(zip_path: Path) -> str:
    """从 zip 内 plugin.json 的 name（或 id）字段读取插件标识。"""
    with zipfile.ZipFile(zip_path) as archive:
        candidates = [
            name for name in archive.namelist()
            if name.endswith("plugin.json") and not name.endswith("/")
        ]
        candidates.sort(key=lambda name: name.count("/"))
        for name in candidates:
            try:
                data = json.loads(archive.read(name))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            plugin_id = data.get("name") or data.get("id")
            if plugin_id:
                return str(plugin_id)
    return ""


def cmd_prepare(args: argparse.Namespace) -> None:
    body = Path(args.body).read_text(encoding="utf-8")
    fields = parse_issue_body(body)

    title = field(fields, "插件名")
    is_update = bool(field(fields, "当前版本")) or args.mode == "update"
    version = field(fields, "新版本") if is_update else field(fields, "版本")
    notes = field(fields, "更新说明") if is_update else ""
    summary = field(fields, "一句话简介", "简介")
    description = field(fields, "详细说明")
    homepage = field(fields, "源码仓库")
    tags_raw = field(fields, "标签")
    tags = [
        tag.strip() for tag in re.split(r"[,，]", tags_raw) if tag.strip()
    ] if tags_raw else []

    if not title:
        sys.exit("ERROR: Issue 中未解析到插件名")
    if not version:
        sys.exit("ERROR: Issue 中未解析到版本号")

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

    plugin_id = read_plugin_id(zip_path)
    if not plugin_id:
        sys.exit("ERROR: zip 内的 plugin.json 未找到 name / id 字段")

    meta = {
        "title": title,
        "version": version,
        "plugin_id": plugin_id,
        "name": args.author,
        "summary": summary,
        "description": description,
        "tags": tags,
        "homepage": homepage,
        "update_notes": notes,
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
        "type": "其他",
    }
    for key in (
        "min_kakake", "homepage", "summary", "description",
        "tags", "update_notes",
    ):
        if meta.get(key):
            entry[key] = meta[key]
    entry["download"] = args.download
    entry["sha256"] = meta["sha256"]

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
                merged = dict(existing)
                merged.update(entry)
                # type / min_kakake 由维护者先前核定，更新时保留
                merged["type"] = existing.get("type", "其他")
                if existing.get("min_kakake"):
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
