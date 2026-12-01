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
3. 两向均齐后调用 `POST /bench-sessions/{id}/assess`，请求体带 `grid_width_deg`（送判即记下量角器格宽）。持有相反符号的释放角才能归到对应方向。
4. 后端冻结同批参考快照，两向各自枚举 3⁷=2187 组半格组合（每个测点取原读数、上半格、下半格），按每向 9 个分块作业入队。10:30 从 `/jobs/{id}` 与 `/bench-sessions/{id}` 的 `sweeps` 查首诊与逐块进度；顺向拖滞而逆向返跳时，每个失效原因（异常分类、末两点越出回位带）各留一组反例在 `counterexamples`。本轮不能见证。
5. 读数补正走 `POST /bench-sessions/{id}/corrections`，只重验该向：旧代扫描整代标记 `superseded`，晚回的旧作业一律跳过、旧判分不覆盖现行代。返调后向 `/bench-sessions/{id}/marks` 提交 `AUD-FELT-R1` 工位牌标签。新版本须重新采集两向数据。
6. 11:00 复试两向各自 2187 组全过且末两点进入回位带，台架才转为 `ready`。主管用 `POST /bench-sessions/{id}/witness` 独立见证，现行（含补正代）读数随即写入 `reading_seals` 封存；封存后的补正请求会被拒绝。补正与见证并发时，台架行锁裁决：先收补正则回到 `queued` 等重验，先签则封存原读数。
7. 下次课从 `GET /bench-sessions/{id}` 查两版诊断、各代扫描进度、反例、补正与封存信息。台架允许开启下一次编号记录。

## 半格组合扫描与中断续验

- 每个方向的 2187 组组合切成 9 个分块（每块 243 组），分块是恢复单元：worker 中断重启后，已 `succeeded` 的块不重算，`queued` 块接着验，`processed_combos` 单调推进且无重复计数。
- 同一轮送判冻结一份参考快照（`reference_snapshots`），两向所有分块共享；参考库之后增删不影响在途扫描。
- 反例每向每代每个原因只留一组（`sweep_counterexamples` 的主键含 `reason`），记录触发的组合编号、完整读数与模型特征。
- 补正按方向递增 `generation`（上限 9），另一向的扫描与判分原样保留；只有两向最新一代都为 `passed`，台架才可能 `ready` 并接受见证。

## 算法与后端

特征为末段平均回位误差、运动反向累计角度、开头两段平均回位速度，以及固定分析带的首次稳定时刻。模型将反向角度归一为同号，按门体弧度族训练高斯朴素贝叶斯，估计正常、拖滞、返跳后验。每类至少 8 组，每次送判冻结当前参考快照。半格扫描对每个测点叠加 `-格宽/2、0、+格宽/2` 三态，逐组跑同一模型并核对末两点回位带；只有两向最新一代的全部 2187 组均预测正常、且各自最后两个测点都在该门体容差内，台架才转为 `ready` 并接受独立见证，见证时封存现行读数。

服务包含 Nginx、FastAPI、Python worker、PostgreSQL、Redis。主要程序位于 `backend/domain`，SQL 在 `backend/migrations`。本地运行可先启动 db 和 redis，在 backend 安装 requirements 并配置连接，再运行 `uvicorn main:app`、`python -m core.queue_worker`。门体族、运动方向、状态见 `contracts.py` 和迁移 SQL。默认加载演示种子，环境设置见 `.env.example`。许可证见 LICENSE。
