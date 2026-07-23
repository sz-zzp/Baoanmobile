# 踩坑库 — SkillHub 团队同步实战教训

> 13 条实战教训，来自 2026-07-18 发布 oa-mail-briefing + baoanmobile-tdhl + baoan-skill-sync 到 SkillHub 的全过程。

---

## 坑 0: CLI publish 不能发到团队源（最关键的认知）

**现象**：用 `publish` 发布 3 个 skill，CLI 返回成功，但团队管理后台 `https://skillhub.cn/admin/skill-reviews` 空空如也。

**根因**：
- `publish` 命令的 token 解析逻辑要求 `skh_` 个人 token，不认 `sk-ent-` 企业 key
- publish 的 HTTP 端点是 `/api/v1/community/skills/publish`，明确只发 community
- 团队源 API（`/api/v1/team/skills/publish`）返回 405
- 企业 key 访问 `/api/v1/admin/skills` 返回 403（admin access required）

**结论**：CLI 能做的 = community 发布 + team/community 安装搜索。**团队源发布只能走网页后台**。

**解法**：CLI 发到 community 后，登录 `https://skillhub.cn/admin/skill-reviews` 网页后台，手动导入/关联到团队源。

---

## 坑 1: 两套 CLI 凭证文件不同（最致命）

**现象**：用 `skillhub login`（node 版）一直报 "Not logged in"，但 `~/.skillhub/credentials.json` 里明明有凭证。

**根因**：SkillHub 有两套 CLI，读不同的凭证文件：

| CLI | 凭证文件 | 端点 |
|---|---|---|
| Python 版（`skills_store_cli.py`） | `~/.skillhub/credentials.json` | `api.skillhub.cn` |
| Node 版（`skillhub` 命令） | `~/.skillhub/auth.json` | `skillhub.club` |

用户用 Python 版登录后，凭证存 `credentials.json`。node 版读 `auth.json`（不存在），所以一直说未登录。

**解法**：团队源操作始终用 Python 版 CLI：
```bash
python ~/.skillhub/skills_store_cli.py <command>
```

---

## 坑 2: node 版 login 端口占用

**现象**：`skillhub login` 报 `Error: listen EADDRINUSE: address already in use :::54322`。

**根因**：node 版 login 用 OAuth device flow，本地开 54322 端口接收 callback。上次 login 卡住没正常退出，进程残留占用端口。

**解法**：
```powershell
# 查端口占用
netstat -ano | findstr "54322"
# 杀进程（替换 PID）
Stop-Process -Id <PID> -Force
# 重试 login
skillhub login
```

**更好的解法**：根本不用 node 版 login。用 Python 版 `login --key <sk-ent-xxx>` 直接登录，无需 OAuth 端口。

---

## 坑 3: 同 slug 不能重复发同版本号

**现象**：`publish` 报错 `Error: slug 冲突: 版本 2.1.0 已存在，请使用新的版本号发布`。

**根因**：SkillHub 同一 slug 下，版本号必须唯一。即使发到不同源（community → team），同版本号也不行。

**解法**：用 `--version` 升级版本号：
```bash
python ~/.skillhub/skills_store_cli.py publish <zip> --version 2.1.1 --changelog "..."
```

**版本号规则**：
- patch（x.y.Z+1）：修 bug、文案调整
- minor（x.Y+1.0）：新功能、新文件
- major（X+1.0.0）：破坏性变更、重构

**从公开源迁移到团队源**：内容不变也至少 patch 升级（如 v2.1.0 → v2.1.1），changelog 注明"发布到团队源"。

---

## 坑 4: 团队源搜索超时

**现象**：`search` 命令输出 `⚠️ @org-icppcsek: request timed out or failed, results omitted`，只显示公开源结果。

**根因**：SkillHub 服务端团队源搜索接口偶发超时。

**解法**：
- 重试几次通常能恢复
- 超时不影响 `install`/`publish`，只影响 `search` 的团队源结果
- 如果知道 slug，直接 `install <slug>` 或 `GET /api/v1/skills/<slug>` 查详情

---

## 坑 5: PII 泄露 — 测试产出留在 skill 目录

**现象**：打包某 skill 时，`output/briefing_2026-07-18_2310.md` 被打进 zip。该文件含真实发件人姓名、网格名、业务数据（邮件封数、业务量数字）。

**根因**：试运行时简报生成到 skill 目录下的 `output/`，打包时没排除。

**解法**：
- 打包前删除 skill 目录下的 `output/`、`logs/`、`tmp/` 等测试产出目录
- 测试产出移到 skill 目录外保存
- 用 `sensitize_scan.py` 扫描 zip 内容，确认无业务数据

**铁律**：skill 目录只放源码和模板，不放运行产出。

---

## 坑 6: PII 泄露 — 省公司专属域名

**现象**：config.json 里写 `imap.<province>.chinamobile.com` 的具体省份值（如某省代码），属于可识别信息。

**根因**：中国移动 OA 邮箱按省份区分域名，写成具体省份会暴露使用者所在省份。

**解法**：改为通用占位符：
```
imap.<province>.chinamobile.com
```
注释里说明"按你所在省份替换 `<province>`"，不列具体省份示例。

---

## 坑 7: PII 泄露 — 案例里的真实人名

**现象**：references 里的"具体案例演示"用了真实发件人姓名和邮箱。

**根因**：写案例时直接用了测试时的真实邮件数据。

**解法**：案例人名用"张三/李四/王五"虚构，邮箱用 `@example.com`，业务数据用 N 占位（"N 家加盟厅"而非"4 家"）。案例开头标注"以下为虚构示例"。

---

## 坑 8: package_skill.py 路径

**现象**：不知道打包脚本在哪。

**位置**（WorkBuddy）：
```
D:\Program Files\WorkBuddy\resources\app.asar.unpacked\resources\builtin-skills\skill-creator\scripts\package_skill.py
```

**用法**：
```bash
python "<package_skill.py路径>" "<skill目录>" "<输出目录>"
```

**Hermes 或无 skill-creator**：手动 zip：
```bash
cd <skill目录父目录> && zip -r <slug>.zip <slug>/
```

---

## 坑 9: Python 路径

**现象**：用系统 `python` 报版本错误或缺包。

**解法**：WorkBuddy 用 managed 版 Python：
```
C:\Users\<user>\.workbuddy\binaries\python\versions\3.13.12\python.exe
```

不要用系统 `python` 或 `python3`，可能版本不对或包未装。

---

## 坑 10: Windows 路径风格

**现象**：传给 Python 的路径用 Git Bash 风格 `/d/...` 或 `/c/Users/...`，Python 解析失败。

**根因**：Git Bash 的路径风格 Python 不认，Windows Python 只认反斜杠或带引号的正斜杠。

**解法**：
```bash
# ✅ 正确
python "C:\Users\inst\script.py" "E:\path\to\skill"

# ✅ 正确（正斜杠带引号）
python "C:/Users/inst/script.py" "E:/path/to/skill"

# ❌ 错误（Git Bash 风格）
python /c/Users/inst/script.py /d/path/to/skill
```

---

## 坑 11: verify 校验签名

**现象**：发布后不确定本地文件和平台是否一致。

**解法**：
```bash
# 验已安装目录
python ~/.skillhub/skills_store_cli.py verify <slug>

# 验 zip 文件
python ~/.skillhub/skills_store_cli.py verify <slug> --zip <zip路径>
```

verify 会比对本地文件哈希与平台签名，不一致说明本地被篡改或发布不完整。

---

## 坑 12: 安全扫描排队

**现象**：发布后立即查 skill 详情，`securityReports` 显示 `status: queued`（排队中），没有结果。

**根因**：SkillHub 发布后会自动跑 keen 和 sanbu 两套安全扫描，需要几分钟。

**解法**：
- 发布后等 3-5 分钟再查
- 查询命令：
```bash
python -c "
import urllib.request, json
url = 'https://api.skillhub.cn/api/v1/skills/<slug>'
req = urllib.request.Request(url, headers={'Authorization': 'Bearer <token>'})
with urllib.request.urlopen(req, timeout=15) as resp:
    data = json.loads(resp.read())
    for k, v in data.get('securityReports', {}).items():
        print(f'{k}: {v.get(\"statusText\")}')
"
```
- 扫描结果：`安全，无风险` ✅ / `发现风险` ❌（需修复后重新发布）
