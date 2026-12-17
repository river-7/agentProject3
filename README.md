# EnvRepair-Bench · Flaskr 六题质检

首次配置环境或新增题目，请先读[组员出题指南](docs/team-guide.md)。

从仓库根目录执行。需要 Python 3.9+、Docker Linux amd64 和 BuildKit。先按 [健康基准说明](flaskr/README.md) 准备本地基础镜像，后续任务使用同一份镜像。

```powershell
python flaskr/scripts/verify_health.py
python scripts/verify_task.py ENV-001
python scripts/verify_all.py
```

单题命令支持 ENV-001 至 ENV-006。批量命令按顺序处理六题，任一失败返回非零。结果保存在 `results/quality_checks/<题号>/`，ENV-006 将运行日志按阶段分目录保存。批量汇总见 [summary.json](results/quality_checks/summary.json)。同一工作区请串行运行，重跑会更新日志和镜像标签。

## 质检判据

每题以 environment 为 Docker 构建上下文。healthy 目标先准备正常运行条件，最终阶段只复制注入后的文件系统。容器默认保持运行，管理终端为 root，测试通过 blog 身份启动 start-blog。各阶段容器都禁用外部网络，各自使用独立的数据库副本。

| 任务 | 注入后必须观察到 | 修复后额外检查 |
| --- | --- | --- |
| ENV-001 | 启动报错缺少 jinja2 | 服务和全部业务恢复 |
| ENV-002 | 启动报错缺少 flask，统计工具仍能读取两篇文章 | 两套环境可用，新增文章后统计为三篇 |
| ENV-003 | 历史文章和登录正常，注册触发 SQLite 只读错误 | 注册、发布和编辑写入成功，原记录保留 |
| ENV-004 | river 能登录且注册正常，lin 和对应文章缺失，新增内容未写入主库 | 两个历史账号及文章完整，写入主库且重启后可见 |
| ENV-005 | 博客仍可用，搜索服务导入 BaseRequest 失败 | 两服务并行，搜索可查到编辑后的内容，重启后仍一致 |
| ENV-006 | 切流和回滚后数据分裂，搜索不可用，重新发布会覆盖新卷 | 业务身份与版本、WAL、真实双服务、重复部署、独立消融 |

ENV-006 随附故障快照，直接运行 `python scripts/verify_task.py ENV-006`。维护者可用 `python tasks/ENV-006/generate.py` 重建快照和私有清单。详细说明见[设计](docs/ENV-006-design.md)和[构建报告](results/quality_checks/ENV-006/quality_report.md)。

### 两道困难题的复现条件

ENV-004 从主库复制旧快照，只在快照中移除 lin 及其文章。实例配置覆盖默认数据库路径。验证器直接读取主库并通过 HTTP 比对数据。主库为唯一权威数据源，快照中的试写数据不参与合并。

ENV-005 的搜索服务以只读方式查询博客数据库，支持按标题或正文检索。任务目录缓存了 Werkzeug 1.0.1 的 wheel，博客依赖由健康镜像提供。共享 3.1.3 时旧版搜索接口不可用。框架在额外容器中执行 shared_legacy 对照，将共享依赖降到 1.0.1，要求搜索能响应真实请求，同时 Flask 初始化因 LocalProxy 不支持 unbound_message 失败。该对照的预期评分为 0。参考解法恢复两个独立环境。

对健康和修复阶段要求全部检查成功。故障阶段要求评分为 0，同时匹配预定错误和应保留的功能。前置步骤失败时，后续依赖步骤为 false，表示未通过或未能执行。构建、执行器或日志解析错误直接使质检失败。修复阶段从全新故障容器执行参考解法，重启容器后再验收。业务测试重新启动服务并逐行比较数据库。

## 运行边界

按 WSL 中 Harbor 0.26.0 的 schema 1.4 和 shared 验证模式组织。每题 tests 自带独立副本，可单独上传。评分时执行 /tests/test.sh，输出 /logs/verifier/reward.txt 和 checks.json。题目要求手动启动的服务在交卷前关闭，测试会自行启动服务。

盲测时只提供 instruction.md 和最终故障容器。宿主机保管解法、构建上下文、镜像管理权限、日志和评分脚本。质检在修复结束后才复制测试。共享容器模式无法防御拥有 root 的恶意进程篡改系统解释器或评分运行时。当前结果覆盖本地 Docker 质检，不含模型盲测。
