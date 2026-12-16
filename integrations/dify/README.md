# Dify 导入说明

`vision-chat.dsl.yml` 是一个 Dify 0.3.0 DSL（`advanced-chat`）工作流：开始（`sys.query` + `sys.files`）→ 视觉 LLM → 直接回复。

## 导入

1. Dify 控制台 → 工作室（Studio）→ **导入 DSL 文件** → 选择 `vision-chat.dsl.yml`。
2. 打开「视觉问答」LLM 节点，把模型改为你环境里已配置的视觉模型（例如 OpenAI 兼容 provider 下的 `Qwen/Qwen3-VL-8B-Instruct`）。
3. 确认 LLM 节点的 **Vision** 已开启，变量选择为 `sys / files`（Chatflow 文件上传系统变量）。
4. 点击「预览」上传 `assets/samples/qa_price.png`，提问「这瓶精华液多少钱？」验证。

## 客服知识库版本（Dify 界面加 2 个节点即可）

在开始和 LLM 之间加「知识检索」节点，绑定客服知识库；LLM 的 `context` 打开并选知识检索输出，系统提示词加一条：`优先依据知识库；知识库没有答案时回复「资料中未提及」。`

Dify 的 DSL 版本随平台升级可能变化；若导入时提示字段不兼容，按上面的三节点结构在界面重建，耗时约 2 分钟。