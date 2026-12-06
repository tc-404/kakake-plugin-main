# `index.json` 字段规范（v1）

本文件是咔咔珂插件商店数据源 `index.json` 的**权威格式说明**。后端会解析本结构，JSON 语法错误会导致整个「资源」页加载失败，改动前请仔细对照。

> 设计原则：**只保留必要字段**。凡是能由后端默认、或能通过 GitHub API 实时获取的信息（头像、星数、更新时间、分类等），都不写进 `index.json`，减少手填与出错。

> 建议每次改完 `index.json` 后，用任意 JSON 校验工具（如在线 JSONLint）确认语法合法。

---

## 目录

- [顶层结构](#顶层结构)
- [顶层字段](#顶层字段)
- [plugin 对象](#plugin-对象)
- [type 取值](#type-取值)
- [如何计算 sha256](#如何计算-sha256)
- [自动获取的信息（无需手填）](#自动获取的信息无需手填)
- [完整示例](#完整示例)
- [与咔咔珂后端字段的对应关系](#与咔咔珂后端字段的对应关系)
- [编辑注意事项](#编辑注意事项)

---

## 顶层结构

```json
{
  "format": "kakake-plugins-v1",
  "store_name": "咔咔珂插件商店",
  "notice": "……",
  "plugins": [ /* plugin 对象数组 */ ]
}
```

> 不再有顶层 `categories` 字段：商店只有一个默认分类「咔咔插件」，由后端硬编码，不写进本文件。

---

## 顶层字段

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `format` | string | ✅ | 固定为 `"kakake-plugins-v1"`，用于校验格式版本。 |
| `store_name` | string | ➖ | 商店显示名，仅用于展示。 |
| `notice` | string | ➖ | **会展示给用户**的商店公告 / 免责声明，可为空。只写面向用户的内容，不要写"图标怎么取、星数怎么获取"这类内部机制说明。 |
| `plugins` | array | ✅ | 插件列表，见 [plugin 对象](#plugin-对象)。可为空 `[]`。 |

---

## plugin 对象

字段已精简到最少。**作者真正要提供的只有插件名（`title`）与 zip 文件**，其余由维护者填一两项、后端补默认值。

| 字段 | 类型 | 必填 | 谁填 | 说明 |
|------|------|------|------|------|
| `title` | string | ✅ | 作者 | 插件显示名。同一商店内不可重复。 |
| `plugin_id` | string | ➖(建议) | 维护者 | 插件包标识，**须等于插件 `plugin.json` 的 `name`**（如 `kakake-plugin-mkbot`）。咔咔珂用它匹配「已安装」状态并做版本比对（`title` 只是展示名，装好后的插件 id 是 `plugin.json` 的 name）。缺失则无法判断已安装/可更新。 |
| `download` | string | ✅ | 维护者 | 插件 zip 的**可直接访问**的下载直链。不强制托管到本仓库 Release，但必须保证长期可访问、下载到的是审核过的 zip。若链接固定不变但内容会更新（如 `latest` 直链），必须填 `sha256`，且每次内容变更都要重新计算。 |
| `type` | string | ➖ | 维护者 | 插件类型，**只能取一个固定值**：`野生` / `官方` / `微信` / `双生` / `扩展` / `Telegram` / `KOOK` / `其他`，见 [type 取值](#type-取值)。默认 `其他`；Issue 自动同步时按 `plugin_id` 前缀识别（见下表）。 |
| `min_kakake` | string | ✅ | 作者 | 要求的咔咔珂**最低版本**（如 `0.6.11`）。详情弹窗展示「最低版本要求」；低于要求时安装前会提示（默认仍允许安装）。Issue 投稿表单里必填，格式 `数字.数字`（2–4 段）。 |
| `version` | string | ➖ | 作者 | 版本号，建议语义化如 `1.0.0`。 |
| `name` | string | ➖ | 维护者 | 作者的 **GitHub 用户名（login）**。用于头像与作者名显示；从投稿 Issue/PR 提交者自动带入。 |
| `homepage` | string | ➖ | 作者 | 插件源码仓库地址（如 `https://github.com/用户/仓库`）。填了它，后端可**自动获取星数与更新时间**。 |
| `summary` | string | ➖ | 作者 / 插件包 | **预览介绍**，列表卡片展示。投稿表单选填，留空时自动采用插件包 `plugin.json`（或 `package.json`）的 `description`；更新表单留空则保留旧值。 |
| `description` | string | ➖ | 作者 | **详细介绍**，详情页展示，可含换行 `\n`。**只能由作者在投稿/更新表单里自己填**：投稿时不填就没有该字段；更新时不填则保留旧值。绝不从插件包自动提取。 |
| `tags` | string[] | ➖ | 作者 | 标签数组，如 `["娱乐","群管"]`。 |
| `sha256` | string | 条件必填 | 维护者 | 插件 zip 的 SHA-256 校验值（64 位十六进制，小写）。填了后端会在下载后校验完整性，不一致则拒绝安装。**当 `download` 是内容会变更的永久链（如 `latest` 直链）时必须填写，且每次 zip 内容变更都要重新计算。** 见 [如何计算 sha256](#如何计算-sha256)。 |
| `update_notes` | string | ➖ | 作者 | 本版本更新说明（可选）。 |
| `pinned` | boolean | ➖ | 维护者 | 置顶到商店顶部；**仅需置顶时才加**，默认不置顶。 |

> 相比早期版本已移除：`id`（改用 `title` 作唯一标识）、顶层 `categories`、`author`（改用 `name`）、`resource_type`（改为固定取值的 `type`）、`sort_order`、`allow_*`、`download_block_reason`、`created_at`、`updated_at`、`links.cover`、`links` 外壳。

---

## type 取值

`type` 表示插件面向的载体/形态，**有且只有一个值**，从下面八个里选：

| 值 | 含义 |
|----|------|
| `野生` | OneBot / NapCat 等社区（非官方）插件，最常见 |
| `官方` | QQ 开放平台官方机器人插件 |
| `微信` | 微信 AI×BOT 相关插件 |
| `双生` | `sssx-plugin-` 系列：一份代码同时支持 OneBot 野生协议与 QQ 官方机器人，数据按账号隔离 |
| `扩展` | `kz-plugin-` 系列：不绑聊天连接、不收消息，为其他插件或后台提供能力（音乐网关、机型修改、定时任务等） |
| `Telegram` | Telegram Bot API 协议机器人插件 |
| `KOOK` | KOOK 平台机器人插件 |
| `其他` | 不属于以上七类的插件 |

不清楚时填 `其他`。前端应把它作为一个类型标签单独展示（单选，不叠加）。

**Issue 自动同步时按 `plugin_id` 前缀自动识别**，映射如下（现有插件 25/25 符合，无例外）：

| 前缀 | 识别为 | 前缀 | 识别为 |
|------|--------|------|--------|
| `GF-` | 官方 | `kz-` | 扩展 |
| `WX-` | 微信 | `kakake-` | 野生 |
| `TG-` | Telegram | 其他前缀 | 其他 |
| `sssx-` | 双生 | | |
| `ss-` | KOOK | | |

更新时保留维护者手动设定的类型；仅当原值是 `其他` 且本次识别出具体类型时才修正。识别结果会写进自动 PR 描述供核对。

---

## 如何计算 sha256

`sha256` 是插件 zip 文件的指纹，用于校验下载内容未被篡改或损坏。**由维护者确认下载 zip 后计算并填入**（64 位十六进制，小写）：

- **Windows PowerShell**：`(Get-FileHash 插件.zip -Algorithm SHA256).Hash.ToLower()`
- **Windows CMD**：`certutil -hashfile 插件.zip SHA256`
- **Linux / macOS**：`sha256sum 插件.zip`

更新插件换新 zip 时，`sha256` 也要跟着换成新文件的值——**尤其是 `download` 为永久链、链接本身不变而内容会更新的情况（如 `releases/latest/download/xxx.zip`），必须在每次内容变更后重新计算并填写**，否则后端校验会拒绝安装。留空则后端不做完整性校验（仍可正常下载安装）。

---

## 自动获取的信息（无需手填）

以下内容**不写进 `index.json`**，由咔咔珂后端在读取时补上或实时向 GitHub 查询：

| 信息 | 来源 | 说明 |
|------|------|------|
| 插件图标 / 头像 | `https://github.com/{name}.png` | 用 `name` 拼出，`name` 为空则用内置默认图标。 |
| 作者显示名 | `name` | 直接显示 GitHub 用户名。 |
| **仓库星数** | `GET https://api.github.com/repos/{owner}/{repo}` 的 `stargazers_count` | 从 `homepage` 解析出 `owner/repo` 后查询；`homepage` 非 GitHub 仓库则无星数。 |
| **更新时间** | `homepage` 仓库的 `pushed_at`；若 zip 托管在本商店仓库 Release，则取其 `published_at` | 插件更新后自动反映，不要求必须建本仓库 Release。 |
| 分类 | 后端硬编码「咔咔插件」 | 单分类，不写进本文件。 |
| 排序 / 是否允许下载等 | 后端默认值 | 排序 0、默认允许列表/详情/下载。 |

> ⚠️ **调用频率与缓存**：GitHub API 匿名限 60 次/小时、带 Token 5000 次/小时。给每个插件实时查星数/时间，列表一多就可能触顶。后端应**带缓存**（沿用现有约 60s 列表缓存，或单独缓存星数几分钟到几小时），必要时带 Token。头像用 `github.com/{name}.png` 直链不算 API 调用、不受限。境内访问 `api.github.com` 可能不稳，需要时加代理/镜像兜底。

---

## 完整示例

```json
{
  "format": "kakake-plugins-v1",
  "store_name": "咔咔珂插件商店",
  "notice": "本商店插件均由社区投稿、经维护者审核后收录。第三方插件请自行甄别安全性。",
  "plugins": [
    {
      "title": "MKbot",
      "version": "2.3.9.alpha.2",
      "plugin_id": "kakake-plugin-mkbot",
      "name": "tc-404",
      "type": "野生",
      "min_kakake": "0.5.0",
      "homepage": "https://github.com/tc-404/kakake-plugin-mkbot",
      "summary": "综合娱乐和群管插件",
      "description": "MKbot —— 综合娱乐与群管功能插件。",
      "tags": ["娱乐", "群管"],
      "download": "https://github.com/tc-404/kakake-plugin-main/releases/download/111/kakake-plugin-mkbot-2.3.9.alpha.2.zip",
      "sha256": "a39821db9d1362cda5a295065230993911366c13cd80c4269c60763925a98226"
    }
  ]
}
```

最小可用条目其实只需要：

```json
{ "title": "某插件", "download": "https://github.com/tc-404/kakake-plugin-main/releases/download/xxx/plugin.zip" }
```

---

## 与咔咔珂后端字段的对应关系

后端从旧的服务器接口切换到 GitHub 时的处理（`src/plugin/plugin-store.service.ts`）：

| 本 `index.json` | 后端处理 | 备注 |
|------------------|----------|------|
| `plugins[]` | 列表资源 | 扁平数组；`pinned: true` 的拆进置顶组 |
| `title` | 唯一标识 + 标题 | 不再有数字 `id`；用 `title`（或其规范化值）作为安装/去重的 key |
| `plugin_id` | 已安装匹配 + 版本比对 | 与本地 `PluginItem.id`（=插件 `plugin.json` 的 name）比对，判断「已安装 / 可更新」 |
| `type` | 类型标签 | 单值，取 `野生/官方/微信/双生/扩展/Telegram/KOOK/其他`，缺省 `其他` |
| `min_kakake` | 最低版本要求 | 详情展示；低于当前 kakake 版本时提示（默认仍允许安装） |
| `version` / `summary` / `description` / `tags` / `update_notes` | 同名字段 | 直接映射；`summary` 是预览介绍（列表卡片），`description` 是详细介绍（详情页），两者独立 |
| `download` | `links.download` | 平铺字段，读取时包成 `links.download` 或直接用 |
| `sha256` | 下载后完整性校验 | 下载 zip 后算 SHA-256 比对，不一致拒绝安装；留空跳过 |
| `name` | 头像 + 作者名 | 头像 = `https://github.com/{name}.png`；作者名 = `name`（为空用默认） |
| `homepage` | 星数 + 更新时间来源 | 解析 `owner/repo` → 调 API 取 `stargazers_count` 与时间 |
| 分类 / 缺失的旧字段 | 后端默认值 | 分类固定「咔咔插件」；`sort_order=0`、`allow_*=1`、统计计数=0 |

后端改造要点：

1. `PLUGIN_STORE_BASE` → 本仓库 `index.json` 的 raw 直链。
2. `fetchList` 改为解析 `kakake-plugins-v1`：读 `plugins[]`、按 `pinned` 拆置顶、对缺失字段套默认值、把 `download` 归一到 `links.download`、以 `title` 作为资源 key。
3. 图标：不再有 `cover`；`name` 非空时封面/图标 URL = `https://github.com/{name}.png`。
4. 星数 / 更新时间：从 `homepage` 解析 `owner/repo`，调 `GET /repos/{owner}/{repo}` 取 `stargazers_count`、`pushed_at`；或对本商店仓库 Release 取 `published_at`。**务必加缓存**。
5. `type`：作为类型标签透传到前端；分类硬编码「咔咔插件」。
6. 下载沿用现有 `downloadToTemp`，URL 来源变为 `index.json` 的 `download` 直链（本仓库 Release 或其他可访问直链）。
7. **完整性校验**：`sha256` 非空时，下载完对 zip 算 SHA-256 与之比对，不一致抛错、拒绝导入；为空则跳过。
8. 评论接口 GitHub 无对应，先移除评论 UI 或后续接 Discussions。

---

## 编辑注意事项

- **JSON 严格语法**：字符串用双引号；对象/数组最后一项后**不能有多余逗号**；换行在字符串里写 `\n`。
- **`title` 唯一**：同一商店内插件名不可重复（它现在是唯一标识）。
- **`type` 只能取** `野生/官方/微信/双生/扩展/Telegram/KOOK/其他` 之一。
- **`min_kakake` 必填**，填插件能跑起来的最低咔咔珂版本，如 `0.6.11`。
- **`download` 要确保长期可访问**，且下载到的必须是审核过的 zip；不强制本仓库 Release。
- **`sha256` 与内容绑定**：链接内容一变（包括永久链指向的最新版本变更），就必须重新计算并更新，否则用户会装不上。
- **改完必校验**：贴到 JSON 校验器确认合法，避免整页崩溃。
