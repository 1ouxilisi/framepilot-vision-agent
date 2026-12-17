# Dify 导入说明

`vision-chat.dsl.yml` 是一个 Dify 0.3.0 DSL（`advanced-chat`）工作流：开始（`sys.query` + `sys.files`）→ 视觉 LLM → 直接回复。

`vision-chat.ollama-qwen3vl.dsl.yml` 是适配本地 Ollama 的版本：LLM 节点已指向 `langgenius/ollama/ollama` + `qwen3-vl:4b`，并强化了文字/数字逐字核对提示。

## 导入

1. Dify 控制台 → 工作室（Studio）→ **导入 DSL 文件** → 选择 `vision-chat.dsl.yml`。
2. 打开「视觉问答」LLM 节点，把模型改为你环境里已配置的视觉模型（例如 OpenAI 兼容 provider 下的 `Qwen/Qwen3-VL-8B-Instruct`）。
3. 确认 LLM 节点的 **Vision** 已开启，变量选择为 `sys / files`（Chatflow 文件上传系统变量）。
4. 点击「预览」上传 `assets/samples/qa_price.png`，提问「这瓶精华液多少钱？」验证。

## 客服知识库版本（Dify 界面加 2 个节点即可）

在开始和 LLM 之间加「知识检索」节点，绑定客服知识库；LLM 的 `context` 打开并选知识检索输出，系统提示词加一条：`优先依据知识库；知识库没有答案时回复「资料中未提及」。`

Dify 的 DSL 版本随平台升级可能变化；若导入时提示字段不兼容，按上面的三节点结构在界面重建，耗时约 2 分钟。

## 本地 Dify 实测记录（2026-12-17）

- 环境：自部署 Dify 1.16.1（Docker Compose，WSL2 Ubuntu 24.04）+ Ollama 插件 1.0.4 + `qwen3-vl:4b`（Vision 已开启）。
- 导入 `vision-chat.ollama-qwen3vl.dsl.yml`，LLM 节点显示 `qwen3-vl:4b / CHAT`；Ollama 凭据的基础 URL 使用 Dify 容器可达的宿主机地址，上下文长度 8192，最大 token 4096。
- 在「预览」上传 `assets/samples/qa_price.png` 实测：
  - 问「这瓶精华液的规格和价格是多少？」→ 答「这瓶精华液的规格是30ml，价格是¥199。 图上依据：规格处明确标注“规格：30ml”，新品价处明确标注“新品价：¥199”。」
  - 问「这瓶精华液的保质期是多久？」→ 答「图中未显示」。
- 备注：先用 `qwen2.5vl:3b` 时把规格 `30ml` 误读为 `330ml`，切换 `qwen3-vl:4b` 后通过；该模型会在 Dify 中显示可折叠的思考过程。