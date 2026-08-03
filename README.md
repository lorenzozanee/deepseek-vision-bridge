# DeepSeek Vision Bridge

> 让 DeepSeek 拥有图片识别能力 — Claude Code Hook + MCP Server + 零思考规则

## 这是什么

一个为 Claude Code 设计的 **Hook + MCP Server + Rules 三层方案**。当你使用 DeepSeek 等不具备视觉能力的模型时，自动拦截图片读取请求，调用第三方视觉模型（Qwen-VL、GLM-4V、Kimi K2.6 等）生成中文文字描述，透明传回 — **模型以为自己"看"了图，实际读到的是文字描述**。

### 数据流

```
你贴图 → Claude Code 缓存图片 → Read 工具被调用
       → ai-vision-hook.py 拦截
       → 调用视觉模型 API（按优先级依次尝试）
       → 返回中文描述 → 写入临时 .txt
       → DeepSeek 收到文字描述（对用户完全透明）

或者：

你贴图 → 模型直接用 MCP 调用 describe_image 工具
       → 同样走视觉模型链 → 返回描述
```

### 为什么需要它

| 模型 | 原生图片识别 |
|------|------------|
| Claude (Sonnet/Opus/Haiku) | ✅ 自带 |
| DeepSeek V4 / V3 | ❌ 不支持 |
| Kimi K2.6 | ✅ 自带 |
| Qwen-Max | ✅ 自带 |

这个项目就是为 **DeepSeek 用户**准备的。Hook 自动检测模型类型，非 DeepSeek 自动跳过。

## 项目结构

```
deepseek-vision-bridge/
├── README.md                  # 本文档
├── hook.py                    # PreToolUse Hook — 自动拦截 Read 图片
├── mcp-server.py              # MCP Server — 提供 describe_image 工具
├── vision-keys.example.json   # API Key 模板
├── vision-keys.json           # 你的 API Key（gitignored，需 chmod 600）
├── ai-vision.md               # Claude Code 规则 — 图片即调、零思考
└── .gitignore
```

## 三层架构

### 1. Hook（hook.py）— 自动拦截

- 注册到 `~/.claude/settings.json` → `hooks.PreToolUse`，matcher: `Read`
- 检测当前模型是否为 DeepSeek，非 DeepSeek 直通（<1ms）
- 检测文件是否为图片（10+ 格式）
- 图片 → 调用视觉 API → 写入临时 .txt → 替换 file_path
- **全自动，贴图即触发，无需手动调用**

### 2. MCP Server（mcp-server.py）— 显式工具

- 注册到 `~/.claude.json` → `mcpServers`，提供 `describe_image` 工具
- 模型主动调用：`describe_image(file_path="/path/to/img.png")`
- 图片 > 1024px 自动 resize 加速
- 同样走 provider 链

### 3. 规则文件（ai-vision.md）— 零思考规则

- 放到 `~/.claude/rules/common/ai-vision.md`
- 告诉模型：收到图片 → **不思考** → 直接调 `mcp__ai-vision__describe_image`
- 应对 `effortLevel: "xhigh"` 产生的 8-10s 思考延迟

## 快速开始

### 1. 克隆 & 配置 API Key

```bash
git clone https://github.com/lorenzozanee/deepseek-vision-bridge.git
cd deepseek-vision-bridge
cp vision-keys.example.json vision-keys.json
chmod 600 vision-keys.json
```

编辑 `vision-keys.json`，至少填一个 key：

```json
{
  "qwen": "sk-your-alibaba-key",
  "zhipu": "your-zhipu-key",
  "stepfun": "sk-your-stepfun-key",
  "hunyuan": "sk-your-hunyuan-key",
  "yi": "your-yi-key",
  "kimi": "sk-your-moonshot-key"
}
```

> 密钥文件必须 chmod 600，脚本会强制检查权限，权限过宽会拒绝读取。

### 2. 安装 Hook

在 `~/.claude/settings.json` → `hooks.PreToolUse` 添加：

```json
{
  "matcher": "Read",
  "hooks": [{
    "type": "command",
    "command": "python3 /path/to/deepseek-vision-bridge/hook.py",
    "timeout": 30
  }]
}
```

### 3. 安装 MCP Server

在 `~/.claude.json` → `mcpServers` 添加：

```json
"ai-vision": {
  "command": "python3",
  "args": ["/path/to/deepseek-vision-bridge/mcp-server.py"]
}
```

### 4. 安装零思考规则

将 `ai-vision.md` 复制到全局规则目录：

```bash
mkdir -p ~/.claude/rules/common
cp ai-vision.md ~/.claude/rules/common/
```

### 5. 重启 Claude Code

关闭并重新打开，生效。

## 支持模型

### 全部模型

| 模型 | 速度 | 中文质量 | 推荐 |
|------|------|---------|------|
| **qwen3-vl-flash** | ~0.5s | ★★★★☆ | ⭐ **最快** |
| qwen3-vl-plus | ~1s | ★★★★★ | 速度/质量平衡 |
| qwen-vl-plus | ~2s | ★★★★★ | 经典稳定 |
| qwen-vl-max | ~2s | ★★★★★ | 最高质量 |
| glm-4v-flash | ~3s | ★★★★☆ | 便宜 |
| step-1v-8b | ~3s | ★★★★☆ | 性价比 |
| kimi-k2.6 | ~30s | ★★★★☆ | 最慢，兜底 |
| step-1v-32b | ~6s | ★★★★★ | 大模型 |
| glm-4v | ~5s | ★★★★☆ | 高质量 |
| hunyuan-vision | ~4s | ★★★★★ | 腾讯生态 |
| yi-vision | ~3s | ★★★★☆ | 轻量 |

### 默认调用链

```
qwen3-vl-flash → qwen3-vl-plus → qwen-vl-plus → qwen-vl-max
→ glm-4v-flash → step-1v-8b → kimi-k2.6
→ step-1v-32b → glm-4v → hunyuan-vision → yi-vision
```

第一个有 key 且调用成功的模型胜出。

### 自定模型优先级

编辑 `hook.py` 和 `mcp-server.py` 中的 `MODEL_ORDER` 列表：

```python
MODEL_ORDER = [
    "glm-4v",          # 我只要智谱
    "qwen-vl-plus",    # 千问备选
    # 其他的删掉/注释
]
```

> 两个文件的 `MODEL_ORDER` 必须保持一致。

### 添加新模型

在 `PROVIDER_REGISTRY` 中加入任何 OpenAI-compatible 的视觉模型：

```python
PROVIDER_REGISTRY = {
    # ...已有模型...
    "my-model": {
        "endpoint": "https://api.example.com/v1/chat/completions",
        "key_file": "myprovider",       # vision-keys.json 中的字段名
        "key_env": "MYPROVIDER_API_KEY", # 环境变量名
    },
}
```

再在 `MODEL_ORDER` 中加入 `"my-model"`。

## API Key 获取

### 阿里云百炼（Qwen-VL）⭐ 推荐

1. 打开 [bailian.console.aliyun.com](https://bailian.console.aliyun.com)
2. 右上角 → **API-KEY 管理** → 创建
3. 填入 `vision-keys.json` → `"qwen"`

### 智谱 AI（GLM-4V）

1. 打开 [open.bigmodel.cn](https://open.bigmodel.cn)
2. **API 密钥** → 创建
3. 填入 `vision-keys.json` → `"zhipu"`

### 阶跃星辰（Step-1V）

1. 打开 [platform.stepfun.com](https://platform.stepfun.com)
2. **API Keys** → 创建
3. 填入 `vision-keys.json` → `"stepfun"`

### Moonshot（Kimi K2.6）

1. 打开 [platform.moonshot.cn](https://platform.moonshot.cn)
2. **API Keys** → 创建
3. 填入 `vision-keys.json` → `"kimi"`

### 腾讯混元（Hunyuan-Vision）

1. 打开 [console.cloud.tencent.com/hunyuan](https://console.cloud.tencent.com/hunyuan)
2. **API Key 管理**
3. 填入 `vision-keys.json` → `"hunyuan"`

### 零一万物（Yi-Vision）

1. 打开 [platform.lingyiwanwu.com](https://platform.lingyiwanwu.com)
2. **API Keys**
3. 填入 `vision-keys.json` → `"yi"`

## 调试

### Hook 是否生效

所有模型都失败时，Hook 返回占位文本：
```
[图片识别不可用 — 所有模型均调用失败。路径:/path/to/img]
```

可在 `hook.py` 中加一行 stderr 日志来看当前用的模型：

```python
# 在 describe() 函数的 try 块里加：
sys.stderr.write(f"Vision: trying {model}\n")
```

### 代理问题

脚本默认使用 `ProxyHandler({})` 直连。如果你的网络必须走代理，去掉这个 Handler。

### 中国大陆用户

所有模型 API 均在国内可直连，不需要科学上网。

## License

MIT
