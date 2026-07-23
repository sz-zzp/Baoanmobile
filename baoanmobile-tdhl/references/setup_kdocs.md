# 金山文档 CLI 安装与授权指引

## 什么是 kdocs-cli

`kdocs-cli` 是金山文档（WPS 云文档 / Kdocs）的命令行工具，用于读写在线表格数据。
本技能通过 kdocs-cli 从《宝安退单回捞清单跟进》在线表中抽取数据并将认领人写回。

> ⚠️ kdocs-cli 是**预编译二进制**，不是 npm 包。`npm install -g kdocs-cli` 不适用。

---

## 第一步：安装 CLI

### 方式一：通过 kdocs skill 自动安装（推荐）

```bash
npx skills add kdocs-app/kdocs-skill@kdocs -y -g
```

安装后执行 setup 脚本（脚本会自动检测平台、下载二进制、校验 SHA256、配置 PATH）：

```bash
bash ~/.agents/skills/kdocs/scripts/setup.sh
```

Windows 用户也可用 PowerShell：
```powershell
powershell -ExecutionPolicy Bypass -File ~/.agents/skills/kdocs/scripts/setup.ps1
```

### 方式二：手动下载（方式一失败时）

从 CDN 下载对应平台的二进制包：

```bash
# Windows amd64
curl -o kdocs-cli.zip "https://wpsai.wpscdn.cn/skillhub/pro/v2.5.12/releases/kdocs-cli-2.5.12-windows-amd64.zip"

# Linux amd64
curl -o kdocs-cli.tar.gz "https://wpsai.wpscdn.cn/skillhub/pro/v2.5.12/releases/kdocs-cli-2.5.12-linux-amd64.tar.gz"

# macOS arm64
curl -o kdocs-cli.tar.gz "https://wpsai.wpscdn.cn/skillhub/pro/v2.5.12/releases/kdocs-cli-2.5.12-darwin-arm64.tar.gz"
```

解压后将二进制放到以下位置：
- Windows: `%LOCALAPPDATA%\kdocs-cli\kdocs-cli.exe`
- Linux/macOS: `~/.local/bin/kdocs-cli`（`chmod +x`）

---

## 第二步：授权

让 CLI 获得访问你金山文档的权限：

```bash
kdocs-cli auth login
```

执行后会弹出一个浏览器窗口或在终端输出一个链接，**用浏览器打开链接**完成金山文档账号授权。

授权成功后终端显示 `authenticated: true`。

---

## 第三步：验证

```bash
kdocs-cli version
kdocs-cli auth status
```

如果 `auth status` 显示 `"authenticated": true`，说明安装授权完成。

---

## 常见问题

### Q: `npx skills add` 失败（网络问题 / SSL 错误）
A: 设置 `GIT_SSL_NO_VERIFY=1` 后重试，或直接用方式二手动下载。

### Q: 提示 "command not found"
A: 二进制所在目录不在 PATH 中。
- Windows: 将 `%LOCALAPPDATA%\kdocs-cli` 添加到用户 PATH
- Linux/macOS: 将 `~/.local/bin` 添加到 `~/.bashrc` 或 `~/.zshrc`

### Q: 授权页面打不开
A: 复制终端输出的完整链接，手动粘贴到浏览器打开。

### Q: 提示 token 过期
A: 重新运行 `kdocs-cli auth login`。

---

## 本技能使用的 Kdocs CLI 命令

| 命令 | 用途 |
|------|------|
| `kdocs-cli sheet find-range-data` | 按条件筛选在线表数据 |
| `kdocs-cli sheet update-range-data` | 批量写入单元格 |
| `kdocs-cli sheet get-range-data` | 读取指定范围数据 |

---

## 相关链接

- 金山文档官网：https://www.kdocs.cn
- kdocs skill 仓库：https://github.com/kdocs-app/kdocs-skill
