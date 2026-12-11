---
name: sit-aliyun-log-query
description: 阿里云日志服务(SLS)测试环境(SIT)查询工具，基于 aliyun-log-python-sdk，只连 SIT(citytsm 账号，cn-hangzhou endpoint，project sityun-logs)。支持列出 project、logstore、topic，按关键词/SPL、时间范围、条数检索日志。部分测试服务未接入 SLS(如权益中心后管 citytsm-sys-equities)，改用 uniterm MCP 直接读服务器上的日志文件。生产环境走 prod-aliyun-log-query。当用户要求"查阿里云测试日志""查 SIT 日志""查 sityun 日志""按 traceId/订单号/手机号查测试环境日志"时使用。
version: 1.1.0
---

# 阿里云日志查询（SLS · SIT 测试环境）

用 `aliyun-log-python-sdk` 查询**测试环境（SIT）**阿里云日志服务，可列举 project、logstore、topic 并按条件检索。

> **环境：只查 SIT。** `config.json` 里只有 `openapi@citytsm.onaliyun.com` 一套 AccessKey 和一个 endpoint（`cn-hangzhou.log.aliyuncs.com`），没有生产那套配置，脚本也没有环境开关——不要用它查生产数据。
>
> 查生产走 `prod-aliyun-log-query`（华东1金融云，project `ecard`）；SIT 数据库走 `sit-database-query`；地铁测试链路的卡管应用日志**不在**这套 SLS 里，要从测试机上的日志文件取（见 `sit-metro-deploy` 的路径定位）。技能名的 `sit-` 前缀就是标明这件事。
>
> **另外，SLS 只覆盖部分服务**：测试环境有些服务压根没接进 SLS（已确认的如权益中心后管 `citytsm-sys-equities`）。这类日志改用 **uniterm MCP 直接读服务器上的日志文件**，见下面「SLS 取不到的服务」。

## 文件位置

```
skills/sit-aliyun-log-query/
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
cd skills/sit-aliyun-log-query
cp config.example.json config.json
```

## 运行方式

```bash
cd skills/sit-aliyun-log-query

# 列出账号下所有 project
python query_aliyun_log.py --list-projects

# 列出某 project 的 logstore
python query_aliyun_log.py -p sityun-logs --list-logstores sityun-logs

# 列出某 logstore 的服务 topic（默认统计近 1 天，可用 --from 扩大）
python query_aliyun_log.py -p sityun-logs -l qrcode --list-topics --from=-7d

# 查某服务最近 1 小时日志
python query_aliyun_log.py -p sityun-logs -l qrcode --topic citytsm-tcapp-gateway \
  -q "*" --from=-1h --reverse -n 50

# 按关键词/错误级别
python query_aliyun_log.py -p sityun-logs -l qrcode --topic equities-core -q "ERROR" --from=-2h --reverse

# 指定绝对时间；-n 超过 100 会自动翻页取满
python query_aliyun_log.py -p sityun-logs -l qrcode -q "订单号" \
  --from="2026-10-29 00:00:00" --to="2026-10-29 23:59:59" -n 300

# SPL 分析语句（含 | 时单次请求，行数受 SQL LIMIT 控制）
python query_aliyun_log.py -p sityun-logs -l qrcode -q '* | SELECT count(*) AS c' --from=-1h

# JSON 输出（Windows 建议重定向到文件，避免控制台编码问题）
PYTHONIOENCODING=utf-8 python query_aliyun_log.py -p sityun-logs -l qrcode \
  -q "*" --from=-1h --json > logs.json
```

> `--from=-2d` 必须用等号，否则以 `-` 开头的值会被 argparse 当成选项。

## 参数说明

- `--env`：**只是护栏**，不参与选环境（配置文件里只有一个环境）。传对（`sit`）忽略，传错（`prod`）直接报出该用哪个技能。
- `--project` / `-p`、`--logstore` / `-l`：查询必需；列举 project 时不需要。
- `--topic`：按 `__topic__` 精确过滤。
- `-q/--query`：SLS 检索语句，默认 `*`（全部）。支持 `key:value`、`and/or`、引号短语；含 `|` 视为 SPL 分析语句。
- `--from` / `--to`：支持 `-1h`/`-30m`/`-2d`、`now`、unix 时间戳、`YYYY-MM-DD[ HH:MM:SS]`。`--from` 默认 `-1h`（`--list-topics` 默认 `-1d`），`--to` 默认 `now`。
- `-n/--line`：条数上限，默认 100。普通检索超过 100 自动按 100/页翻页；SPL 语句由 SQL `LIMIT` 控制。
- `--offset`：起始偏移。
- `--reverse`：时间倒序（最新在前）。
- `--json`：JSON 输出，数组（`time`/`topic`/`contents`）。
- `--endpoint`：覆盖接入点（默认 `cn-hangzhou.log.aliyuncs.com`）；只有排查跨地域项目时才需要。
- `--list-projects`（别名 `--discover`）/ `--list-logstores <project>` / `--list-topics`：列举类命令。

## 配置项（config.json）

```json
{
  "env": "sit",
  "account": "openapi@citytsm.onaliyun.com",
  "endpoint": "cn-hangzhou.log.aliyuncs.com",
  "accessKeyId": "<ak>",
  "access_key": "<sk>",
  "default_from": "-1h",
  "default_line": 100,
  "note": "SIT 应用日志: project=sityun-logs logstore=qrcode topic=<服务名>"
}
```

- `env` 只是输出前缀和 `--env` 校验用的标签；`account` 仅作备注；鉴权只用 `accessKeyId` / `access_key`。
- 本技能**只放 SIT 密钥**。生产密钥在 `prod-aliyun-log-query/config.json`，不要往这里加第二个环境。

## 已知日志位置

```
env       sit                # 账号 openapi@citytsm，普通云 cn-hangzhou（非金融云）
project   sityun-logs        # 该 project 只有 qrcode 一个 logstore
logstore  qrcode
topic     <服务名>            # 如 equities-core、citytsm-tcapp-gateway、physical-card-app、citytsm-sys-order
```

一个 logstore 承载 140+ 个服务的 topic（2026-12-11 实测近 7 天 144 个），字段为 `content` + `__topic__`，另有 `__tag__:__hostname__` / `__tag__:__path__` 等采集标签。服务名和 `sit-124-deploy` 里的部署目录名一致，不确定就先 `--list-topics --from=-7d` 捞一遍。

```bash
# 列全部服务 topic
python query_aliyun_log.py -p sityun-logs -l qrcode --list-topics --from=-7d

# 判某服务是否接了 SLS（窗口要给足，服务当天没跑也不出列）
python query_aliyun_log.py -p sityun-logs -l qrcode --list-topics --from=-7d | tr ',' '\n' | grep -i equit
```

> **列不出这个 topic ≠ 服务没日志**：SLS 只接了部分服务。已确认**没接进来**的是权益中心后管
> `citytsm-sys-equities`（近 7 天权益类只有 `equities-core`，无 `citytsm-sys-equities` / `equities-bm`），
> 这类走下面「SLS 取不到的服务」，别据此断定服务没跑或没报错。

## SLS 取不到的服务：用 uniterm 从服务器取日志

测试环境自有业务的机器（sityun124 / 206 / 207 / 208）走堡垒机 `8.139.6.141:2222`，
本机 uniterm 里已有连好的会话。**先用 `mcp__uniterm__list_sessions` 找会话、`uniterm_capture` 看提示符确认在哪台机器**
——标题叫 `sit-124-yun` 的会话可能已经 `ssh` 跳到 sityun208 了（提示符形如 `tsm@sityun208[ubu]:<cwd>$`），别在已落地的会话里再跳一次。

### 已知服务器日志位置

| 服务 | 机器 | 日志目录 | 主日志文件 |
|---|---|---|---|
| 权益中心后管 `citytsm-sys-equities`（子模块 `equities-bm`） | **sityun208** | `/opt/citytsm-oper/citytsm-sys-equities/equities-bm/logs` | **`<yyyyMMdd>/equities-manager-bm.log`** |

> 目录布局是「`logs/` 下按日期开子目录，日期目录里的文件名是**日志名而不是服务名**」（这里是 `equities-manager-bm.log`，
> 和部署目录名 `citytsm-sys-equities` / `equities-bm` 都不一样）。**当天全量在日期目录里**（2026-12-11 实测 `20261211/equities-manager-bm.log` 已 3.7 MB），
> `logs/` 根目录另有 `console.log`（实测 50 KB 且在持续追加，口径未核）和 `gc-*.log.N.current`（JVM GC 日志），别看错文件。

```bash
# 在 sityun208 的会话里（session_id 取 list_sessions 的结果）
ls -lt --time-style=+%H:%M /opt/citytsm-oper/citytsm-sys-equities/equities-bm/logs | head   # 找日期目录
ls -lt /opt/citytsm-oper/citytsm-sys-equities/equities-bm/logs/$(date +%Y%m%d)               # 看当天文件
grep -c ERROR  20261211/equities-manager-bm.log                                              # 先量级，当天实测 71
grep -n "09fcb1ced0fa4f3d896e137e67a30677" 20261211/equities-manager-bm.log                  # 按 traceId
tail -n 200 20261211/equities-manager-bm.log | cut -c1-190                                   # 防超长行刷屏
```

行格式（和 SLS 的 `content` 一致，可直接套同一套正则）：

```
2026-12-11 10:25:00.678 INFO  [09fcb1ced0fa4f3d896e137e67a30677,] 730448 --- [Thread-35] com.citytsm.operation.equities.manager.bm.task.QingdaoVoucherCheckTask : 青岛券上传对账任务,
```

- `[traceId,spanId]` 在第一个方括号里，**空的是 `[,]`**，按 traceId 捞之前先确认那一行确实带；
- 服务器上的文件**中文正常显示**（SLS 侧部分服务入库即乱码，见排查技巧第 3 条），所以中文关键词在这条路上可以直接 grep。

### uniterm 用法实测要点

- `uniterm_exec` 是**往你正在用的终端里打字**，会给前台会话插命令；只想知道现状（在哪台机、上一个命令的输出）用只读的 `uniterm_capture`。
- 远程退出码要自己在命令尾巴带上 `; echo "RC=$?"`，否则拿不到。
- 输出会按 `head_lines`/`tail_lines` 截断，长日志一律 `grep`/`tail` + `cut -c1-N` 收窄，别 `cat`。
- **别在 exec 的命令里写 `rm`**（宿主会拒绝执行）。
- 不知道日志文件在哪个路径时，走 `sit-124-deploy` 的 `./deploy.sh -f <服务名>`（只读）反查 `script_path` / `code_path`。

## 排查技巧（SIT 实测）

1. **全文索引不按 `.` 切词**：裸搜 Java 类名（`RedisSystemException`、`CorsOriginFilter`）恒 0 命中，
   要搜**完整 FQCN**（`org.springframework.data.redis.RedisSystemException`）或**加引号的空格短语**（`"Error running script"`）。
2. **中文关键词从 Git Bash 传进去常恒 0 命中**（argv 编码打烂），而库里确实有中文。改用 ASCII 锚点，
   或 `PYTHONIOENCODING=utf-8` + `--json` 落文件后本地 grep。**报"0 条"之前先确认关键词是不是中文。**
3. **`physical-card-app` 的日志正文中文在入库时就已是乱码**，`PYTHONIOENCODING=utf-8` 也救不回来，
   按 `入参`/`响应` 这类中文锚点判请求/响应行恒 0 命中。改用**结构锚点**：`'[{"bizNo"'` = 入参行、`'{"success"'` = 返回行。
4. **全角标点会吃掉方法名**：正文是 `请求:isUserCertifyIdentifyPass，参数：[...]`，全角 `，` 不是索引分隔符，
   实际 token 是 `isUserCertifyIdentifyPass，参数`，**裸搜方法名 0 命中**不等于该分支没跑到。
   可靠做法：先用能命中的词（action 名、卡号、URL 片段）捞到行，正则取 `[physical-card-app,<traceId>,<spanId>]` 里的 traceId，再 `-q "<traceId>"` 拉整条 trace 本地解析。
5. **按城市/业务关键词过滤会丢掉响应行**（响应 JSON 里没有 `cityCode` 字段），"看不到返回"是查询形式的假阴性；要成对看就按 traceId 查。
6. **token 是整串、不拆子串**：`S0320200` 与 `320200` 是两条不同 token，搜短的那串只会命中 JSON 里的 `cityId`。
7. 量大时在 SLS 里堆关键词不如 `-n 3000 --json` 落文件后本地解析。
8. 拿不到 topic 但确实有数据，两个成因分开排：该 logstore 没给 `__topic__` 建索引（直接按关键词 `-q` 查即可，
   `--list-topics` 返回 `null` 或空**不能据此判定 topic 不存在**）；或该服务压根没接进 SLS（如 `citytsm-sys-equities`），
   走上面「SLS 取不到的服务」用 uniterm 从服务器文件取。
9. 返回 0 条还要检查时间范围与索引，以及**那个日志级别是否被采集**（WARN 不一定入库）。
10. SLS SQL 不能引用 tag 列（`SELECT DISTINCT "__tag__:__hostname__"` 报 `ParameterInvalid`）；
    要看机器名/日志路径就从原始返回的 `__tag__:__hostname__`、`__tag__:__path__` 字段读。
11. `SignatureNotMatch`：AccessKey ID 与 Secret 不配对（或密钥已禁用/轮换），需核对 `config.json`。
12. `ProjectNotExist`：先怀疑**端点地域不对**。SIT 在普通云 `cn-hangzhou`；
    金融云项目（生产 `ecard`）在 `cn-hangzhou-finance.log.aliyuncs.com`，本技能查不到，走 `prod-aliyun-log-query`。
13. `IndexConfigNotExist`：该 logstore 未开索引，SQL 检索不可用，只能做列举或换有索引的库。
14. `| SELECT count(*)` 在超大窗口会静默少算，跨月结论要分段查。

## 安全提示

- `config.json` 含 AccessKey 明文，已在 `.gitignore` 中排除，**不要提交**；仓库只保留脱敏模板 `config.example.json`。
- 密钥轮换时只改本地 `config.json`，模板保持占位符。
