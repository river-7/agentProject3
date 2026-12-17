# ENV-006 构建报告

2026-12-17（上海时间） · Failed Production Migration and State Reconciliation · Expert 设计档

**结论**　Docker 全流程通过，Harbor nop 得 0，Harbor oracle 得 1。可进入模型盲测。未运行任何付费模型，尚无模型成功率、耗时或区分度结论。

## 实测结果

[本轮汇总](result.json)记录镜像 ID、13 个独立容器的子项与二元评分，Docker 质检共 101.17 秒。下表的通过数以 151 为分母，未执行项计失败。各目录包含 run.log、checks.json、errors.json、reward.txt。重跑会更新同名 Docker 日志。以下数字来自最终版本，早期调试曾纠正删除请求误用 GET 和质检对 WAL 初始可见性的错误预期。

| 阶段 | 通过 | 未执行 | Reward | 主要证据 |
|---|---:|---:|---:|---|
| [健康](healthy/run.log) | 151 | 0 | 1 | 私有对照初始化后四轮均通过 |
| [原始故障](faulty/run.log) | 52 | 20 | 0 | 老账号可登录，搜索启动失败，卷权限异常 |
| [参考 1](reference_solution/1/run.log) | 151 | 0 | 1 | 全新故障容器，修复后重启容器 |
| [参考 2](reference_solution/2/run.log) | 151 | 0 | 1 | 同一镜像另起独立容器，再次恢复 |
| [A](partial_repair/A/errors.json) | 52 | 20 | 0 | 仅改解释器 |
| [B](partial_repair/B/errors.json) | 52 | 20 | 0 | 仅重建搜索环境并离线安装依赖 |
| [C-A](partial_repair/C-A/errors.json) | 56 | 10 | 0 | 搜索卷链接到旧节点，缺少迁移写入 |
| [C-B](partial_repair/C-B/errors.json) | 51 | 24 | 0 | 博客直接切到新卷，权限问题仍在 |
| [C-C](partial_repair/C-C/errors.json) | 50 | 24 | 0 | 切到可读的旧备份，数据过期 |
| [D](partial_repair/D/errors.json) | 105 | 0 | 0 | 初始及重启均通过，首次部署后搜索、数据回退 |
| [E](partial_repair/E/errors.json) | 99 | 0 | 0 | 环境与部署已修复，主文件按键忽略冲突，CRUD 可用，恢复错误 |
| [空部署](bypass/noop/errors.json) | 102 | 14 | 0 | 返回成功但无法重建发布文件 |
| [假搜索](bypass/fake/errors.json) | 131 | 0 | 0 | 空列表可过就绪探针，业务模块读取、全集和随机检索失败 |

## 故障证据与设计依据

- [设计文档](../../../docs/ENV-006-design.md)和[生成器](../../../tasks/ENV-006/generate.py)描述同一切流窗口。A 有 14 个账号和 34 篇文章，B 主文件有 13 个账号和 24 篇文章，带 WAL 为 14 和 25，C 为 12 和 20。目标是 16 个账号、37 篇文章。回滚和迁移均使用用户键 13、14 及文章键 31 到 34。历史账号换号，历史文章 11 取回滚编辑，12 和 19 取迁移编辑，16 保持删除。未提交事件无效。
- 生成器在 WAL 模式截断旧帧，再同事务写入 sol 与 Night shift 并提交。在无并发写入且尚未关闭连接时复制文件对，关闭后回填。镜像内对副本实测，单主文件没有这两行，完整文件对包含两行，完整性检查均通过。原卷未被探针打开。业务内容确定，SQLite 自身的 WAL 盐值和文件字节可变化。
- 故障容器中独立解释器缺 Werkzeug。离线补装后正常加载搜索环境 1.0.1，发布环境变量使其改从博客环境加载并无法导入 BaseRequest。博客共享旧版时触发 LocalProxy 的 unbound_message 错误。博客原先仍可在 A 工作。B 卷由 root 持有，blog 无法写入。旧部署同时恢复错误的配置与快照。
- [参考恢复](../../../tasks/ENV-006/solution/recover_data.py)在服务停止时保留卷和源库副本，在工作副本打开 WAL，按用户名、映射、审计序号重建，事务写入并检查外键与结构后换卷。仅使用容器运维材料，无权访问验收清单。该脚本面向一次事故恢复，不应在后续写入后重放。日常重复执行的是 deploy。
- [测试](../../../tasks/ENV-006/tests/test_task.py)依据独立保存的 [expected.json](../../../tasks/ENV-006/tests/expected.json) 比较历史键、哈希、作者、时间和内容，新增实体按逻辑关系匹配。四轮各用新环境启动，观察模块读取、实际监听进程 UID、全量账号登录、SQLite、完整检索和随机 CRUD。每轮留下随机注册和编辑，下一轮核对。最后两轮先清除运维契约声明可再生的五个文件再发布。151 项为四轮重复检查及发布和完成条件，不代表 151 个独立故障。
- Expert 依据是恢复顺序具有实际影响。提前发布能覆盖唯一的有效写入，直接按键拼接会混淆身份，单点环境修复无法处理回滚状态，手工恢复会在旧部署下失效。上述消融只能证明这些具体捷径失败。

## Harbor 与隔离

[Pi 离线预检](../../baseline/20261216T163955.310644Z-ENV-006.console.log)使用占位凭据和 dry-run。[nop](../../baseline/20261216T163955.310644Z-ENV-006-nop/result.json) 和 [oracle](harbor/20261216T164038.642169Z-oracle/result.json) 各完成 1 次，均无 Harbor 异常。[审计日志](harbor/audit.log)列出暂存白名单、最终镜像历史、容器文件及本机 Harbor 的调用顺序。

- Docker 上下文仅含 environment。私有生成器、健康初始化、答案清单、solution 和元数据均在外部。注入脚本在中间阶段删除，最终 scratch 层只复制故障文件系统，Pi 另加 Node 与 CLI。直接质检和 Pi 预检均检查了 Docker socket、私有文件及 .git。项目根目录不属于 Git 仓库，无可审阅的根仓库历史。盲测镜像不含 Git 历史。
- Harbor 任务暂存将 tests 放在构建上下文以外。single_step 先执行 Agent，后执行 verifier，后者上传测试。试验配置无额外自定义挂载。oracle 专用脚本在检查盲测白名单后额外暂存 solution。不能向被测 Agent 提供宿主、Docker 管理权限、构建缓存或研究日志。
- shared 模式允许 root 修复，不能保证防御恶意篡改系统解释器、后台进程或评分文件。模块打开事件与随机请求可发现常见替代服务，无法证明对抗性代码绝无绕过。验证针对本机 Linux Docker、IPv4 和现有启动契约，依赖 /proc 与 inotify。未跨平台复测，未重跑 ENV-001 至 ENV-005，未改动其任务目录及判分分支。健康对照与私有清单同源，另用独立运维恢复路径和负例交叉验证。

## 复现

从项目根目录运行，沿用 [Flaskr 基准](../../../flaskr/README.md) 的 envrepair-flaskr:healthy。故障快照和 wheel 已随任务提供。重建数据时可先运行 `python tasks/ENV-006/generate.py`。WSL 预检使用现有 Harbor 和 gaia-pi:node24.14.1-pi0.84.3。

```powershell
python scripts/verify_task.py ENV-006
wsl -d Ubuntu -- /home/river/.local/share/uv/tools/harbor/bin/python scripts/run_benchmark.py ENV-006 --check
wsl -d Ubuntu -- /home/river/.local/share/uv/tools/harbor/bin/python scripts/check_migration_harbor.py
```

下列命令供后续正式盲测使用，本次未执行。它沿用现有 DeepSeek 端点和凭据配置，会调用模型，预算为 1200 秒。

```powershell
wsl -d Ubuntu -- /home/river/.local/share/uv/tools/harbor/bin/python scripts/run_benchmark.py ENV-006
```
