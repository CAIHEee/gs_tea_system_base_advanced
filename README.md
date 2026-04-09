# Tea Bot AdvancedRAG

部署与启动说明见：

- [README_DEPLOYMENT.md](e:/A_GS_project/tea_bot_AdvancedRAG/README_DEPLOYMENT.md)

最常修改的配置文件：

- [advanced_rag/.env](e:/A_GS_project/tea_bot_AdvancedRAG/advanced_rag/.env)
- [admin_backend/.env](e:/A_GS_project/tea_bot_AdvancedRAG/admin_backend/.env)
- [deploy/nginx/tea_bot.conf](e:/A_GS_project/tea_bot_AdvancedRAG/deploy/nginx/tea_bot.conf)

推荐启动顺序：

1. Redis
2. MySQL
3. `advanced_rag`
4. `admin_backend`
5. 管理前端
6. 用户前端
7. Nginx
