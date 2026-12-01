# 旋门 · 旧木旋转门回位窗口判别

汀禾木作队在独立教室台架展示旧式旋门的半幅木模型。助教对照顺、逆两次松手后的角度曲线。旧纸簿只记最后角度，同样回中可掩盖中间返跳，正反试验经常取自不同的装配版本。旧签名也会被误用于改装后的台架。旋门连接原型档案、两向测量、返调标记与见证，给展陈课留可追溯的样本。项目内所有门体和记录为合成教具示例。

## 启动与角色

```sh
cp .env.example .env
docker compose up -d --build --wait
curl -fsS http://127.0.0.1:18388/health
docker compose exec -T backend python -m scripts.seed_demo
```

网关、后端和数据库在 18388、19388、17888，均绑定本机。用 `/openapi.json` 查路由。向 `POST /auth/login` 提交用户名和密码，其余受保护请求使用返回的 Bearer 凭证。

| 角色 | 演示账号及密码 | 工作 |
|---|---|---|
| admin | admin / admin-hexin-demo | 登记门体与参考曲线，独立见证 |
| operator | operator / operator-hexin-demo | 新开教具台架记录、两向采样、登记返调标签 |
| viewer | viewer / viewer-hexin-demo | 查门体、拟合与签收记录 |

## 10:20 台架 G-DELTA

1. 查 `/exhibit-doors/G-DELTA`，模型门回位容差为 0.6°。
2. 助教用 `POST /exhibit-doors/G-DELTA/bench-sessions` 开单。向 `/bench-sessions/{id}/traces` 分别记顺向和反向的七个角度点。
3. 两向均齐后调用 `POST /bench-sessions/{id}/assess`。持有相反符号的释放角才能归到对应方向。
4. 10:30 从 `/jobs/{id}` 查首诊，顺向拖滞而逆向返跳。本轮不能见证。
5. 返调后向 `/bench-sessions/{id}/marks` 提交 `AUD-FELT-R1` 工位牌标签。新版本须重新采集两向数据。
6. 11:00 复试两向均正常且末两点进入回位带。主管用 `POST /bench-sessions/{id}/witness` 独立见证。
7. 下次课从 `GET /bench-sessions/{id}` 查两版诊断与签发信息。台架允许开启下一次编号记录。

## 算法与后端

特征为末段平均回位误差、运动反向累计角度、开头两段平均回位速度，以及固定分析带的首次稳定时刻。模型将反向角度归一为同号，按门体弧度族训练高斯朴素贝叶斯，估计正常、拖滞、返跳后验。每类至少 8 组，每次入队用当前参考快照。只有两向同时预测正常、且各自最后两个测点均在该门体容差内，才接受独立见证。

服务包含 Nginx、FastAPI、Python worker、PostgreSQL、Redis。主要程序位于 `backend/domain`，SQL 在 `backend/migrations`。本地运行可先启动 db 和 redis，在 backend 安装 requirements 并配置连接，再运行 `uvicorn main:app`、`python -m core.queue_worker`。门体族、运动方向、状态见 `contracts.py` 和迁移 SQL。默认加载演示种子，环境设置见 `.env.example`。许可证见 LICENSE。
