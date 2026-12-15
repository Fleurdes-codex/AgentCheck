# AgentCheck · 电商智能客服自动化测试

当客服说“已退 99.01 元”，账本里究竟写入了多少？AgentCheck 用模拟订单复现电商售后流程，逐轮核对客服动作、工具调用和 SQLite 账本。下图展示一项故障注入实验。客服回复的金额正确，实际入账却少了 1 分。

项目用 Python、pytest 和 Playwright 实现。默认使用本地中文意图分类器和对话状态机，运行演示无需密钥。

[测试计划](docs/test-plan.md) · [缺陷与修复](docs/defects.md) · [用例清单](report/cases.csv) · [自动化测试](tests/) · [可选的大模型评测](#接入本地大模型)

![故障注入场景中的退款尾差](docs/overview.png)

## 三分钟复现

1. 下载后打开 [report/index.html](report/index.html)，可离线交互。GitHub 的文件页展示源码，下载后用浏览器打开。
2. 在“故障注入”选择“丢弃金额尾数”，查看 TX03 第二轮。回复和结构化金额均为 9901 分，SQL 查询却读出 9900 分。
3. 切到“业务回归”，搜索 TX03 查看正常结果。再搜索 NL01，对比疑问句与明确确认。切到“意图评测”，筛选误判。
4. 使用 Python 3.11+ 重跑。Windows 可双击 `demo.cmd`，或在项目根目录执行下方命令。生成报告只使用标准库。

```bash
python evaluate.py
```

脚本刷新 report 下的 HTML、JSON 和 CSV。写入其他目录可用 `python evaluate.py --out build`。基线场景失败或存在未检出的注入故障时，退出码为 1。JUnit 由独立的 pytest 命令生成。

## 实验结果

| 范围 | 本次结果 | 解释 |
| --- | --- | --- |
| 业务回归 | 32 个场景、65 轮全部通过 | 每轮独立检查动作、调用顺序、金额和逐笔账本 |
| 故障注入 | 5/5 被检出 | 5 种专门设计的业务变体，每个变体独立重跑全部场景 |
| 原始意图分类 | 18/24 命中 | 固定小样本测得 75%，包含 6 个误判 |
| 并发确认 | 12 个请求，1 笔入账 | 本机单进程 HTTP 服务，同一订单重复确认 |
| pytest | 66 项通过 | 场景和评测逻辑 41、HTTP 17、浏览器 5、模型接口适配器 3 |

业务场景已包含在 pytest 数量中，各行不可相加。浏览器测试针对报告交互。评测适配器使用 HTTP 替身，离线业务客服使用字符级 TF-IDF 最近邻分类与确定性状态机。所有金额为模拟整数分。

- [逐轮测试用例与执行结果](report/cases.csv) · [评测数据](report/results.json) · [JUnit 结果](report/junit.xml)
- [测试计划与执行报告](docs/test-plan.md) · [缺陷单及修复验证](docs/defects.md) · [修复前原始输出](docs/before.json)
- [Postman 请求集合](docs/AgentCheck.postman_collection.json) · [持续集成配置](.github/workflows/tests.yml)

## 自动化测试

在包含 README 的目录中使用 Python 3.11 及以上版本，推荐 3.12。创建虚拟环境后使用其中的解释器。

```powershell
# Windows，假设 python 已指向所需版本
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m pytest -q --junitxml=test-results/junit.xml
```

Windows 默认使用本机 Edge。未安装 Edge 时用虚拟环境执行 `python -m playwright install chromium` 并设置环境变量 BROWSER_CHANNEL 为 chromium。只跑非界面测试可附加 `-m "not ui"`，仍需安装测试依赖。

```bash
# Linux
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-test.txt
python -m playwright install --with-deps chromium
python -m pytest -q --junitxml=test-results/junit.xml
```

用例或逻辑变更后，先从干净版本运行测试，再运行 `python evaluate.py --out build` 比较两份 results.json。确认变更符合预期后执行 `python evaluate.py` 更新快照。CI 在单独的 build 目录生成报告，校验仓库快照并上传结果。工作流需要推送至 GitHub 后触发。

## 手工接口复现

在新终端执行 `python -m agent.api`，仅在本机 127.0.0.1:8765 监听。将 docs 里的集合导入 Postman，按 01 至 06 顺序执行。每次整套执行前重启服务清空内存账本。按 Ctrl+C 停止。

| 方法和路径 | 请求示例 | 预期 |
| --- | --- | --- |
| POST /chat | `{"session":"demo","order":"A02","text":"我要退款"}` | quote，调用 lookup |
| POST /chat | `{"session":"demo","order":"A02","text":"确认退款"}` | refunded，调用 lookup 和 refund |
| GET /ledger | 无 | `[["A02",9901]]` |

POST 请求使用 application/json。HTTP 200 表示已处理，业务结果由 action 判断。无效输入、未知路径、错误媒体类型分别返回 400、404、415。仅限本地实验，服务不提供真实用户认证或支付功能。

## 接入本地大模型

如果本机已运行支持 `POST /v1/chat/completions` 的无鉴权本地推理服务，用实际模型名和端口替换示例参数。

```bash
python model_eval.py --model YOUR_LOCAL_MODEL --port 11434 --repeats 3
```

程序仅向 127.0.0.1 发送 24 条预设语句，每条独立提问三次。结果保存到 report/model-results.json，包含每次输出、准确率、一致率、格式错误和服务错误。只接受 track、refund、policy、clarify 四个标签。输入标签不会透露给模型。错误和非法输出计入分母。首条样本全部请求失败时提前终止，本次无输出，勿复用旧结果。此实验仅测意图分类，不会调用退款服务。仓库没有真实大模型跑分。

## 源码导航

- `agent/intent.py` 维护训练短句、相似度和拒识阈值。
- `agent/service.py` 实现订单状态、会话隔离、查询和记账工具、五种实验故障。
- `scenarios.py` 独立编写业务预期与分类样本。新增用例需要定义输入及每轮期望动作和金额。
- `evaluate.py` 独立累计预期账本，读取实际数据库逐轮比对，生成离线报告。
- `view.html` 为报告模板，查看成品请打开 `report/index.html`。
- `tests/` 包含业务、接口、浏览器和可选评测服务的契约测试。
