# Pilot Agent 基线测评

从 PowerShell 的项目根目录运行，每行独立执行一次。批量命令依次执行五题，请按实验需求选择单题或批量运行。

```powershell
wsl -d Ubuntu -- /home/river/.local/share/uv/tools/harbor/bin/python scripts/run_benchmark.py ENV-001
wsl -d Ubuntu -- /home/river/.local/share/uv/tools/harbor/bin/python scripts/run_benchmark.py ENV-002
wsl -d Ubuntu -- /home/river/.local/share/uv/tools/harbor/bin/python scripts/run_benchmark.py ENV-003
wsl -d Ubuntu -- /home/river/.local/share/uv/tools/harbor/bin/python scripts/run_benchmark.py ENV-004
wsl -d Ubuntu -- /home/river/.local/share/uv/tools/harbor/bin/python scripts/run_benchmark.py ENV-005
wsl -d Ubuntu -- /home/river/.local/share/uv/tools/harbor/bin/python scripts/run_benchmark.py all
```

启动器读取 WSL 中的 `DEEPSEEK_BASE_URL` 和 `DEEPSEEK_API_KEY`。缺少时提示输入支持 `deepseek-flash` 的 OpenAI 兼容 HTTPS 基地址及对应 API Key。地址填写服务基地址，例如供应商要求以 `/v1` 结尾时请保留该路径。密钥输入无回显，不写入任务文件。模型 ID 固定为 `deepseek-flash`，Pi 使用 OpenAI Chat Completions 接口，thinking 设为 off。端点实际支持的模型版本由供应商决定，返回的模型标识可在原始会话中查看。

Harbor 0.26.0 为每题启动一个新 Docker 容器和 Pi 会话，每题一次，串行执行，Agent 执行时限为 1200 秒。暂存的 Dockerfile 使用现有本地镜像提供的 Node 24.14.1 和普通 Pi 0.84.3，Harbor 使用 `skip_install=true`。暂存任务保留原始故障脚本和正式评分逻辑。运行产物按时间戳保存在 `results/baseline/`，其中控制台日志与 Harbor 作业目录并列。每题目录含原始 Pi 输出、会话及 ATIF 轨迹、Harbor 结果、评分输出。作业汇总记录执行时长、工具次数、可用的 token 统计、Reward 和子测试结果。缺失数据保留为空。先依据 Harbor 异常和 Pi 报错区分执行中断、模型错误和业务验收失败，再根据原始日志复核。密钥按环境变量传递，控制台及落盘结果会做脱敏。

## 隔离边界

宿主机在 WSL 临时目录中调用 Harbor。环境构建上下文按文件名单复制，不含健康源码工作区、解法、题目元数据、项目日志或隐藏测试。故障脚本只进入 Docker 中间阶段，最终镜像仅继承注入后的文件系统，并复制 Pi 和 Node 运行文件。测试保留在宿主侧，Harbor 在 Agent 退出后才上传并执行。Docker 日志目录用于收集本次试验数据，项目根目录及其他任务数据不作为容器挂载。试验保留 root 管理权限以支持原定修复任务。共享验证模式对蓄意篡改容器解释器或后台进程的 Agent 无法提供强隔离，结果适用于遵守任务约束的基线测评。

离线检查命令追加 `--check`。它以无效模型端点验证 Harbor 参数，在禁网容器内构建与检查故障镜像，并借助 Harbor 的空操作适配器验证评分输出。它不调用模型接口。
