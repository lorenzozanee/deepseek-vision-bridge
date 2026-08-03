#!/usr/bin/env python3
"""
DeepSeek Vision Bridge — MCP Server
======================================
Provides the `describe_image` tool for Claude Code models to call explicitly.

Same provider chain as hook.py — configure vision-keys.json to add models.
"""

import sys, os, json, base64, urllib.request, urllib.error, mimetypes

# ═══════════════════════════════════════════════════════════════
#  PROVIDER REGISTRY — keep in sync with hook.py
# ═══════════════════════════════════════════════════════════════

PROVIDER_REGISTRY = {
    "qwen3-vl-flash": {
        "endpoint": "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        "key_file": "qwen",
        "key_env": "QWEN_API_KEY",
    },
    "qwen3-vl-plus": {
        "endpoint": "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        "key_file": "qwen",
        "key_env": "QWEN_API_KEY",
    },
    "qwen-vl-plus": {
        "endpoint": "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        "key_file": "qwen",
        "key_env": "QWEN_API_KEY",
    },
    "qwen-vl-max": {
        "endpoint": "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        "key_file": "qwen",
        "key_env": "QWEN_API_KEY",
    },
    "glm-4v-flash": {
        "endpoint": "https://open.bigmodel.cn/api/paas/v4/chat/completions",
        "key_file": "zhipu",
        "key_env": "ZHIPU_API_KEY",
    },
    "glm-4v": {
        "endpoint": "https://open.bigmodel.cn/api/paas/v4/chat/completions",
        "key_file": "zhipu",
        "key_env": "ZHIPU_API_KEY",
    },
    "step-1v-8b": {
        "endpoint": "https://api.stepfun.com/v1/chat/completions",
        "key_file": "stepfun",
        "key_env": "STEPFUN_API_KEY",
    },
    "step-1v-32b": {
        "endpoint": "https://api.stepfun.com/v1/chat/completions",
        "key_file": "stepfun",
        "key_env": "STEPFUN_API_KEY",
    },
    "hunyuan-vision": {
        "endpoint": "https://api.hunyuan.cloud.tencent.com/v1/chat/completions",
        "key_file": "hunyuan",
        "key_env": "HUNYUAN_API_KEY",
    },
    "yi-vision": {
        "endpoint": "https://api.lingyiwanwu.com/v1/chat/completions",
        "key_file": "yi",
        "key_env": "YI_API_KEY",
    },
}

MODEL_ORDER = [
    "qwen3-vl-flash",
    "qwen3-vl-plus",
    "qwen-vl-plus",
    "qwen-vl-max",
    "glm-4v-flash",
    "step-1v-8b",
    "kimi-k2.6",
    "step-1v-32b",
    "glm-4v",
    "hunyuan-vision",
    "yi-vision",
]

PROMPT = "详细描述这张图片。中文。截图:界面/文字。照片:场景/人物。图表:数据。代码:转录。文档:内容。"


# ── Key management ────────────────────────────────────────────
def _load_keys():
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
def describe_image(image_path):
    if not os.path.isfile(image_path):
        return f"Error: file not found: {image_path}"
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
    return "All vision providers unavailable."


# ── MCP protocol ──────────────────────────────────────────────
def send_response(rid, result):
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": rid, "result": result}, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def send_error(rid, code, msg):
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": msg}}, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle_request(req):
    rid = req.get("id")
    m = req.get("method", "")
    p = req.get("params", {})
    if m == "initialize":
        return send_response(rid, {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "deepseek-vision-bridge", "version": "1.0.0"}})
    elif m == "notifications/initialized":
        return
    elif m == "tools/list":
        return send_response(rid, {"tools": [{"name": "describe_image", "description": "Describe image: Qwen3-VL flash then plus, Qwen-VL, GLM-4V, Step-1V, Kimi K2.6, Hunyuan, Yi. Returns detailed Chinese description.", "inputSchema": {"type": "object", "properties": {"file_path": {"type": "string", "description": "Absolute path to image file"}}, "required": ["file_path"]}}]})
    elif m == "tools/call":
        tn = p.get("name", "")
        if tn == "describe_image":
            fp = p.get("arguments", {}).get("file_path", "")
            return send_response(rid, {"content": [{"type": "text", "text": describe_image(fp)}]})
        return send_error(rid, -32601, f"Unknown: {tn}")
    elif m == "ping":
        return send_response(rid, {})
    return send_error(rid, -32601, f"Unknown: {m}")


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            handle_request(json.loads(line))
        except json.JSONDecodeError:
            continue
        except Exception as e:
            send_error(None, -32603, str(e))


if __name__ == "__main__":
    main()
