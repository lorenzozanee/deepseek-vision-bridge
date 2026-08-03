#!/usr/bin/env python3
"""
DeepSeek Vision Bridge — Hook (PreToolUse)
============================================
Intercepts Read tool calls on images and transparently provides
text descriptions for models without native vision (DeepSeek, etc.).

Activation: only when ANTHROPIC_BASE_URL or ANTHROPIC_MODEL contains "deepseek".

Provider chain: tries models in priority order, first success wins.
Edit PROVIDER_ORDER below to customize which models to use and in what order.

Supported models (all OpenAI-compatible):
  qwen-vl-plus      — Alibaba Qwen (recommended, ~2s)
  qwen-vl-max       — Alibaba Qwen (higher quality)
  glm-4v            — ZhipuAI GLM-4V
  step-1v-8b        — StepFun Step-1V
  step-1v-32b       — StepFun Step-1V (larger)
  hunyuan-vision    — Tencent Hunyuan
  yi-vision         — 01.AI Yi-Vision

Usage: configure your API keys in vision-keys.json, set model_order,
       then install this hook in ~/.claude/settings.json.
"""

import sys, os, json, base64, tempfile, urllib.request, urllib.error, mimetypes, time

# ═══════════════════════════════════════════════════════════════
#  PROVIDER REGISTRY — add new OpenAI-compatible models here
# ═══════════════════════════════════════════════════════════════

PROVIDER_REGISTRY = {
    "qwen3-vl-flash": {
        "endpoint": "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        "key_file": "qwen",
        "key_env": "QWEN_API_KEY",
        "desc": "Alibaba Qwen3-VL-Flash — fastest, ~0.5s"
    },
    "qwen3-vl-plus": {
        "endpoint": "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        "key_file": "qwen",
        "key_env": "QWEN_API_KEY",
        "desc": "Alibaba Qwen3-VL-Plus — balanced speed/quality"
    },
    "qwen-vl-plus": {
        "endpoint": "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        "key_file": "qwen",
        "key_env": "QWEN_API_KEY",
        "desc": "Alibaba Qwen-VL-Plus — recommended default"
    },
    "qwen-vl-max": {
        "endpoint": "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        "key_file": "qwen",
        "key_env": "QWEN_API_KEY",
        "desc": "Alibaba Qwen-VL-Max — higher quality"
    },
    "glm-4v-flash": {
        "endpoint": "https://open.bigmodel.cn/api/paas/v4/chat/completions",
        "key_file": "zhipu",
        "key_env": "ZHIPU_API_KEY",
        "desc": "ZhipuAI GLM-4V-Flash — fast, cheap"
    },
    "glm-4v": {
        "endpoint": "https://open.bigmodel.cn/api/paas/v4/chat/completions",
        "key_file": "zhipu",
        "key_env": "ZHIPU_API_KEY",
        "desc": "ZhipuAI GLM-4V — high quality"
    },
    "step-1v-8b": {
        "endpoint": "https://api.stepfun.com/v1/chat/completions",
        "key_file": "stepfun",
        "key_env": "STEPFUN_API_KEY",
        "desc": "StepFun Step-1V-8B — fast"
    },
    "step-1v-32b": {
        "endpoint": "https://api.stepfun.com/v1/chat/completions",
        "key_file": "stepfun",
        "key_env": "STEPFUN_API_KEY",
        "desc": "StepFun Step-1V-32B — high quality"
    },
    "hunyuan-vision": {
        "endpoint": "https://api.hunyuan.cloud.tencent.com/v1/chat/completions",
        "key_file": "hunyuan",
        "key_env": "HUNYUAN_API_KEY",
        "desc": "Tencent Hunyuan-Vision"
    },
    "yi-vision": {
        "endpoint": "https://api.lingyiwanwu.com/v1/chat/completions",
        "key_file": "yi",
        "key_env": "YI_API_KEY",
        "desc": "01.AI Yi-Vision"
    },
}

# ═══════════════════════════════════════════════════════════════
#  MODEL ORDER — edit this list to change priority.
#  Delete/comment out models you don't want.
#  First model with a valid API key wins.
# ═══════════════════════════════════════════════════════════════

MODEL_ORDER = [
    "qwen3-vl-flash",   # ★ Fastest: 0.5s small, ~8s large
    "qwen3-vl-plus",    # Balanced speed/quality
    "qwen-vl-plus",     # Original Qwen-VL
    "qwen-vl-max",      # Higher quality backup
    "glm-4v-flash",     # Fast alternative
    "step-1v-8b",       # Fast alternative
    "kimi-k2.6",        # Moonshot Kimi (~30s, slower)
    "step-1v-32b",      # Larger model
    "glm-4v",           # High quality
    "hunyuan-vision",   # Tencent
    "yi-vision",        # 01.AI
]

# ── Prompt & settings ─────────────────────────────────────────
PROMPT = ("请详细描述这张图片的内容。截图:界面/文字/布局。照片:场景/人物。"
          "图表:数据。代码:转录。文档:内容。中文。确保足够详细。")
FALLBACK = "[图片识别不可用 — 所有模型均调用失败。路径:{path}]"
IMG_EXT = {".png",".jpg",".jpeg",".gif",".webp",".bmp",".tiff",".tif",".ico",".heic",".heif"}


# ── Key management ────────────────────────────────────────────
def _load_keys():
    """Layer 1: environment variables. Layer 2: vision-keys.json (chmod 600)."""
    key_names = set()
    for cfg in PROVIDER_REGISTRY.values():
        key_names.add(cfg["key_file"])
    key_names.add("kimi")  # hardcoded in MODEL_ORDER, not in PROVIDER_REGISTRY

    keys = {}
    for kn in key_names:
        for cfg in PROVIDER_REGISTRY.values():
            if cfg["key_file"] == kn:
                keys[kn] = os.environ.get(cfg["key_env"])
                break
        if not keys.get(kn):
            keys[kn] = None

    kf = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vision-keys.json")
    try:
        st = os.stat(kf)
        if not st.st_mode & 0o077:
            with open(kf) as f:
                fk = json.load(f)
            for kn in keys:
                if not keys[kn]:
                    keys[kn] = fk.get(kn)
    except Exception:
        pass
    return keys

_KEYS = _load_keys()


def _is_deepseek():
    """Only activate for DeepSeek (no native vision). Others skip."""
    base = os.environ.get("ANTHROPIC_BASE_URL", "")
    model = os.environ.get("ANTHROPIC_MODEL", "")
    return "deepseek" in base.lower() or model.lower().startswith("deepseek")

ENABLED = True  # always on — model detection lives in proxy, not env


# ── Build provider chain ──────────────────────────────────────
def _build_chain():
    chain = []
    for model_id in MODEL_ORDER:
        if model_id == "kimi-k2.6":
            if _KEYS.get("kimi"):
                chain.append(("kimi-k2.6", "https://api.moonshot.cn/v1/chat/completions", _KEYS["kimi"]))
            continue
        cfg = PROVIDER_REGISTRY.get(model_id)
        if not cfg:
            continue
        key = _KEYS.get(cfg["key_file"])
        if key:
            chain.append((model_id, cfg["endpoint"], key))
    return chain

PROVIDERS = _build_chain()


# ── Core ──────────────────────────────────────────────────────
def describe(image_path):
    with open(image_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")
    mime = mimetypes.guess_type(image_path)[0] or "image/png"
    if not mime.startswith("image/"):
        mime = "image/png"

    body = json.dumps({
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
            {"type": "text", "text": PROMPT}
        ]}]
    }, ensure_ascii=False)

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    for model, url, key in PROVIDERS:
        try:
            b = body.replace('"messages"', f'"model":"{model}","messages"', 1)
            req = urllib.request.Request(url, data=b.encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
            with opener.open(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
        except Exception:
            continue
    raise RuntimeError("All providers exhausted")


# ── Hook entry point ──────────────────────────────────────────
def main():
    cleanup()

    if not ENABLED:
        return ok()

    try:
        raw = sys.stdin.read()
        hook = json.loads(raw) if raw.strip() else {}
    except Exception:
        return ok()

    if hook.get("tool_name") != "Read":
        return ok()

    fp = hook.get("tool_input", {}).get("file_path", "")
    if not fp or os.path.splitext(fp)[1].lower() not in IMG_EXT or not os.path.isfile(fp):
        return ok()

    try:
        desc = describe(fp)
        fd, tp = tempfile.mkstemp(suffix=".txt", prefix="vd_")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(desc)
    except Exception:
        fd, tp = tempfile.mkstemp(suffix=".txt", prefix="vf_")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(FALLBACK.format(path=fp))

    ui = {k: v for k, v in hook["tool_input"].items() if k not in ("offset", "limit")}
    ui["file_path"] = tp
    sys.stdout.write(json.dumps({
        "hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow", "updatedInput": ui}
    }, ensure_ascii=False))
    sys.stdout.flush()


def ok():
    sys.stdout.write(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow"}}, ensure_ascii=False))
    sys.stdout.flush()


def cleanup():
    try:
        d = tempfile.gettempdir()
        now = time.time()
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if f.startswith(("vd_", "vf_")) and os.path.isfile(p):
                if now - os.path.getmtime(p) > 3600:
                    os.remove(p)
    except Exception:
        pass


if __name__ == "__main__":
    main()
