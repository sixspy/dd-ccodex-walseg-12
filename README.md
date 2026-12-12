# WAL 段实验室 · walseg

## 所属领域

- **领域**：系统与存储
- **子方向**：畸形字节流对抗编解码
- **场景**：数据库 WAL 段文件（512 字节定长页、TLV 变长记录、页脚 CRC）

## 一键起栈

```bash
docker compose up -d --build
```

浏览器访问 `http://127.0.0.1:15422/`。

环境变量：`WALSEG_DB` 默认 `data/walseg.sqlite`（容器内为 `/data/walseg.sqlite`）。

## 开发自检

```bash
set PYTHONPATH=backend
set WALSEG_DB=data/walseg.sqlite
set WALSEG_FIXTURES=fixtures
uvicorn walseg.app:app --port 15411
pytest -q
python scripts/count_loc.py
```

## 登录

- 账号：`walseg01`
- 密码：`walseg01`

## 主链路

段卷列表 → 字节投喂 → TLV 解码预览 → 回放日志册。页级畸形由编解码层拒收或隔离，正式段与隔离廊分册记账。

## 同页槽双工并发禁双影入卷（walseg-12）

存储引擎对「两路页帧并发抢写同一固定页槽」只执行一条口径：**first_wins 先到先占**。
口径在建库时写入 `slot_policy` 单例表，并由触发器锁死，`UPDATE`/`DELETE` 一律报
`POLICY_LOCKED`，运行期不可翻悔。

- 首达合规帧当场转正，计入 `used_pages` 与段文件页数；
- 后到冲突帧当场硬拒（`SLOT_CONFLICT`），只留驳回指纹，不落草稿副本；
- 每槽只存在一盏占用灯，且只点亮给唯一正式帧的持有作业；
- 段文件页数、卷 `used_pages`、正式槽页数三处账实一致，看板 `slot_green` 才会亮绿。

复现样本 `WS-SLT-12`：`fixtures/slot_race/ws_slt_12_{a,b}.bin`，两帧同为
`epoch=120 / lsn=700 / page_index=0`，载荷不同且各自 CRC 合规。

```bash
# 探针：对已启动服务并发投喂两帧，打印段卷 / 页槽灯 / 日志三处状态与判定
python3 scripts/slot_race_probe.py --base http://127.0.0.1:15411 --rounds 3
```

三处状态核验接口：`GET /api/volumes/{vol_key}/slots`（含 `consistency`），
以及 `GET /api/slots/{slot_key}/frames`（草稿 / 正式 / 硬拒帧明细）。
