# rider-hiring-task3-workbench

ClawHunt 标的 #1806 · 骑手招聘 Agent 化信息收集平台 · **任务 3/5：招聘工作台与业务服务**。

同系列任务 1 仓库：https://github.com/AWKN-Lab/rider-hiring-agent

## 功能

| 能力 | 说明 |
|---|---|
| 线索导入与去重 | 手机号归一化（+86/连字符）→ 同 org 唯一；数据库 unique 约束兜底 |
| 分配规则 | 活跃招聘者轮询分配（按成功导入数推进，保证均匀） |
| 候选人状态机 | `new → contacted → interview_scheduled → offer → hired`，任意非终态可 `rejected/withdrawn`；表驱动白名单，非法流转 409 |
| 并发不超卖 | `SELECT … FOR UPDATE` 行锁 + 锁内校验容量；50 并发抢 5 名额 → 成功恰好 5 |
| 事件 | 每次状态变更/预约成功写 `events` 表 |
| Webhook | HMAC-SHA256 签名（`X-Webhook-Signature: t=…,v1=…`）、指数退避重试、`(subscription_id, event_id)` 幂等键唯一约束 |
| 掩码与保险箱 | 列表默认 `138****1234`；查看完整号码必须填 `reason` 并经保险箱 mock 审计落库；「标记不合适」不填理由 422 无法提交 |
| 个人水印 | `/workbench` 页面平铺「姓名 · 工号」水印（截图见 `docs/screenshots/`） |
| OpenAPI | FastAPI 自带 schema，`openapi.json` 已导出，契约测试校验关键端点 |

## 启动

```bash
# 方式一：docker compose（含 PostgreSQL 16 + Redis 7.2，启动前自动执行 Alembic 迁移）
docker compose up
# 服务在 http://localhost:8077

# 方式二：本地运行（需自备 PostgreSQL 16 / Redis，或用 SQLite 等价回退）
pip install -r requirements.txt
export DATABASE_URL="postgresql+asyncpg://rider:rider@localhost:5432/rider"
alembic upgrade head
python3 -m uvicorn app.main:app --port 8077
```

## 一条命令跑全部测试

```bash
bash scripts/run_tests.sh        # 22 项全绿（并发用例跑真 PostgreSQL）
```

## 压测（并发不超卖）

```bash
python3 scripts/stress_booking.py --direct                 # 直连数据库，50 并发抢 5 名额
python3 scripts/stress_booking.py --api http://localhost:8077   # 对运行中的 API 压测
# 期望输出：成功预约数 5 / 被拒 45 / 结论 PASS（成功恰好 5，不超卖）
```

## 演示数据（100 条合成线索，含重复）

```bash
python3 scripts/seed_leads.py --api http://localhost:8077
# 导入完成：总数 100，去重后入库 70，重复 30
# 打开 http://localhost:8077/workbench?org_id=<输出中的 org_id>&user=张三&emp=E1024 查看水印页
```

## 验证记录

见 [docs/verification.md](docs/verification.md)：每条验收标准的命令 + 输出 + 证据位置，未在本机执行的部分如实标注。
