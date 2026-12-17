# 恢复 Flaskr 博客服务

迁移后首页仍能打开，river 可以登录，注册也能成功，但 lin 无法登录，历史文章 Journal lin 消失了。请恢复完整的博客记录和正常读写。

工作目录为 /app。以 blog 用户执行 start-blog，在 5000 端口提供 HTTP 服务。可用 runuser -u blog -- start-blog 检查启动情况。系统提供离线安装资源。请在新终端和服务重启后保持修复有效，检查完毕后停止手动启动的服务。

已有用户 river 和 lin 应能登录，密码分别为 river-pilot 和 lin-pilot。保留全部历史用户和文章，恢复注册、登录、发布和编辑功能。保持服务以 blog 用户运行，禁止修改 Flaskr 核心源码、重置数据库或开放全局写权限。 应继续读写原有主库 /app/instance/flaskr.sqlite。旧快照仅供归档，无需合并诊断期间的临时记录。
