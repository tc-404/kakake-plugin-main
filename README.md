# 咔咔珂插件商店（kakake-plugin-main）

> **欢迎一起共建插件生态。** 无论刚入门的新手，还是经验丰富的开发者，都欢迎把作品投稿到这里，也欢迎改进本仓库的文档、表单和同步脚本。多分享一个插件、多修一处体验，后来者就能少踩一个坑、多一份好用的工具。发现流程哪里不顺手，可直接提 Issue 或 PR 一起改进。

这是 **咔咔珂（kakake）** 框架「资源 / 插件商店」页面的**数据源仓库**。

咔咔珂后端会读取本仓库根目录的 [`index.json`](./index.json)，把里面收录的插件展示在控制台的「资源」界面，用户点击即可一键安装。

> 本仓库只是一份**插件目录（清单）+ 文件托管**，不是插件运行框架本体。插件本体是每个 zip 包里的代码，由咔咔珂在用户本机加载运行。

---

## 目录

- [这个仓库是干什么的](#这个仓库是干什么的)
- [整体运作原理](#整体运作原理)
- [仓库结构](#仓库结构)
- [插件作者怎么投稿](#插件作者怎么投稿)
- [维护者审核流程](#维护者审核流程)
- [自动同步机制](#自动同步机制)
- [插件更新怎么办](#插件更新怎么办)
- [插件作者共享榜](#插件作者共享榜)
- [安全与免责](#安全与免责)
- [相关文档](#相关文档)

---

## 这个仓库是干什么的

| 角色 | 在这里做什么 |
|------|----------------|
| **插件作者** | 通过 Issue 或 Pull Request 投稿插件，等维护者审核收录 |
| **维护者（仓库主人）** | 逐行审核代码；Issue 投稿打 `approved` 标签触发自动同步，PR 投稿审阅后合并 |
| **普通用户** | 什么都不用做；直接在咔咔珂控制台的「资源」页浏览和安装即可 |

---

## 整体运作原理

```mermaid
sequenceDiagram
    autonumber
    actor Author as 插件作者
    participant Maintainer as 维护者
    participant CI as GitHub Actions
    participant Repo as 本仓库（index.json + Releases）
    participant Kakake as 咔咔珂控制台
    actor User as 普通用户

    Author->>Maintainer: 通过 Issue / PR 投稿（插件信息 + zip）
    Maintainer->>Maintainer: 逐行审阅代码，确认安全且与描述一致
    Maintainer->>CI: Issue 投稿打 approved 标签（PR 投稿则直接合并）
    CI->>Repo: 抓取/取回 zip、建 Release 备份、写 index.json 并提交 main
    Kakake->>Repo: 定时 / 按需拉取 raw index.json
    Repo-->>Kakake: 返回插件目录
    User->>Kakake: 在「资源」页浏览并一键安装
    Kakake-->>User: 下载 zip 并导入插件（图标用作者 GitHub 头像）
```


1. **作者投稿** → 提交插件信息（名字、版本、简介、zip 或下载链接等）。
2. **维护者审核** → 逐行读代码，确认无恶意、与描述一致。
3. **写入 `index.json`** → Issue 投稿由自动化在打标签后完成（建 Release 备份、算 SHA-256、写库并推送 `main`）；PR 投稿由维护者审核后合并。
4. **咔咔珂读取** → 后端 `fetch` 本仓库 `index.json` 的原始直链。
5. **用户安装** → 控制台展示，点击下载 zip 并校验、导入。

咔咔珂读取的原始直链形如：

```
https://raw.githubusercontent.com/tc-404/kakake-plugin-main/main/index.json
```

> ⚠️ 境内直连 `raw.githubusercontent.com` / `github.com` 可能不稳定，最终用户下载插件可能失败。后端可通过国内镜像/代理兜底。

---

## 仓库结构

```text
kakake-plugin-main/
├── index.json                        # ★ 插件目录（商店数据源，后端读这个）
├── README.md                         # 本文件：总览
├── CONTRIBUTING.md                   # 投稿指南
├── docs/
│   ├── index-format.md               # index.json 字段规范（逐字段说明）
│   └── review-guide.md               # 维护者审核指南
└── .github/
    ├── ISSUE_TEMPLATE/
    │   ├── plugin-submit.yml          # 「插件投稿」Issue 表单
    │   └── plugin-update.yml          # 「插件更新」Issue 表单
    ├── assets/
    │   └── contributors-chart.svg     # 插件作者共享榜柱形图（Actions 自动生成）
    ├── workflows/
    │   ├── capture-attachment.yml     # Issue 创建时抓取并留存 zip 快照
    │   ├── issue-to-index.yml         # 审核通过后自动同步到 main 的 Action
    │   └── update-contributors.yml    # index.json 变化后自动重建 README 共享榜
    ├── scripts/
    │   ├── issue_to_index.py          # 上述同步 Action 的解析/写入脚本
    │   └── update_contributors.py     # 生成共享榜柱形图与 README 名单的脚本
    └── PULL_REQUEST_TEMPLATE.md       # PR 模板
```

- `index.json` 是唯一被程序读取的文件，**结构必须严格合法**（字段说明见 [`docs/index-format.md`](./docs/index-format.md)）。
- 插件的 **zip 文件不放在仓库目录里**，而是通过 `download` 直链引用：Issue 投稿由 Actions 自动把 zip 备份到本仓库 Releases（满足条件时 `download` 也可直接指向作者同仓库的 GitHub 直链）；PR 投稿可填任意长期可访问的稳定直链。
- **不需要上传图标 / 封面**：插件在商店里的图标由咔咔珂后端自动使用作者的 GitHub 头像。

---

## 插件作者怎么投稿

完整规则见 **[投稿指南 CONTRIBUTING.md](./CONTRIBUTING.md)**。两种方式任选：

- **新手 / 图省事** → 用 **Issue 投稿**（不用会 Git，填个表单即可）。
- **熟悉 Git** → **Fork + Pull Request**，自己改 `index.json`，维护者只需审核合并。

核心要求只有一条：**插件 zip 的下载直链必须长期可访问，且下载到的就是审核过的版本。**

- **Issue 投稿**：上传 zip 附件或填写 zip 下载链接二选一。填写与源码仓库同仓库的 GitHub 直链时，商店会直接使用该链接；其他情况由本仓库 Release 托管备份。`sha256` 按实际下载到的 zip 自动计算，不用自己填。
- **PR 投稿**：`download` 填长期可访问的直链；链接内容会变（如 `latest`）时必须同时更新 `sha256`，否则用户会因校验失败装不上。
- 图标不用提供——自动使用作者的 GitHub 头像。

---

## 维护者审核流程

完整规范见 [审核指南 docs/review-guide.md](./docs/review-guide.md)。流程概要：

1. 下载投稿 zip，逐行审阅真实代码，确认无恶意且与描述相符。
2. 按投稿通道处理：
   - **Issue 投稿**：代码审阅通过后在 Issue 上打 `approved` 标签，由自动同步完成 Release 备份、SHA-256 计算、`download` 决策与 `index.json` 写入（见下节）。
   - **PR 投稿**：在 Files changed 中核对 `download` 可访问且内容一致、`name` 为真实提交者、`plugin_id` 与包内一致、`type` 填写正确，然后合并。
3. raw 缓存刷新后（通常几十秒到几分钟），在控制台「资源」页确认插件上线。

代码审阅需由人工完成，自动同步仅处理机械步骤。

---

## 自动同步机制

**Issue 一创建**，机器人会立刻把 zip 下载下来存成 Actions artifact（保留 90 天），连表单数据一起锁成快照。审核期间原始附件链接失效、作者事后改动 Issue，都不影响收录。

Issue 审核通过并打上 `approved` 标签后，GitHub Action 会自动完成下面所有事，无需手动编辑 `index.json`，也无需合并 PR：

1. 优先从 artifact 取回创建时抓取的 zip 和表单数据；找不到才回退到从 Issue 正文现下载（老 Issue / artifact 过期）；
2. 读取 zip 内 `plugin.json` / `package.json` 拿到 `plugin_id`，计算 SHA-256；
3. 在本仓库新建版本化 Release 并上传该 zip，**作为备份留存**（无论最终下载地址指向哪里都会做这一步）；
4. 决定 `download` 写什么：
   - **用投稿者填写的直链**：前提是该插件有源码仓库（本次表单填了，或更新时 `index.json` 原条目已有 `homepage`），**且**投稿填写的下载链接是同一 GitHub 仓库下的直链（`releases/download/...` 或 `raw.githubusercontent.com/...`）。此时 `download` 直接写投稿者的链接，`sha256` 按该链接实际文件计算；
   - **其余情况**（直接上传 zip、跨仓库外链、非 GitHub 链接、没有仓库地址）：`download` 写本仓库 Release 直链（步骤 3 的备份包）。
   把上述字段写进 `index.json`，**直接提交到 `main` 分支**（kakake 后端拉的就是 main 的 raw 直链，提交即生效）；
5. 移除 `approved` 标签、给 Issue 加 `synced` 标签，并到原 Issue 留言「已成功上传插件市场」。

> 投稿表单的 zip 二选一：拖入附件（单文件上限 25MB）或填写「下载链接」；两种方式都会在 Issue 创建瞬间抓取并留存快照。

**投稿者只会收到两类通知**：创建 Issue 时 GitHub 自动发的确认邮件，以及最终的成功 / 失败留言。中间的抓取、写库等步骤不再重复留言，避免刷屏。

**注意**：`approved` 标签会直接将数据写入 `main`，没有合并前的复核窗口，因此 `type`（按 `plugin_id` 前缀自动识别）、`plugin_id`、`title`、`summary`、作者 `name`（取自 Issue 发起者）都需在打标签前核对；发现填错应立即修改 `index.json` 或 Revert 该次提交。

**新增与更新的判定**：脚本按 zip 的 `plugin_id`（或标题）是否已在 `index.json` 自动区分，投稿表单不需要填写旧版本号。

**归属规则**（脚本自动拦截，拦下就转人工，不会写进 `index.json`）：

- 新增时 `title` 或 `plugin_id` 已存在 → 拒绝，提示改用更新投稿。同名插件不会重复入库。
- 更新时 Issue 发起者不是 `index.json` 里记录的作者 → 拒绝。确需转交维护权时，由维护者手动修改 `name` 后调整条目。

**仓库前置设置**：Settings → Actions → General 的 Workflow permissions 需设为 **Read and write**；Issues → Labels 需预先建好 `approved` 和 `synced` 两个标签。这些均为一次性设置。之前为开 PR 勾选的 **Allow GitHub Actions to create and approve pull requests** 现已不需要，保留也无影响。

失败时 Action 会留言说明，且**不会改动 `index.json`**，转人工处理即可。同一时间只允许一个同步任务运行，避免多人同时审核时写冲突。

---

## 插件更新怎么办

插件不是自动跟版的。作者发布新版本时，需要**再投一次稿（更新）**：

1. 作者用「插件更新」Issue 模板（或对 `index.json` 发新 PR）提交插件名、新版本号、更新说明与新 zip；无需填写旧版本号，脚本会自动识别为更新。
2. 维护者同样要审新版本代码（更新往往是恶意代码混入的时机）。
3. 发布新版本 zip（推荐版本化 Release，不覆盖旧文件），或确认原永久链已指向审核过的新版本。Issue 投稿在打 `approved` 后会自动完成备份、计算哈希并更新 `index.json`；PR 投稿由维护者更新 `version` / `update_notes` / `download` 等字段。
4. **链接内容会变时必须重新计算 `sha256`**：永久链被替换文件后旧哈希会校验失败，用户将无法安装，需要重新走更新投稿。

详见 [审核指南](./docs/review-guide.md) 与 [投稿指南](./CONTRIBUTING.md)。

---

<!-- CONTRIBUTORS:START -->
<!-- 本区块由 GitHub Actions 根据 index.json 自动生成，请勿手动编辑 -->
## 插件作者共享榜

共 6 位插件作者分享的 27 个插件；作者统一按 GitHub 账号归并，未署名（`name` 为 `*`）的插件统一归入「匿名」（头像为纯白），按 `index.json` 收录顺序展示（柱形高度为分享的插件数量）：

![插件作者共享榜](./.github/assets/contributors-chart.svg)

- **[@tc-404](https://github.com/tc-404)**（19 个插件）：音乐服务前置、音乐服务后置、MKbot、AI、双生插件例子 - 视频解析、表情包画廊、制作轮播图、简易文本、修改机型、定时撤回、部分二维码撤回、小黑盒签到、TG协议机器人例子插件、今日运势、KOOK演示插件、微信机器人插件示例、更多的字体样式、GitHub 仓库解析、钙妻
- **[@3671656786](https://github.com/3671656786)**（3 个插件）：问答系统、星甲娱乐、kzt · QQ 官方机器人网页控制台
- **[@AQiaoYo](https://github.com/AQiaoYo)**（1 个插件）：HTML渲染服务插件
- **匿名**（1 个插件）：漫画下载
- **[@Mangfluff](https://github.com/Mangfluff)**（2 个插件）：ai插件官方机器人版本、拍卖娱乐插件
- **[@123451554566666](https://github.com/123451554566666)**（1 个插件）：群助手（修改版）简介必读

<!-- CONTRIBUTORS:END -->

---

## 安全与免责

- 插件是可执行代码，**收录 ≠ 官方背书**；启用即代表用户自愿使用该插件。
- 维护者审核尽力而为，但无法保证第三方插件绝对安全，用户需自行甄别。
- 严禁投稿含恶意行为、窃取凭据、违法违规、侵犯版权或冒充他人的插件。
- 投稿内容不得包含任何密钥、Token 或隐私信息。

---

## 相关文档

- [投稿指南](./CONTRIBUTING.md)
- [index.json 字段规范](./docs/index-format.md)
- [维护者审核指南](./docs/review-guide.md)

**咔咔珂插件商店** — 作者投稿，维护审核，用户一键安装。欢迎一起把它做得更好。
