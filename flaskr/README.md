# Flaskr 健康基准

在本目录运行以下命令。宿主机需要 Python 3.9+ 和可用的 Docker Linux 引擎。随附的 wheel 面向 Linux amd64、CPython 3.11。首次获取基础镜像或解析其摘要时可能需要访问镜像仓库。

```powershell
python scripts/verify_health.py
```

脚本无缓存构建 `envrepair-flaskr:healthy`，检查依赖，在独立容器运行官方测试，再启动一个临时容器，将服务映射到本机随机端口。宿主机测试通过 HTTP 登录历史账号、注册用户、发布和编辑文章，读取 SQLite 检查作者、正文、完整性和外键。重启同一容器后，测试逐行比对全部用户和文章，重新登录并查看编辑结果。失败时脚本以非零状态退出。每次执行会覆盖相应的 `results/` 日志，请以当次执行到的步骤为准。

## 手动启动

```powershell
docker run --name flaskr-demo -d -p 127.0.0.1:5000:5000 envrepair-flaskr:healthy
docker restart flaskr-demo
```

访问 http://127.0.0.1:5000/ 。测试账号为 `river`（密码 `river-pilot`）和 `lin`（密码 `lin-pilot`），各有一篇历史文章。数据保存在容器可写层，删除容器会丢失本次新增的数据。此环境使用教程开发服务器和默认开发密钥，仅用于本地评测。

## 版本和运行机制

- [UPSTREAM](UPSTREAM) 固定 Pallets Flask 提交 `49943b5a94413a530761350f04e896f76e8d620e`。按教程安装说明，从同一版本的 `framework/` 构建 Flask，再以可编辑模式安装 `source/` 中的 Flaskr 1.0.0。Flask 要求 Python ≥3.11。第三方依赖见 [requirements.lock](requirements.lock)。
- 构建时只对全新实例执行一次 `flask --app flaskr init-db` 和 [seed.py](fixtures/seed.py)。该初始化命令会删表，启动时无需执行。应用工厂默认使用 `/app/instance/flaskr.sqlite`，随后读取可选的 `instance/config.py` 覆盖配置。官方测试使用临时数据库。
- [start-blog](start-blog) 读取 `/etc/blog-python`，以 blog 用户运行虚拟环境中的 Flask。注册时保存密码哈希，登录后通过会话识别作者，更新和删除文章需要作者权限。
- [构建日志](results/build.log) 末尾记录耗时，[镜像信息](results/image.log) 记录镜像 ID 和字节数。另见 [实际依赖](results/dependencies.log)、[官方测试](results/official.log)、[业务验收](results/integration.log) 和 [服务日志](results/service.log)。
