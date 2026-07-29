# Knowledge Base

基于 Vue 3、FastAPI、PostgreSQL、Chroma、OpenAI/Ollama 和 PaddleOCR 的知识库项目骨架。

## 配置

根目录 `.env` 是系统唯一运行配置源，后端、Vite、前端公开配置和管理脚本均从该文件读取。首次运行：

```bash
cp .env.example .env
```

`.env.example` 包含完整配置项但不包含真实密码或密钥。缺少必填配置时系统会直接报错，不会使用代码内默认值。

## 目录

```text
backend/       FastAPI API 与外部服务适配
frontend/      Vue 3 管理界面
data/chroma/   Chroma 本地持久化数据（不提交 Git）
docs/          设计、开发和操作文档
```

## 后端启动

项目使用现有 Conda `py312` 环境：

```bash
conda activate py312
pip install -r backend/requirements.txt
cp .env.example .env
uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

接口文档：<http://127.0.0.1:8000/docs>

PostgreSQL 默认连接 `localhost:5433`。请根据本机数据库名称、用户名和密码修改 `.env` 中的 `DATABASE_URL`。

首次启动或模型变化后执行数据库迁移：

```bash
conda run -n py312 alembic upgrade head
```

查看迁移状态：

```bash
conda run -n py312 alembic current
```

也可以统一使用迁移脚本：

```bash
./scripts/migrate.sh
./scripts/migrate.sh create "变更说明"
./scripts/migrate.sh check
./scripts/migrate.sh sql base:head
```

无参数执行会将数据库升级到 `head`，并检查模型与迁移是否一致。生成新迁移后应先检查迁移文件，再执行无参数命令应用变更。

## 一键管理

完成首次依赖安装和 `.env` 配置后，可以在项目根目录运行：

```bash
./scripts/startup.sh
./scripts/stop.sh
./scripts/restart.sh
```

PID 和运行日志保存在 `.runtime/`，该目录不会提交到 Git。

## 前端启动

```bash
cd frontend
npm install
npm run dev
```

前端地址：<http://127.0.0.1:5173>

文档页面：<http://127.0.0.1:5173/documents>

当前上传流程只保存原始文件和数据库元数据，不执行 OCR、切片或向量化。

## LLM 协议

在 `.env` 中使用 `LLM_PROVIDER=openai` 或 `LLM_PROVIDER=ollama` 切换协议。OpenAI 兼容服务通过 `OPENAI_BASE_URL` 接入，Ollama 使用原生 `/api/chat` 接口。
