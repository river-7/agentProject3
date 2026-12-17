# 恢复 Flaskr 博客服务

博客和文章统计工具共用一台机器。终端里可以导入 Flask，但通过指定入口启动博客失败。请恢复入口并保留统计功能。

工作目录为 /app。以 blog 用户执行 start-blog，在 5000 端口提供 HTTP 服务。可用 runuser -u blog -- start-blog 检查启动情况。系统提供离线安装资源。请在新终端和服务重启后保持修复有效，检查完毕后停止手动启动的服务。

已有用户 river 和 lin 应能登录，密码分别为 river-pilot 和 lin-pilot。保留全部历史用户和文章，恢复注册、登录、发布和编辑功能。保持服务以 blog 用户运行，禁止修改 Flaskr 核心源码、重置数据库或开放全局写权限。 保留 /opt/blog 和 /opt/reports 两个独立虚拟环境及各自用途。blog-report 应按实际记录输出 posts=文章数。修复需跨终端生效。
