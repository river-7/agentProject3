# EnvRepair-Bench 组员出题指南

第一次接手项目，先在自己的电脑上跑通健康基准和 ENV-001。之后认领一个题号，写下故障前后能观察到的差异，再动手改容器。下文以 Windows 11、PowerShell 和 Docker Desktop 为例，命令都从项目根目录执行。

## 1. 按分工准备环境

| 用途 | 需要准备 | 验证方式 |
| --- | --- | --- |
| 出题和 Docker 质检 | WSL 2、Ubuntu、Docker Desktop 的 Linux 容器和 BuildKit，目标平台 linux/amd64 | Docker 客户端能连接服务端 |
| 运行宿主机脚本 | Python 3.9+，新装建议 3.12。团队协作用 Git | 当前质检脚本使用标准库 |
| Flaskr 业务与测试 | 容器内 Python 3.11、Flask 3.2.0.dev0、Flaskr 1.0.0、pytest 8.4.1 等 | Dockerfile 从固定源码和本地 wheel 安装 |
| Harbor 接入与预检 | Ubuntu 中的 Python 3.11+、Harbor 0.26.0、Docker Compose、团队 Pi 缓存镜像 | 见第 6 节 |
| 正式盲测 | 由负责测评的组员准备端点和密钥 | 出题和三阶段质检无需密钥 |

**新电脑安装顺序**

1. 已有 Ubuntu 的电脑先运行 `wsl -l -v`，确认 VERSION 为 2。首次安装用管理员 PowerShell 执行 `wsl --install -d Ubuntu`，按提示重启并完成 Ubuntu 用户初始化。
2. 安装并启动 Docker Desktop，使用 WSL 2 后端和 Linux 容器。在 Docker Desktop 的 WSL Integration 中为 Ubuntu 开启集成，供 Harbor 使用。
3. 安装 Python 和 Git。已有环境通过下列检查即可复用。缺少工具时可在 PowerShell 按需执行 `winget install -e --id Python.Python.3.12`、`winget install -e --id Git.Git`、`winget install -e --id Docker.DockerDesktop`，安装后重新打开终端。
4. 获取小组共享的完整项目副本。进入能看到 `TASK.md`、`flaskr/`、`scripts/`、`tasks/` 的目录。保留 Linux 脚本的 LF 换行和二进制文件原始内容。使用 Git 克隆时可加 `-c core.autocrlf=false`。

```powershell
wsl -l -v
python --version
git --version
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker buildx version
docker ps
Get-ChildItem flaskr/wheels/*.whl
```

通过标准为 Docker 显示 Client 和 Server，系统为 linux/x86_64 或 linux/amd64，能列出容器，wheel 目录有实际文件。Windows 的 `python` 命令不可用时，可用 `py -3.12` 替换下文的 `python`。

**组内共享资源** 至少包括完整的 `flaskr/`、`tasks/`、`scripts/`、项目说明和文档。特别核对 `flaskr/framework/`、`flaskr/source/`、`flaskr/wheels/`、各题额外 wheel、测试数据及隐藏验收文件。ENV-006 的 SQLite 主文件与 WAL 必须配套传递。构建源码版本见 [UPSTREAM](../flaskr/UPSTREAM)，第三方版本见 [requirements.lock](../flaskr/requirements.lock)。首次构建需要能获取 Dockerfile 指定摘要的 Python 基础镜像。团队内部交接出题材料时排除个人密钥、.env、虚拟环境及历史 Agent 会话。

## 2. 用一题校准环境

```powershell
python flaskr/scripts/verify_health.py
docker image inspect envrepair-flaskr:healthy --format '{{.Id}}'
python scripts/verify_task.py ENV-001
Get-Content -Raw results/quality_checks/ENV-001/result.json
```

第一条命令会重建本地健康镜像、检查依赖、跑官方测试和 HTTP 集成测试。当前基准应有 24 项官方测试通过，业务测试还会检查历史账号、文章、SQLite 和重启持久性。看 [健康基准说明](../flaskr/README.md) 和 `flaskr/results/`。健康验证失败时先修复本机环境。

ENV-001 应显示 `passed: true`，三个阶段的 reward 依次为 **1、0、1**。中间的 0 只有在指定故障确实出现、应保留的功能仍正常时才算质检通过。重跑会更新同题日志，需对比的记录先单独归档。

## 3. 认领题号，先写验收表

当前已注册 ENV-001 至 ENV-006。先在组内登记题号、负责人、难度、故障机制和复核人。下文的 ENV-007 是示例，按实际认领编号替换。每人用独立分支或工作副本，合并时核对公共注册表。

| 设计问题 | 写到什么程度 |
| --- | --- |
| 用户遇到了什么 | 写清服务入口、可复现操作、症状、必须保留的数据和限制 |
| 健康时什么成立 | 明确 HTTP 返回内容、数据库记录、实际进程身份或业务输出 |
| 故障时什么失败 | 给出操作、错误特征和可复查的直接证据 |
| 还有什么能用 | 列出故障时必须继续通过的子项，避免用服务全挂掩盖局部故障 |
| 修复后怎么证明 | 从全新故障容器执行参考解法，检查重启、历史数据和新增业务 |
| 如何识别假修复 | 设计一个只修表面症状的对照，例如错误主库仍允许注册，但历史用户登录失败 |

选模板时，单一依赖参考 ENV-001，解释器与权限参考 ENV-002/003，历史数据一致性参考 ENV-004，双服务冲突参考 ENV-005，多数据源迁移及负对照参考 [ENV-006 设计](ENV-006-design.md)。同类题应有不同的诊断证据和修复约束。难度先标为预估，后续结合盲测轨迹复核。

## 4. 从模板编写一题

以下命令在目标目录不存在时复制最小模板。复制后先替换原题的说明、故障、答案和测试。

```powershell
if (Test-Path tasks/ENV-007) { throw '题号已存在，请先核对分工' }
Copy-Item -Recurse -LiteralPath tasks/ENV-001 -Destination tasks/ENV-007
```

| 文件 | 作者要做的事 |
| --- | --- |
| `instruction.md` | 用用户视角说明症状、入口、工作目录、运行身份和约束。根因、参考命令和隐藏断言放在私有材料中 |
| `task.toml` | 沿用 Harbor 1.4 格式，填写难度、超时和验证模式。保留当前启动器识别的 `[agent]` 下一行 `timeout_sec = ...` 格式 |
| `metadata.json` | 更新编号、难度、根因、目标和 acceptance。验收名称与 checks 键逐项对应 |
| `environment/Dockerfile` | 从本地健康镜像构建 healthy 目标，在此准备题目新增的正常功能，再在 prepared 阶段注入，最终阶段只复制故障文件系统 |
| `environment/inject_fault.sh` | 使用 LF、`set -eu`，仅改变目标条件。新增依赖固定版本并放入本题构建上下文 |
| `solution/solve.sh` | 在全新容器内可独立执行，修复持久状态，保留原有数据。按现有入口使用 POSIX sh |
| `tests/test_task.py` | 走真实入口，检查业务输出、权限、数据与重启。可接受满足约束的不同解法。保留可识别的错误证据 |
| `tests/test.sh` | 写出 `/logs/verifier/reward.txt` 和 `checks.json`。全部必要条件成立才给 1，功能失败给 0，测试设施异常单独报错 |

先跑新增功能的健康版本，再注入故障，最后编写并验证参考解法。沿用 Flaskr 时保留业务源码校验。跨项目出题需另建健康基准、固定源码与依赖，并重写对应业务测试。

## 5. 注册和交叉复核

**只复制目录还不能运行新题。** 当前仓库使用显式注册。

1. 在 [verify_task.py](../scripts/verify_task.py) 的 `TASKS` 追加题号。在故障阶段更新 `expected` 和 `signature`，分别声明故障时应通过的检查和日志必须出现的错误特征。特殊流程可参考 ENV-006 的独立验证器，保持 result.json 的公共结构。
2. [verify_all.py](../scripts/verify_all.py) 读取同一份 TASKS。确认新题出现在 `--help` 中。注意程序只比较为 true 的键，复核人还应核对所有必测键是否实际输出，区分未执行和已执行失败。
3. 准备接入盲测时，在 [run_benchmark.py](../scripts/run_benchmark.py) 的 `ENV_FILES` 增加题号。无额外构建文件时写 `"ENV-007": (),`。如有夹具子目录或额外私有测试文件，在 `stage()` 分别按名单复制。禁止将解法、预期数据、隐藏测试、历史日志复制进最终镜像。
4. 由另一名组员用干净副本复跑。检查镜像历史、容器挂载、文件权限和评分入口。故障容器内不应出现健康镜像、出题脚本、参考答案、隐藏测试或 Docker socket。测试应在 Agent 退出后提供。

```powershell
python scripts/verify_task.py --help
python scripts/verify_task.py ENV-007
Get-Content -Raw results/quality_checks/ENV-007/result.json
python scripts/verify_all.py
Get-Content -Raw results/quality_checks/summary.json
```

交接时提交题目目录、公共注册改动、复现命令、真实质检日志与结果、未解决限制。复核人记录三阶段分数、故障证据、保留功能及重启结果。批量回归在同一台机器上串行运行，避免共享镜像标签冲突。

## 6. 仅测评负责人需要的环境

在 Ubuntu 中检查 `harbor --version`、`docker version`、`docker compose version`。当前启动器按 uv 工具目录和 `~/.local/bin/harbor` 定位。已安装的组员沿用原环境。新机器如已有 uv，可在 Ubuntu 中执行 `uv tool install --python 3.12 harbor==0.26.0`。使用其他安装路径时先检查启动器中的 HARBOR 常量和解释器路径。

团队维护者可在已有缓存的机器执行第一条命令，通过组内文件共享传递 tar。接收者在自己的机器执行第二条命令。该镜像是本地缓存，包含 Node 24.14.1 和 Pi 0.84.3。

```powershell
docker image save -o team-pi.tar gaia-pi:node24.14.1-pi0.84.3
docker image load -i team-pi.tar
```

在 Ubuntu 进入项目根目录执行以下预检。仅校验已注册任务，批量预检会构建所有题目镜像，最后对列表末题执行一次空操作评分。正式运行另见 [Pilot 测评说明](pilot-baseline.md)。

```bash
~/.local/share/uv/tools/harbor/bin/python scripts/run_benchmark.py ENV-001 --check
```

## 常见卡点

| 现象 | 优先检查 |
| --- | --- |
| Docker 找不到健康镜像 | 先跑健康脚本，核对 Windows 和 Ubuntu 的 docker context 及镜像列表 |
| pip 报找不到版本 | 检查 wheel 是否传全、架构是否匹配、锁定版本是否一致 |
| 脚本出现 `^M` 或解释器不存在 | 将 shell 文件改回 LF，核对入口权限并重建镜像 |
| 新题提示 invalid choice 或 KeyError | 核对 TASKS、故障 signature、ENV_FILES 和题号大小写 |
| 质检通过但 Harbor 构建缺文件 | 核对 stage() 的环境文件名单、夹具路径和验证器文件名单 |
| 故障阶段给 0 仍未通过 | 查看 run.log 和 result.json，对照错误特征与应保留的检查，排除构建或执行器异常 |
