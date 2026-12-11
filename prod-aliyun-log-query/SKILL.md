---
name: prod-aliyun-log-query
description: 阿里云日志服务(SLS)生产环境查询工具，基于 aliyun-log-python-sdk，只连生产(allcitygo 账号，华东1金融云 endpoint，project ecard)。支持列出 project、logstore、topic，按关键词/SPL、时间范围、条数检索日志。测试环境走 sit-aliyun-log-query。当用户要求"查阿里云生产日志""查 SLS 生产日志""查正式环境日志""按 traceId/订单号/手机号查生产日志"时使用。
version: 2.0.0
---

# 阿里云日志查询（SLS · 生产）

用 `aliyun-log-python-sdk` 查询**生产环境**阿里云日志服务，可列举 project、logstore、topic 并按条件检索。

> **环境：只查生产。** `config.json` 里只有 `openapi@allcitygo.onaliyun.com` 一套 AccessKey 和一个 endpoint（`cn-hangzhou-finance.log.aliyuncs.com`），没有 SIT 那套配置，脚本也没有环境开关——不要用它找测试环境数据。技能名的 `prod-` 前缀就是标明这件事。
>
> 查测试环境走 `sit-aliyun-log-query`（`sityun-logs/qrcode`，账号 `openapi@citytsm`）；地铁生产日志走 `prod-metro-log-query`（`metro-*` project，endpoint `cn-shanghai`），不在本技能这套里。

## 文件位置

```
skills/prod-aliyun-log-query/
├── SKILL.md
├── query_aliyun_log.py   # 主程序（读同目录 config.json，环境由配置文件决定）
├── config.example.json   # 脱敏模板（占位符密钥，可提交）
└── config.json           # 真实配置（含 AccessKey 明文，已 .gitignore，不提交）
```

## 依赖

```bash
pip install aliyun-log-python-sdk
```

## 首次使用

`config.json` 不入库。新环境先复制模板再填真实 AccessKey：

```bash
cd skills/prod-aliyun-log-query
cp config.example.json config.json
```

## 运行方式

```bash
cd skills/prod-aliyun-log-query

# 列出账号下所有 project
python query_aliyun_log.py --list-projects

# 列出某 project 的 logstore
python query_aliyun_log.py -p ecard --list-logstores ecard

# 列出某 logstore 的 topic（默认统计近 1 天，可用 --from 扩大）
python query_aliyun_log.py -p ecard -l citytsm-oper --list-topics --from=-7d

# 按关键词查最近 2 天，最多 50 条
python query_aliyun_log.py -p ecard -l citytsm-qrcode -q "traceId" --from=-2d -n 50

# 指定绝对时间；-n 超过 100 会自动翻页取满
python query_aliyun_log.py -p ecard -l citytsm-qrcode -q "订单号" \
  --from="2026-10-29 00:00:00" --to="2026-10-29 23:59:59" -n 300

# 只看某 topic、按时间倒序
python query_aliyun_log.py -p ecard -l citytsm-base --topic citytsm-tcapp-gateway \
  -q "*" --from=-1h --reverse -n 20

# SPL 分析语句（含 | 时单次请求，行数受 SQL LIMIT 控制）
python query_aliyun_log.py -p ecard -l citytsm-qrcode -q '* | SELECT count(*) AS c' --from=-1h

# JSON 输出（Windows 建议重定向到文件，避免控制台编码问题）
PYTHONIOENCODING=utf-8 python query_aliyun_log.py -p ecard -l citytsm-qrcode \
  -q "*" --from=-1h --json > logs.json
```

> `--from=-2d` 必须用等号，否则以 `-` 开头的值会被 argparse 当成选项。

## 参数说明

- `--env`：**只是护栏**，不参与选环境（配置文件里只有一个环境）。传对（`prod`）忽略，传错（`sit`）直接报出该用哪个技能。
- `--project` / `-p`、`--logstore` / `-l`：查询必需；列举 project 时不需要。
- `--topic`：按 `__topic__` 精确过滤。
- `-q/--query`：SLS 检索语句，默认 `*`（全部）。支持 `key:value`、`and/or`、引号短语；含 `|` 视为 SPL 分析语句。
- `--from` / `--to`：支持 `-1h`/`-30m`/`-2d`、`now`、unix 时间戳、`YYYY-MM-DD[ HH:MM:SS]`。`--from` 默认 `-1h`（`--list-topics` 默认 `-1d`），`--to` 默认 `now`。
- `-n/--line`：条数上限，默认 100。普通检索超过 100 自动按 100/页翻页；SPL 语句由 SQL `LIMIT` 控制。
- `--offset`：起始偏移。
- `--reverse`：时间倒序（最新在前）。
- `--json`：JSON 输出，数组（`time`/`topic`/`contents`）。
- `--endpoint`：覆盖接入点（默认 `cn-hangzhou-finance.log.aliyuncs.com`）；只有排查跨地域项目时才需要。
- `--list-projects`（别名 `--discover`）/ `--list-logstores <project>` / `--list-topics`：列举类命令。

## 配置项（config.json）

```json
{
  "env": "prod",
  "account": "openapi@allcitygo.onaliyun.com",
  "endpoint": "cn-hangzhou-finance.log.aliyuncs.com",
  "accessKeyId": "<ak>",
  "access_key": "<sk>",
  "default_from": "-1h",
  "default_line": 100,
  "note": "生产应用日志(华东1金融云): project=ecard, ..."
}
```

- `env` 只是输出前缀和 `--env` 校验用的标签；`account` 仅作备注；鉴权只用 `accessKeyId` / `access_key`。
- 本技能**只放生产密钥**。测试环境密钥在 `sit-aliyun-log-query/config.json`，不要往这里加第二个环境。

## 已知日志位置

```
env       prod
endpoint  cn-hangzhou-finance.log.aliyuncs.com   # 华东1金融云(杭州)，注意不带 -1
project   ecard
logstore  citytsm-base   # 网关等：topic=citytsm-tcapp-gateway
          citytsm-oper   # 权益/运营类：topic=equities-core、equities-bm
          citytsm-qrcode # 乘车码及大批业务服务：topic=<服务名>
          test           # 项目管理 citytsm-pm：topic=citytsm-pm（名字像测试库，实为生产）
```

> `ecard` 项目下有 40 个 logstore，按业务域拆分（base/oper/pay/qrcode/new-receipt/…），
> **服务日志不在固定 logstore 里**，找不到 topic 时要逐个 logstore 列 topic。

```bash
# 网关日志
python query_aliyun_log.py -p ecard -l citytsm-base --topic citytsm-tcapp-gateway \
  -q "ERROR" --from=-1h --reverse

# 列某 logstore 的服务 topic
python query_aliyun_log.py -p ecard -l citytsm-oper --list-topics --from=-1d
```

### 项目管理 citytsm-pm

```
project   ecard
logstore  test
topic     citytsm-pm     # 采集路径 /opt/logs/citytsm-pm/<yyyyMMdd>/citytsm-pm.log
```

```bash
# 按 traceId 拉一次请求的全链路（MyBatis SQL 以 DEBUG 落在这里）
python query_aliyun_log.py -p ecard -l test --topic citytsm-pm -q "<traceId>" --from=-2h -n 100

# 控制台同款查询：* and <traceId> and __topic__: citytsm-pm
python query_aliyun_log.py -p ecard -l test -q "* and <traceId> and __topic__: citytsm-pm" --from=-2h

# 当天日志文件按日期分目录，跨天回查用绝对时间更准
python query_aliyun_log.py -p ecard -l test --topic citytsm-pm -q "<traceId>" \
  --from="2026-11-19 00:00:00" --to="2026-11-19 23:59:59" -n 200
```

> `test` 这个 logstore 上 `--list-topics` 只会返回 `null`（`__topic__` 没建可用于列举的索引），
> **列不出 `citytsm-pm` 不等于该 topic 不存在**，按上面的定位直接查即可。

## 排查技巧

1. 不知道日志落在哪：先 `--list-projects`，再 `--list-logstores ecard`，最后 `--list-topics --from=-7d`。
2. 拿不到 topic 但确实有数据：该 logstore 可能没给 `__topic__` 建索引，直接按关键词 `-q` 查即可。
   `--list-topics` 返回 `null` 或空也属此类（如 `ecard/test` 的 `citytsm-pm`），**不能据此判定 topic 不存在**。
3. **全文索引不按 `.` 切词**：裸搜 Java 类名（`RedisSystemException`、`DispatchController`）恒 0 命中，
   要搜**完整 FQCN** 或**加引号的空格短语**（`"Error running script"`）。
4. **中文关键词从 Git Bash 传进去常恒 0 命中**（argv 编码打烂），改用 ASCII 锚点，或 `PYTHONIOENCODING=utf-8` + `--json` 落文件后本地 grep。**报"0 条"之前先确认关键词是不是中文。**
5. 返回 0 条还要检查时间范围与索引，以及**那个日志级别是否被采集**（WARN 不一定入库）。
6. `SignatureNotMatch`：AccessKey ID 与 Secret 不配对（或密钥已禁用/轮换），需核对 `config.json`。
7. `ProjectNotExist`：先怀疑**端点地域不对**，再怀疑权限。金融云端点写错时同样是这个报错，且带 `-1` 的端点能解析成功但指向另一个地域。
8. 地域命名容易搞混（按阿里云规则 华东1=杭州、华东2=上海）：
   - 华东1金融云 → `cn-hangzhou-finance.log.aliyuncs.com`（**ecard 在这里**）
   - 华东2金融云 → `cn-shanghai-finance-1.log.aliyuncs.com`
   - 普通云 → `cn-hangzhou`（**SIT 在普通云，本技能查不到**）
9. 用 `cn-shanghai.log.aliyuncs.com` 枚举只会看到平台类项目（cms / sas-log / itsm / actiontrail / drds-audit / vpc 流日志），据此会误判"生产没有业务日志"。
10. `IndexConfigNotExist`：该 logstore 未开索引，SQL 检索不可用，只能做列举或换有索引的库。
11. `| SELECT count(*)` 在超大窗口会静默少算（-30d 比 -120d 返回更多），跨月结论要分段查。

## 安全提示

- `config.json` 含 AccessKey 明文，已在 `.gitignore` 中排除，**不要提交**；仓库只保留脱敏模板 `config.example.json`。
- 密钥轮换时只改本地 `config.json`，模板保持占位符。
