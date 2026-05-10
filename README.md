# Tarot Reading — Claude Code Skill

真随机塔罗牌占卜，带决策日记和自动刷新仪表盘。

## 特性

- **OS 熵随机洗牌** — `random.SystemRandom`，不是伪随机
- **实时仪表盘** — 抽牌后自动翻牌展示，解读打字机效果逐段呈现，无需手动刷新
- **三种牌阵** — 单张（快速反思）、三张（过去/现在/未来）、凯尔特十字（深度 10 张）
- **决策日志** — 每次占卜自动存档，14 天后回溯提醒"当时担心的 vs 实际发生的"
- **学习模式** — 先让你自己试着解读，然后展示 AI 的推理链
- **78 张 Rider-Waite-Smith 牌面** — CC0 公共领域图片
- **完全本地** — 数据存在 `~/.claude/tarot-journal/`，不上传任何服务器

## 快速开始

### 前置要求

- Python 3.9+
- 现代浏览器（Chrome / Edge / Firefox）
- [Claude Code](https://docs.anthropic.com/en/docs/claude-code)（通过 Skill 工具调用）

### 安装

```bash
# 克隆到 Claude Code skills 目录
git clone https://github.com/starbo/tarot-reading.git ~/.claude/skills/tarot-reading
```

### 启动

```bash
cd ~/.claude/skills/tarot-reading
python server.py
```

打开 `http://localhost:8899`，仪表盘就绪。

也可以在 Claude Code 对话中直接说"帮我占卜一下"——Skill 会自动启动服务器。

### 自定义端口

```bash
TAROT_PORT=9876 python server.py
```

30 分钟无请求后服务器自动关闭。

## 架构

```
tarot-reading/
├── server.py              # HTTP API 服务器（纯标准库）
├── SKILL.md               # Claude Code Skill 定义 + 工作流
├── dashboard/
│   ├── index.html         # 仪表盘 SPA（深色主题、卡片翻牌动画）
│   └── worker.js          # 后台轮询 Worker
├── scripts/
│   ├── draw.py            # SystemRandom 抽牌
│   ├── journal.py         # 日记存取 + 14 天回溯
│   ├── reading.py         # 一键抽牌+保存（Claude 调用）
│   └── update.py          # 更新解读文本
├── references/
│   └── cards.md           # 78 张牌义参考
└── assets/
    └── cards/             # Rider-Waite-Smith 牌面图
```

### API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 仪表盘页面 |
| GET | `/api/health` | 健康检查 |
| GET | `/api/journal` | 获取所有占卜记录 |
| POST | `/api/draw` | 抽牌 `{"spread":"three"}` |
| POST | `/api/reading` | 一键抽牌+保存 `{"question":"...","spread":"three"}` |
| POST | `/api/journal` | 保存占卜记录 |
| PUT | `/api/journal/<id>` | 更新解读文本 |
| PUT | `/api/journal/<id>/retrospect` | 添加回溯笔记 |
| DELETE | `/api/journal/<id>` | 删除记录 |

## 在 Claude Code 中使用

安装后，对话中提到"塔罗""占卜""抽牌"等关键词会自动触发 Skill。Claude 会：

1. 确保服务器运行
2. 调用 API 抽牌
3. 查找牌义参考
4. 结合对你的了解（通过 Claude 的记忆系统）写出个性化的解读
5. 解读推送到仪表盘，打字机效果展示

这个个性化解读是任何大众塔罗网站做不到的——因为它认识你。

## 技术细节

- **服务器:** Python `http.server.ThreadingHTTPServer`，多线程处理并发请求
- **仪表盘更新:** Web Worker 后台轮询（不受浏览器标签页限速影响）
- **随机性:** `random.SystemRandom` 使用操作系统熵源
- **缓存控制:** 所有 API 响应带 `Cache-Control: no-store`
- **闲置关闭:** 30 分钟无请求自动退出

## 协议

MIT — 随便用，随便改。牌面图片为 CC0 公共领域。
