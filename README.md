# DeepSeek Vision Bridge

> 让 DeepSeek 拥有图片识别能力 — Claude Code Hook + MCP Server

## 这是什么

一个为 Claude Code 设计的 **Hook（拦截器）+ MCP Server（工具服务）** 双通道项目。当你使用 DeepSeek 等不具备视觉能力的模型时，它自动拦截图片读取请求，调用第三方视觉模型（Qwen-VL、GLM-4V、Kimi K2.6 等）生成文字描述，然后透明地传回给模型 — **模型以为自己"看"了图，实际读到的是文字描述**。

### 数据流

```
你贴图 → Claude Code 缓存图片 → Read 工具被调用
       → Hook 拦截（检测到 DeepSeek + 图片文件）
       → 调用视觉模型 API（按优先级依次尝试）
       → 返回中文描述 → 写入临时 .txt
       → DeepSeek 收到文字描述（对用户完全透明）
```

### 为什么需要它

| 模型 | 原生图片识别 |
|------|------------|
| Claude (Sonnet/Opus/Haiku) | ✅ 自带 |
| DeepSeek V4 / V3 | ❌ 不支持 |
| Kimi K2.6 | ✅ 自带 |
| Qwen-Max | ✅ 自带 |

这个项目就是为 **DeepSeek 用户**准备的。如果你用的是 Claude 或 Kimi，Hook 会自动跳过，零开销。

---

## 快速开始

### 一键安装

```bash
git clone https://github.com/lorenzozanee/deepseek-vision-bridge.git
cd deepseek-vision-bridge
bash install.sh
```

脚本会自动完成：创建密钥模板、设置权限、打印需要粘贴到 `settings.json` 和 `.claude.json` 的配置。你只需要：

1. 编辑 `vision-keys.json` 填 API key
2. 把打印的配置粘贴到对应文件
3. 重启 Claude Code

---

### 手动安装（如果你想自己控制每一步）

<details>
<summary>展开查看手动步骤</summary>

#### 1. 配置 API Key

```bash
cp vision-keys.example.json vision-keys.json
chmod 600 vision-keys.json
```

编辑 `vision-keys.json`，填写你要用的模型 API key（至少填一个）：

```json
{
  "qwen": "sk-your-alibaba-key",
  "zhipu": "your-zhipu-key",
  "kimi": "sk-your-moonshot-key"
}
```

> **密钥安全**：`vision-keys.json` 已加入 `.gitignore`，不会被提交到 Git。脚本还会校验文件权限，权限过宽会拒绝读取。

#### 2. 安装 Hook

在 `~/.claude/settings.json` 的 `hooks.PreToolUse` 数组中添加：

```json
{
  "matcher": "Read",
  "hooks": [{
    "type": "command",
    "command": "python3 /path/to/deepseek-vision-bridge/hook.py",
    "timeout": 40
  }]
}
```

#### 3. 安装 MCP Server（可选）

在 `~/.claude.json` 的 `mcpServers` 中添加：

```json
"ai-vision": {
  "command": "python3",
  "args": ["/path/to/deepseek-vision-bridge/mcp-server.py"]
}
```

#### 4. 重启 Claude Code

关闭并重新打开 Claude Code，配置生效。

</details>

---

## 支持的模型

### 模型对比

| 模型 | 速度 | 质量 | 中文 | 价格（估算） | 推荐 |
|------|------|------|------|-------------|------|
| **qwen-vl-plus** | ~2s | ★★★★☆ | ★★★★★ | ~¥3/百万 token | ⭐ **默认推荐** |
| qwen-vl-max | ~2s | ★★★★★ | ★★★★★ | ~¥8/百万 token | 高质量备选 |
| glm-4v-flash | ~3s | ★★★★☆ | ★★★★☆ | ~¥1/百万 token | 最便宜 |
| step-1v-8b | ~3s | ★★★★☆ | ★★★★☆ | ~¥2/百万 token | 性价比 |
| kimi-k2.6 | ~30s | ★★★★☆ | ★★★★☆ | ~¥4/百万 token | 慢但稳定 |
| glm-4v | ~5s | ★★★★★ | ★★★★☆ | ~¥5/百万 token | 高质量 |
| hunyuan-vision | ~4s | ★★★★☆ | ★★★★★ | ~¥3/百万 token | 腾讯生态 |
| yi-vision | ~3s | ★★★☆☆ | ★★★★☆ | ~¥2/百万 token | 轻量 |
| step-1v-32b | ~6s | ★★★★★ | ★★★★☆ | ~¥5/百万 token | 大模型 |

> 速度基于 1MB PNG 实测。Qwen-VL-Plus 是我们实测最快的模型（1.7 秒返回结果）。

### 默认模型链

按以下顺序依次尝试，第一个有 key 且调用成功的模型胜出：

```
qwen-vl-plus → qwen-vl-max → glm-4v-flash → step-1v-8b
→ kimi-k2.6 → step-1v-32b → glm-4v → hunyuan-vision → yi-vision
```

### 更换模型 / 调整优先级

编辑 `hook.py` 和 `mcp-server.py`，找到 `MODEL_ORDER` 列表，改顺序即可：

```python
MODEL_ORDER = [
    "glm-4v",          # 把智谱放第一位
    "qwen-vl-plus",    # 千问变备选
    "kimi-k2.6",       # Kimi 兜底
    # 不需要的直接删掉或注释
]
```

> 两个文件（hook.py 和 mcp-server.py）的 `MODEL_ORDER` 要保持一致。

### 添加新模型

任何兼容 OpenAI Chat Completions API 的视觉模型都可以加入。在 `PROVIDER_REGISTRY` 添加：

```python
PROVIDER_REGISTRY = {
    # ... 已有模型 ...
    "my-new-model": {
        "endpoint": "https://api.example.com/v1/chat/completions",
        "key_file": "myprovider",      # vision-keys.json 中的字段名
        "key_env": "MYPROVIDER_API_KEY", # 对应的环境变量
        "desc": "My custom vision model"
    },
}
```

然后在 `MODEL_ORDER` 中加入 `"my-new-model"`。

---

## API Key 获取方式

### 阿里云百炼（Qwen-VL）⭐ 推荐

1. 打开 [bailian.console.aliyun.com](https://bailian.console.aliyun.com)
2. 右上角头像 → **API-KEY 管理**
3. 创建新 Key → 格式如 `sk-xxxxxxxxxxxxxxxx`
4. 模型 ID：`qwen-vl-plus`（推荐）或 `qwen-vl-max`
5. 填入 `vision-keys.json` 的 `"qwen"` 字段

### 智谱 AI（GLM-4V）

1. 打开 [open.bigmodel.cn](https://open.bigmodel.cn)
2. 注册 → **API 密钥** → 创建新 Key
3. 格式如 `xxxxxxxxxxxxxxxx.xxxxxxxx`
4. 填入 `vision-keys.json` 的 `"zhipu"` 字段

### 阶跃星辰（Step-1V）

1. 打开 [platform.stepfun.com](https://platform.stepfun.com)
2. 注册 → **API Keys** → 创建
3. 填入 `vision-keys.json` 的 `"stepfun"` 字段

### Moonshot（Kimi K2.6）

1. 打开 [platform.moonshot.cn](https://platform.moonshot.cn)
2. 注册 → **API Keys** → 创建
3. 格式如 `sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx`
4. 填入 `vision-keys.json` 的 `"kimi"` 字段

### 腾讯混元（Hunyuan-Vision）

1. 打开 [console.cloud.tencent.com/hunyuan](https://console.cloud.tencent.com/hunyuan)
2. 开通服务 → **API Key 管理**
3. 填入 `vision-keys.json` 的 `"hunyuan"` 字段

### 零一万物（Yi-Vision）

1. 打开 [platform.lingyiwanwu.com](https://platform.lingyiwanwu.com)
2. 注册 → **API Keys**
3. 填入 `vision-keys.json` 的 `"yi"` 字段

---

## 工作原理

### Hook 模式（自动，推荐）

```
PreToolUse Hook (matcher: "Read")
    │
    ├─ 检测当前模型 → DeepSeek? 否 → 直通（零开销）
    │                       是 ↓
    ├─ 检测文件类型 → 非图片? → 直通
    │                   图片 ↓
    ├─ 读取图片 → Base64 编码
    ├─ 依次调用视觉模型（MODEL_ORDER）
    ├─ 第一个成功的模型返回文字描述
    ├─ 描述写入 /tmp/vision_desc_*.txt
    └─ 替换 file_path → 模型读到文字描述
```

### MCP Server 模式（显式调用）

```
模型主动调用: describe_image(file_path="/path/to/img.png")
    │
    └─ 同 Hook 的模型链逻辑 → 返回文字描述
```

Hook 是自动的（贴图即触发），MCP Server 是手动的（模型主动说"帮我描述这张图"）。建议两个都装。

---

## Hook 激活条件

Hook **只在以下条件同时满足时才激活**：

1. 当前模型是 DeepSeek（通过 `ANTHROPIC_BASE_URL` 或 `ANTHROPIC_MODEL` 环境变量判断）
2. Read 工具有效读取了一个图片文件（.png/.jpg/.gif/webp 等）

其他情况（Claude 模型、Kimi 模型、读取文本文件）Hook 直接放行，耗时 < 1ms。

---

## 项目结构

```
deepseek-vision-bridge/
├── README.md                  # 本文档
├── hook.py                    # PreToolUse Hook 脚本
├── mcp-server.py              # MCP Server 脚本
├── vision-keys.example.json   # API Key 模板（不含真实 key）
├── vision-keys.json           # 你的 API Key（gitignore，600 权限）
├── install.sh                 # 一键安装脚本
└── .gitignore                 # Git 忽略规则
```

---

## 常见问题

### 如何只用 Qwen，不尝试其他模型？

在 `MODEL_ORDER` 中只保留 `qwen-vl-plus` 和 `qwen-vl-max`：

```python
MODEL_ORDER = ["qwen-vl-plus", "qwen-vl-max"]
```

### 我的代理会干扰 API 调用吗？

脚本内部使用 `ProxyHandler({})` 绕过代理直连。如果你的网络必须通过代理才能访问外网，可以修改 `hook.py` 中的 `build_opener(urllib.request.ProxyHandler({}))` 去掉。

### 图片识别太慢怎么办？

检查 `MODEL_ORDER`，确保最快的模型排前面。Qwen-VL-Plus 实测 ~2 秒。如果图片很大（>1MB），考虑删除慢模型（如 kimi-k2.6 的 ~30s）。

### 怎么知道当前用的是哪个模型？

Hook 会静默运行。如果所有模型都失败，会返回 `[图片识别不可用]` 的占位消息。你可以临时编辑 hook.py 添加一行 `sys.stderr.write(f"Using {model}\n")` 来输出日志。

### 这个项目能用在中国大陆的服务器上吗？

可以。所有支持的模型 API 都在国内可直连（阿里云、智谱、阶跃星辰、Moonshot 等），不需要科学上网。

---

## License

MIT
