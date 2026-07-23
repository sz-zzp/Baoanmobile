# Baoanmobile

深圳宝安移动一线业务技能集 —— 面向电信/通信行业 OA 办公场景的 WorkBuddy / Hermes 智能体技能。

## Skills 一览

| Skill | 版本 | 简介 | SkillHub |
|-------|------|------|----------|
| [baoanmobile-tdhl](./baoanmobile-tdhl/) | v2.1.0 | 退单回捞日报：从金山文档抽取退单数据、计算回捞成功率、生成通报与长图 | [`baoanmobile-tdhl`](https://skillhub.cn/skills/baoanmobile-tdhl) |
| [oa-mail-briefing](./oa-mail-briefing/) | v1.2.0 | OA 邮件简报：扫描 OA 邮箱 → 分类 → 解密 xlsx 附件 → 生成结构化简报 → 多渠道投递 | [`oa-mail-briefing`](https://skillhub.cn/skills/oa-mail-briefing) |
| [baoan-skill-sync](./baoan-skill-sync/) | v1.0.2 | 团队 Skill 同步：搜索/安装/升级/发布 skill，内置脱敏扫描器与踩坑库 | [`baoan-skill-sync`](https://skillhub.cn/skills/baoan-skill-sync) |

## 快速安装

### 方式一：SkillHub CLI 安装（推荐）

```bash
# 已安装 SkillHub Python CLI
python ~/.skillhub/skills_store_cli.py install baoanmobile-tdhl
python ~/.skillhub/skills_store_cli.py install oa-mail-briefing
python ~/.skillhub/skills_store_cli.py install baoan-skill-sync

# 或用 npm @skill-hub/cli
skillhub install baoanmobile-tdhl --dir ~/.skills/
```

### 方式二：从 GitHub clone

```bash
git clone https://github.com/sz-zzp/Baoanmobile.git
# 把需要的 skill 子目录复制到技能加载路径
cp -r Baoanmobile/oa-mail-briefing ~/.workbuddy/skills/
```

### 方式三：下载 zip

各 skill 子目录可直接下载 zip 解压使用，无需 clone 整个仓库。

## 适用平台

- **WorkBuddy** — 主力平台，AskUserQuestion 工具原生支持
- **Hermes** — himalaya CLI 原生支持，cron trigger 原生支持

其他智能体平台（claude-code / cursor / openclaw / qclaw）baoanmobile-tdhl 也兼容，但未深度适配。

## 目录结构

```
Baoanmobile/
├── baoanmobile-tdhl/          # 退单回捞日报
│   ├── SKILL.md
│   ├── config.json
│   ├── references/
│   └── scripts/
├── oa-mail-briefing/          # OA 邮件简报
│   ├── SKILL.md
│   ├── config.json
│   ├── assets/
│   ├── references/
│   └── scripts/
├── baoan-skill-sync/          # 团队 Skill 同步
│   ├── SKILL.md
│   ├── references/
│   └── scripts/
│       └── sensitize_scan.py  # 脱敏扫描器（发布前必跑）
└── README.md
```

## 各 Skill 简介

### baoanmobile-tdhl — 退单回捞日报

从金山文档自动抽取网格退单数据 → 计算回捞成功率 → 自动补齐认领人 → 生成文字通报与长图 → 发送邮件。适用于网格级退单回捞日常通报场景。

### oa-mail-briefing — OA 邮件简报

扫描 OA 邮箱（himalaya 或 WorkBuddy agent-mail connector）→ 分类邮件 → 解密解析 xlsx 附件 → 生成 4 段结构化简报（今晚必办 / 明天必办 / 周末前 / 数据）→ 多渠道投递（飞书 / 微信 Clawbot / Markdown）。

- **手动模式**：4 Phase 渐进式 AskUserQuestion 引导（自检 → 配置 → 试运行 → 定时）
- **cron 模式**：纯自动无人工，支持早报/晚报
- **xlsx 解密**：自动试密码表，支持加密附件
- **知识库入库**：可选扩展（默认关闭）

### baoan-skill-sync — 团队 Skill 同步

团队 Skill 一键同步：搜索 / 安装 / 升级 / 发布 skill。内置脱敏扫描器（13 类敏感数据检测）与踩坑库（CLI 差异、端口占用、版本冲突、PII 泄露等实战教训）。

> **重要提示**：SkillHub CLI 的 `publish` 命令只能发布到 community 公开源，不能发布到 team 团队源。团队源需要 Web 后台手动关联。详见 [baoan-skill-sync/references/pitfall-library.md](./baoan-skill-sync/references/pitfall-library.md) 坑 0。

## 发布前必做

发布任何 skill 到 SkillHub 或 GitHub 前，**必须**运行脱敏扫描：

```bash
python baoan-skill-sync/scripts/sensitize_scan.py <skill目录> --strict
```

扫描通过（零命中）才能发布。检测 13 类敏感数据：API key / 授权码 / 密码 / token / 真实人名 / 邮箱 / 手机号 / 省公司域名 / 业务数据 / 测试产出文件等。

## License

MIT
