# AI Vision — 图片即时处理规则

## 硬规则

收到任何图片（包括用户粘贴、截图路径、image-cache 路径、[Image #N] 标记）时：

1. **不思考** — 不要想"这是什么图片"、"要不要描述"
2. **直接调用** `mcp__ai-vision__describe_image`，传入图片的文件路径
3. **不输出任何前置文字**（如"让我看看这张图片"）— 直接调工具
4. 拿到描述结果后，再根据用户的问题组织回复

## 为什么

- effortLevel xhigh 会造成每步行动前 8-10s 的思考延迟
- 图片 → ai-vision 是确定性路径，不需要推理决策
- 这个延迟对用户体验是纯粹浪费

## 安装

```bash
mkdir -p ~/.claude/rules/common
cp ai-vision.md ~/.claude/rules/common/
```

## 关联项目

此规则文件是 [deepseek-vision-bridge](https://github.com/lorenzozanee/deepseek-vision-bridge) 项目的一部分。

## 唯一例外

用户明确说"不要识别图片"或"忽略这张图"时才跳过。
