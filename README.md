# 咔咔珂插件商店（kakake-plugin-main）

这是 **咔咔珂（kakake）** 框架「资源 / 插件商店」页面的**数据源仓库**。

咔咔珂后端会读取本仓库根目录的 [`index.json`](./index.json)，把里面收录的插件展示在控制台的「资源」界面，用户点击即可一键安装。

> 本仓库只是一份**插件目录（清单）+ 文件托管**，不是插件运行框架本体。插件本体是每个 zip 包里的代码，由咔咔珂在用户本机加载运行。

---

## 目录

- [这个仓库是干什么的](#这个仓库是干什么的)
- [整体运作原理](#整体运作原理)
- [仓库结构](#仓库结构)
- [我是插件作者，怎么投稿](#我是插件作者怎么投稿)
- [我是维护者，怎么审核收录](#我是维护者怎么审核收录)
- [自动同步机制（维护者）](#自动同步机制维护者)
- [插件更新怎么办](#插件更新怎么办)
- [安全与免责](#安全与免责)
- [相关文档](#相关文档)

---

## 这个仓库是干什么的

| 角色 | 在这里做什么 |
|------|----------------|
| **插件作者** | 通过 Issue 或 Pull Request 投稿插件，等维护者审核收录 |
| **维护者（仓库主人）** | 审核投稿、确认 zip 下载直链、更新 `index.json` |
| **普通用户** | 什么都不用来这里做；直接在咔咔珂控制台的「资源」页浏览和安装即可 |

---

## 整体运作原理

```mermaid
sequenceDiagram
    autonumber
    actor Author as 插件作者
    participant Maintainer as 维护者
    participant Repo as 本仓库 (index.json + 可选 Release)
    participant Kakake as 咔咔珂控制台
    actor User as 普通用户

    Author->>Maintainer: Issue / PR 投稿（插件信息 + zip）
    Maintainer->>Maintainer: 审阅代码，确认安全无恶意
    Maintainer->>Repo: 确认 zip 直链可访问（可转存 Release）
    Maintainer->>Repo: 更新 index.json 并提交
    Kakake->>Repo: 定时 / 按需拉取 raw index.json
    Repo-->>Kakake: 返回插件目录
    User->>Kakake: 在「资源」页浏览并一键安装
    Kakake-->>User: 下载 zip 并导入插件（图标用作者 GitHub 头像）
```


1. **作者投稿** → 提交插件信息（名字、简介、下载 zip 等）。
2. **维护者审核** → 看代码、确认 zip 直链可访问且内容就是审核过的版本。
3. **写入 `index.json`** → 商店的「菜单」更新。
4. **咔咔珂读取** → 后端 `fetch` 本仓库 `index.json` 的原始直链。
5. **用户安装** → 控制台展示，点击下载 zip 并导入。

咔咔珂读取的原始直链形如：

```
https://raw.githubusercontent.com/tc-404/kakake-plugin-main/main/index.json
```

> ⚠️ 境内直连 `raw.githubusercontent.com` / `github.com` 可能不稳定，最终用户下载插件也许会失败。建议在后端为下载与读取加国内镜像/代理兜底。

---

## 仓库结构

```text
kakake-plugin-main/
├── index.json                        # ★ 插件目录（商店数据源，后端读这个）
├── README.md                         # 本文件：总览
├── CONTRIBUTING.md                   # 投稿指南（作者必读）
├── docs/
│   ├── index-format.md               # index.json 字段规范（逐字段说明）
│   └── review-guide.md               # 维护者审核指南
└── .github/
    ├── ISSUE_TEMPLATE/
    │   ├── plugin-submit.yml          # 「新插件投稿」Issue 表单
    │   └── plugin-update.yml          # 「插件更新」Issue 表单
    ├── workflows/
    │   ├── capture-attachment.yml     # Issue 创建时抓取并留存 zip 快照
    │   └── issue-to-index.yml         # 审核通过后自动同步到 main 的 Action
    ├── scripts/
    │   └── issue_to_index.py          # 上述 Action 的解析/写入脚本
    └── PULL_REQUEST_TEMPLATE.md       # PR 模板
```

- `index.json` 是唯一被程序读取的文件，**结构必须严格合法**（改动前请对照 [`docs/index-format.md`](./docs/index-format.md)）。
- 插件的 **zip 文件不放在仓库目录里**，通过下载直链引用（推荐转存到本仓库 Releases，也接受其他长期可访问的稳定直链；见投稿指南）。
- **不需要上传图标 / 封面**：插件在商店里的图标由咔咔珂后端自动使用作者的 GitHub 头像。

---

## 我是插件作者，怎么投稿

请完整阅读 **[投稿指南 CONTRIBUTING.md](./CONTRIBUTING.md)**。两种方式任选：

- **新手 / 图省事** → 用 **Issue 投稿**（不用会 Git，填个表单即可）。
- **熟悉 Git** → **Fork + Pull Request**，自己改 `index.json`，维护者只需审核合并。

无论哪种方式，都要遵守一条硬规则：

> **插件 zip 的下载直链必须长期可访问、且下载到的是审核过的版本**；不强制上传到本商店仓库 Release，但审核者必须能打开并核验内容。若使用内容会变更的永久链（如 `latest`），更新时必须重新计算并填写 `sha256`。图标不用提供——自动使用作者的 GitHub 头像。

---

## 我是维护者，怎么审核收录

请阅读 **[审核指南 docs/review-guide.md](./docs/review-guide.md)**。核心步骤：

1. 下载投稿者的 zip，**逐行看真实代码**，确认无恶意、无与描述严重不符。
2. 确认 `download` 直链长期可访问、内容就是审核过的那个 zip。可转存到本商店仓库 Release，也可用作者提供的稳定直链。
3. 把直链填进 `index.json` 的 `download`；`name` 填投稿者的 GitHub 用户名（图标即用其头像），`type` 按插件形态选（`野生/官方/微信/双生/扩展/Telegram/KOOK/其他`）。星数、更新时间由后端调 API 自动获取。
4. 提交 `index.json` 改动（PR 投稿则直接改 PR 后合并）。

> 第 2–4 步可以交给自动同步机制完成，见下节。代码审阅（第 1 步）**必须人工做**，不要自动化。

---

## 自动同步机制（维护者）

**Issue 一创建**，机器人会立刻把 zip 下载下来存成 Actions artifact（保留 90 天），连表单数据一起锁成快照。审核期间原始附件链接失效、作者事后改动 Issue，都不影响收录。

审核通过后，给 Issue 打上 `approved` 标签，GitHub Action 会自动完成下面所有事，**不用手动编辑 `index.json`，也不用合并 PR**：

1. 优先从 artifact 取回创建时抓取的 zip 和表单数据；找不到才回退到从 Issue 正文现下载（老 Issue / artifact 过期）；
2. 读取 zip 里的 `plugin.json` 拿到 `plugin_id`，计算 SHA-256；
3. 在本仓库新建版本化 Release 并上传该 zip；
4. 把 Release 直链和上述字段写进 `index.json`，**直接提交到 `main` 分支**（kakake 后端拉的就是 main 的 raw 直链，提交即生效）；
5. 移除 `approved` 标签、给 Issue 加 `synced` 标签，并到原 Issue 留言「已成功上传插件市场」。

> 插件包超过 25MB 传不了 Issue 附件时，投稿表单提供「下载链接」备选通道，机器人会从该链接抓取；同样在提交瞬间存成快照。

**投稿者只会收到两类通知**：创建 Issue 时 GitHub 自动发的确认邮件，以及最终的成功 / 失败留言。中间的抓取、写库等步骤不再重复留言，避免刷屏。

**注意**：打 `approved` 前就要把好关——`type`（按 `plugin_id` 前缀自动识别）、`plugin_id`、`summary`、作者 `name`（取自 Issue 发起者）都会随标签直接进 `main`，没有合并前的复核窗口。发现填错，提交后立刻改 `index.json` 并考虑 Revert 那次提交。

**归属规则**（脚本自动拦截，拦下就转人工，不会写进 `index.json`）：

- 新增时 `title` 或 `plugin_id` 已存在 → 拒绝，提示改用更新投稿。同名插件不会重复入库。
- 更新时 Issue 发起者不是 `index.json` 里记录的作者 → 拒绝。要转交维护权，由维护者手动改 `name` 后自行调整条目。

**前提**：仓库 Settings → Actions → General 里，把 Workflow permissions 设为 **Read and write**；先在 Issues → Labels 建好 `approved` 和 `synced` 两个标签。这些都是一次性设置。之前为开 PR 勾的 **Allow GitHub Actions to create and approve pull requests** 现在用不到了，留着也无害。

失败时 Action 会留言说明，且**不会改动 `index.json`**——此时转人工处理即可。同一时间只允许一个同步任务运行，避免多人同时审核时写冲突。

---

## 插件更新怎么办

插件不是自动跟版的。作者发布新版本时，需要**再投一次稿（更新）**：

1. 作者用「插件更新」Issue 模板 / 新 PR 提交新版本信息与新 zip。
2. 维护者**同样要审新版本代码**（更新往往是恶意代码混入的时机，切勿因是熟人就放松）。
3. 维护者发布新版本 zip（推荐版本化 Release，不覆盖旧文件），或确认原永久链已指向审核过的新版本。
4. 更新 `index.json` 里该插件的 `version` / `update_notes` / `download` 等字段；**download 是内容会变的永久链时，必须重新计算 `sha256`**。

详见 [审核指南](./docs/review-guide.md) 与 [投稿指南](./CONTRIBUTING.md)。

---

## 安全与免责

- 插件是可执行代码，**收录 ≠ 官方背书**；启用即代表用户自愿使用该插件。
- 维护者审核尽力而为，但无法保证第三方插件绝对安全，用户需自行甄别。
- 严禁投稿含恶意行为、窃取凭据、违法违规、侵犯版权或冒充他人的插件。
- 请勿在投稿内容中包含任何密钥、Token 或隐私信息。

---

## 相关文档

- [投稿指南](./CONTRIBUTING.md)
- [index.json 字段规范](./docs/index-format.md)
- [维护者审核指南](./docs/review-guide.md)

**咔咔珂插件商店** — 作者投稿，维护审核，用户一键安装。
