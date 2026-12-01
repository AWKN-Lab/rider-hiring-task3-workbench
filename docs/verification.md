# 验证记录（#1806 · 任务 3/5 招聘工作台与业务服务）

> 规则：**命令 + 输入 + 期望输出**三者都写清楚，复跑可得同样结论。
> 环境：Linux / Python 3.12 / **真 PostgreSQL 16.15（apt 安装）+ Redis 7.0（apt 安装）**。
> 沙箱无 Docker（`docker: command not found`），故 compose 文件已交付但未在本机执行，见第 7 节如实说明。

## 0) 环境自查

| 项 | 结果 |
|---|---|
| Docker | ❌ 不可用（沙箱未安装）→ 走本地 apt 安装 PostgreSQL 16 + Redis 等价路径 |
| PyPI | ✅ 可达（fastapi 0.115.6 / SQLAlchemy 2.1.9 / alembic 1.20.1 / asyncpg 0.32.0 / pytest 9.2.0） |
| PostgreSQL | ✅ 16.15 真库，并发用例跑真 PG（asyncpg 驱动，未用 LGPL 的 psycopg） |
| Redis | ✅ 7.0.15（幂等键/缓存；测试未强依赖，进程内 mock 兜底） |

## 1) AC1 线索导入：100 条合成线索（含重复）去重 + 分配规则

```bash
python3 scripts/seed_leads.py --api http://localhost:8077
```
实测：
```
导入完成：总数 100，去重后入库 70，重复 30
```
单测：`tests/test_leads_dedup.py`
- 70 唯一 + 30 重复（其中 10 条换 `+86`/连字符写法）→ `imported=70, duplicates=30`；
- 重复导入同一批 → `imported=0, duplicates=100`（数据库 unique 约束兜底）；
- 3 名活跃招聘者轮询分配 → `[23, 23, 24]`，差值 ≤ 1。

## 2) AC2 候选人状态机：全部状态对覆盖

`tests/test_state_machine.py::test_all_state_pairs_table_driven`
- 状态全集 7 个：`new/contacted/interview_scheduled/offer/hired/rejected/withdrawn`；
- **7×7=49 个状态对逐一断言**：合法白名单内通过，其余全部抛 `IllegalTransition`（`checked == 49`）；
- 终态（hired/rejected/withdrawn）无出边；未知状态一律非法；
- 业务层：合法流转产生 `candidate.status_changed` 事件，非法流转 409 且不产生事件。

## 3) AC3 并发 50 抢 5 名额：不超卖

压测脚本随仓库提交：`scripts/stress_booking.py`（asyncio 50 并发，各自独立会话/事务）。

```bash
python3 scripts/stress_booking.py --direct
python3 scripts/stress_booking.py --api http://localhost:8077
```
两种模式实测输出一致：
```
并发请求数     : 50
站点剩余名额   : 5
成功预约数     : 5
被拒（已抢空） : 45
结论           : PASS（成功恰好 5，不超卖）
```
方案：`SELECT … FOR UPDATE` 锁站点行 + 锁内校验容量（`app/services/bookings.py`），PG READ COMMITTED 下并发事务在行锁上串行化。单测 `tests/test_booking_concurrency.py` 另核对：落库恰好 5 条、补贴金额以分存整数（`subsidy_cents=5000`）、每次成功产生 `booking.created` 事件。

## 4) AC4 事件 + Webhook（HMAC / 重试 / 幂等）

`tests/test_webhook.py`：
- 每次状态变更产生 `candidate.status_changed` 事件（见 AC2 业务层用例）；预约成功产生 `booking.created`（见 AC3）；
- **HMAC-SHA256**：`sign_payload/verify_payload` 往返通过；密钥错误、报文篡改、时间戳过期（>300s）均拒绝；
- **指数退避重试**：mock 接收端前 2 次返回 500 → 第 3 次成功，`delivery.attempt=3`，退避间隔 `base*2^n` 写入 `next_retry_at`；持续失败 → 尝试 3 次后标记 `failed`；
- **重复投递幂等**：幂等键 `(subscription_id, event_id)` 唯一约束；已成功的投递再次 dispatch → `skipped=True`，接收端只收到一次；应用内 mock 接收端 `/mock/webhook` 校验签名并按 `X-Event-Id` 去重（重复投递返回 `{"deduplicated": true}`）。

## 5) AC5 掩码与保险箱

`tests/test_masking_vault.py`：
- 列表默认掩码：`GET /candidates` 返回 `138****1234` 且 `masked=true`，完整号码不出现在响应中；
- 查看完整号码：`POST /candidates/{id}/phone/reveal` 不填 `reason` → **422 无法提交**；填理由 → 返回完整号码 + `vault_ref`，保险箱 mock 审计落库（动作/理由/操作人/凭证号齐全）；
- 标记不合适：`POST /candidates/{id}/reject` 不填 `reason` → **422 无法提交**；填理由 → 流转 `rejected` 并在事件 payload 中带理由。

## 6) AC6 个人水印（附截图）

页面 `GET /workbench?user=张招聘&emp=E1024`，水印「姓名 · 工号」倾斜平铺整页、半透明、不可交互。
截图：`docs/screenshots/workbench_watermark.png`（真实浏览器截图，可见掩码列表 + 水印）。

## 7) AC7 OpenAPI + 契约测试 + 一条命令全绿

```bash
bash scripts/run_tests.sh
```
实测：`22 passed in 1.53s`（一条命令全绿）。

```bash
python3 scripts/export_openapi.py
```
实测：`openapi.json 导出完成（20 个端点）`，已随仓库提交。
契约测试 `tests/test_contract.py`：17 个关键端点与方法逐一断言；`RejectIn/RevealIn` 的 `reason` 必填、`CandidateOut` 只有 `phone_masked` 无明文 `phone`、`BookingIn` 三要素、错误形状（404/409 带 `allowed` 列表）。

迁移可复现性：在全新库上 `alembic upgrade head` 一次建齐 10 张表（orgs/recruiters/candidates/sites/bookings/events/webhook_subscriptions/webhook_deliveries/vault_audit_logs/alembic_version），实测通过。

## 8) 未在本机执行的部分（如实标注）

| 项 | 状态 | 原因 |
|---|---|---|
| `docker compose up` | ⚠️ 未执行 | 沙箱无 Docker；compose 文件（PostgreSQL 16 + Redis 7.2 + app，启动前 `alembic upgrade head`）已交付，等价能力已用本地真 PG16 + Redis 验证 |
| Redis 强依赖路径 | ⚠️ 未压测 | 幂等以数据库唯一约束为准（更硬的保证）；Redis 用于键空间缓存，进程内 mock 兜底 |

除此之外全部验收项均在本机以真实命令复跑通过，输出未做任何修饰。
