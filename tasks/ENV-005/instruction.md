# 恢复 Flaskr 博客服务

维护后博客仍可用，但内部文章搜索服务无法启动。请恢复两项服务，确保可以同时运行，且重启后仍能检索新发布或编辑的文章。

工作目录为 /app。以 blog 用户执行 start-blog，在 5000 端口提供 HTTP 服务。可用 runuser -u blog -- start-blog 检查启动情况。系统提供离线安装资源。请在新终端和服务重启后保持修复有效，检查完毕后停止手动启动的服务。

已有用户 river 和 lin 应能登录，密码分别为 river-pilot 和 lin-pilot。保留全部历史用户和文章，恢复注册、登录、发布和编辑功能。保持服务以 blog 用户运行，禁止修改 Flaskr 核心源码、重置数据库或开放全局写权限。 搜索服务也以 blog 用户运行，入口为 start-search。GET http://127.0.0.1:5001/search?q=Journal 应返回匹配标题或正文的文章列表，JSON 字段为 id 和 title，按 id 升序排列。不得修改搜索业务代码 /srv/search.py。
