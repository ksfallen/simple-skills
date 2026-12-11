---
name: sit-124-deploy
description: 通过 JumpServer 堡垒机部署 SIT 测试环境的自有业务服务（地铁业务不在这套环境）。当用户要求部署自有业务服务、重启服务、查看服务状态、新增服务配置、查某个服务/仓库的代码目录或发布脚本在哪个路径、修改部署工具时使用；地铁业务服务部署走 sit-metro-deploy，两者跳板机与目标机不同，不可混用。支持交互式和非交互式部署。
version: 1.0.0
---

# JumpServer 部署工具使用指南

> **适用范围**：SIT 测试环境的**自有业务**服务部署。链路是本地 → `8.139.6.141:2222` 跳板机 → 目标机 `sityun124`。地铁业务服务（南京地铁乘车码全链路那些）不在这套环境，走 `sit-metro-deploy`（跳板机 `jump.unservice.net:2222`）。两个技能的触发词很像，选错就是往另一套环境发版。

## 工具位置

```
skills/sit-124-deploy/
├── SKILL.md
├── deploy.py              # 主程序
├── deploy.sh              # 启动脚本
├── deploy_config.json     # 跳板机凭据(jump) + 服务注册表，含明文口令，不入库
└── deploy_config.example.json  # 脱敏模板（jump.password 为占位符），可提交
```

> 首次使用：`cp deploy_config.example.json deploy_config.json`，填入 `jump.password`（口令已不再硬编码在脚本里，缺失时工具会直接报错提示）。

> 路径相对技能根目录，工具随技能一起分发：仓库侧技能目录直接挂在仓库根下（`<仓库根>/sit-124-deploy/`，没有 `skills/` 中间层），已安装副本在 `~/.qoder/skills/sit-124-deploy/`，两边内容一致，用仓库根的 `sync_skill.sh` 同步。下面所有命令都在本技能目录下执行。

## 运行方式

```bash
# 交互式部署（选服务 → 选操作）
./deploy.sh

# 列出已注册服务（不连接跳板机）
./deploy.sh -l

# 部署指定服务（显示操作菜单）
./deploy.sh -s equities-core

# 直接执行操作
./deploy.sh -s equities-core -a deploy      # 打包部署
./deploy.sh -s equities-core -a restart     # 重启
./deploy.sh -s equities-core -a verify      # 验证状态
./deploy.sh -s equities-core -a stop        # 停止
./deploy.sh -s equities-core -a start       # 启动
./deploy.sh -s equities-core -a issue       # 发布

# 切换分支后部署
./deploy.sh -s equities-core -b develop -a deploy

# 只读检索 /opt（不碰进程、不改文件）
./deploy.sh -f equities
./deploy.sh -f gateway -d citytsm-base
./deploy.sh -f /opt/citytsm-base/citytsm-pm
./deploy.sh -f <仓库绝对路径>/.git/logs/HEAD --tail
```

## 可用操作

deploy / issue / start / stop / restart / verify

默认操作是 deploy。

## 合并本地分支到 develop 部署后，切回原分支

「把这个分支合到 develop 部署一轮」是一条链，收尾必须回到原分支：特性分支提交 → `git merge --no-ff` 进 develop → 推 `origin`（SIT 从 `origin/develop` 构建，只合不推等于没合）→ `./deploy.sh -s <服务> -a deploy` → **本地仓库 `git checkout` 回原来的特性分支**。

- 动手前先 `git rev-parse --abbrev-ref HEAD` 记下原分支，收尾用记下的这个值，不凭印象。
- `-b <分支>` 和配置里的 `branch` 只作用于服务器上 `code_path` 那份 checkout（工具在里面跑 `git fetch/checkout/pull`），**不碰本地仓库**——合并期间本地是停在 develop 上的，只能自己切回去。
- 部署结果出来（含下一节的完成表）之后立刻切回；`deploy` 失败或被中断同样要切回，不留人在 develop 上。
- 他在 IDEA 里并发编辑同一批文件，停在 develop 会让后续改动落错分支；工作区里未提交的改动会自己跟过去，**不要 stash、不要 restore、不要 clean**。
- 收尾只允许 `git checkout <记下的分支>` 这一条本地 git 写操作，其它破坏性 git 动作仍受下面「安全约束」限制。

## 部署完成输出（必须给这张表）

部署收尾时按下列五列逐行汇报每台**运行服务**的机器（只构建分发的 sityun124 不出行），缺一列就去取证，不要凭印象填：

| 运行机 | IP | 端口 | pid | 时间 |
| --- | --- | --- | --- | --- |
| sityun151 | 10.0.89.151 | 9005 | 2954091 | 2026-11-11 15:58 |

各列都在 `./deploy.sh -s <服务> -a verify` 的输出里，一次拿全：

- **运行机 / IP**：每台一个 `====<运行机>(<IP>) ...` 块头（前面还有一行裸 `<运行机>`），IP 直接读块头，不需要额外探测。
- **端口 / pid**：块内 `tcp6 0 0 :::9005 :::* LISTEN 2954091/java` 这一行，`:::` 是 IPv6 通配，端口取 `9005`、pid 取 `LISTEN` 后面那个数；再用 `<jar>.run: <pid>` 行与 `ps` 行的首列互相印证。
- **时间**：块内 `....jar (2026-11-11 15:58)` 括号里的时间，即 jar 落盘时间；不是 `ps` 行的进程启动时间（`Wed Nov 11 15:58:09 2026`）。
- **只构建分发的机器不出行**：sityun124 负责 `mvn clean` / `mvn package` 后 rsync 给远端机并触发重启，本身不跑服务，没有端口/pid/jar 落盘时间可报。完成表只列真正运行服务的机器（sityun151 / sityun206），不要为 sityun124 补一行 `—`，也不要把它的构建计时（`=== sityun124 ===` 块的开始/结束/耗时）当运行状态汇报。
- 没有 LISTEN 行（服务未启动或被权限过滤看不到）时端口/pid 写 `—` 并在表下说明；控制台是 GBK，中文串 grep 匹配不到，取 IP 用 ASCII 正则，例如 `grep -aoE "====sityun[0-9]+\(([0-9]{1,3}\.){3}[0-9]{1,3}\)"`。

## 只读检索 /opt（代码目录 + 发布脚本）

`-f` 走同一条堡垒机链路，但**只读**：`for d in <glob>` 找 `.git`、`git rev-parse/log/status`、`find` 列可执行脚本、`grep` 取脚本变量、`ls`/`head` 看目录或脚本内容。不登录其它机器、不部署、不写任何东西，可放心单独使用（约 13s 一次）。

### 用法

```bash
./deploy.sh -f equities                          # 关键词检索整个 /opt
./deploy.sh -f gateway -d citytsm-base           # 只在一个域目录里搜
./deploy.sh -f equities-bm                       # 服务目录名（仓库里没有这个词，走兜底）
./deploy.sh -f /opt/citytsm-base/citytsm-pm      # 给绝对路径：列目录；是文件则再给前 80 行
./deploy.sh -f /opt/citytsm-base/citytsm-pm/code/citytsm-pm/.git/logs/HEAD --tail   # 文件末尾 60 行
```

关键词只允许字母数字和 `._-`（≥2 字符），路径只允许 `/opt/` 开头，越界直接拒绝执行。给 jar/zip 这类二进制路径只回 `ls -l`（前 256 字节含 NUL 就不打内容），不会喷屏；判分支什么时候动过就 `--tail` 看 `.git/logs/refs/heads/<分支>` 末尾。

**仓库路径 0 命中会自动兜底**：改按「服务目录名」检索（即 `code/` 的同级目录），先给出服务目录 + 它自己的发布脚本变量（含 `startok_text`）+ 该脚本实际用的仓库，再接常规的仓库结果块。现网一个 `code/` 常同时服务多个目录（`citytsm-sys-equities/equities-bm`、`operation-parent/equities-bm` 都用父级的 code），仓库路径里不含这些目录名，兜底才查得到。

### 目录规律（sityun124 实测，约 170 个仓库）

```
/opt/<域>/<服务>/code/<仓库>/.git        ← 代码工作副本（git 在这里）
/opt/<域>/<服务>/<服务>/<脚本>           ← 发布脚本（无扩展名、可执行）
/opt/<域>/<服务>/*.jar + *.jar.run       ← 运行包与 pid
```

- 域目录：`citytsm-base` / `citytsm-oper` / `citytsm-qrcode` / `citytsm-pay` / `citytsm-card` / `citytsm-cloud` / `citytsm-product` / `other` / `zhenjiang*` / `mock`。
- **仓库名 ≠ 服务名**：`equities-talent/code/operation-parent`（一个仓库出 equities-core、equities-bm 两个 jar）、`cloud/code/citytsm-cloud`（出 module-system 等）；`<服务>` 那层目录是部署运行目录，不是代码。
- 检索匹配整条路径：`-f equities` 命中 `citytsm-sys-equities` 和 `equities-talent`，要看注册项 `equities-core` 用的那个仓库得 `-f operation-parent`。
- 检索用 glob 而不是 `find /opt`：全量遍历实测 17s+，且管道里 `sort` 缓冲会让前 60s 没有任何输出，正好撞上会话的空闲判定被掐断。`.jenkins` 的 workspace 同名，已排除。
- 一个仓库可能有多份 checkout（如 `operation-parent` 在 `citytsm-oper/operation-parent` 和 `citytsm-oper/equities-talent` 各一份，分支不同），逐块看清基目录再决定部署哪个。

### 每个命中会给什么

仓库绝对路径、基目录、当前分支、最新提交、远端地址、未提交改动数、发布脚本候选（`<目录>/<同名文件>` 优先，`.bak*` / `.orig` / `~` 已过滤）、jar 名，以及脚本自己声明的 `code_dir` / `jar_name` / `pro_port` / `deploy_host` / `issue_hosts` / `startok_text`。

- **已注册服务**：回显 `deploy_config.json` 里现用的 `script_path` / `script_name` / `branch`，并给出 `./deploy.sh -s <服务> -a verify`。
- **未注册服务**：给一段可直接粘贴的注册片段（`script_path` = 脚本所在目录，`script_name` = 脚本文件名）。
- 分支不是 `develop`/`stable`（实测有 `nanping_talent_master` 这类）要**明确提示用户**：部署脚本构建的就是当前 checkout 分支，不代表 SIT 现状。
- 未提交改动数非 0 也要提示：发布脚本会 `reset --hard` + `clean -fd`，改动会被清掉。
- `script_path` 是脚本的工作目录，现网两种写法都有（`base` + `equities-bm/equities-bm`，或 `base/equities-bm` + `equities-bm`）；照 `-f` 输出填，填完先 `verify` 再 `deploy`。
- 前端仓库和前端发布脚本在 `tsm-227`（10.0.0.227），不在这条跳板机链路上；查那台机走 `citytsm-find-repo`。

## 新增服务

现网取证 → 写配置 → 同步两份副本 → 本地校验。**别按服务名猜路径**：仓库名和 `<服务>` 目录名经常不一致（`equities-core` 用的仓库是 `operation-parent`，`citytsm-module-system` 用的是 `citytsm-cloud`）。

1. **查目录**：`./deploy.sh -f <关键词>`（只读，约 13s）。命中整条路径，同一仓库有多份 checkout 时会出多块（如 `physical-card-app` 与 `physical-card-app-finance` 同仓库、不同分支不同端口），按「基目录」逐块确认要接哪一份。
2. **核对脚本**：`./deploy.sh -f /opt/<域>/<服务>/<脚本名>` 打开脚本正文，看 `code_dir` / `jar_name` / `pro_port` / `issue_hosts` / `startok_text`——端口和运行机以脚本为准，`startok_text` 里的 Application 名可用来定 `label`。
3. **写 `deploy_config.json`**：`services` 下加一段，`-f` 对未注册服务给的「注册用」片段改个 label 就能贴。

```json
"physical-card-app": {
  "script_name": "physical-card-app",
  "script_path": "/opt/citytsm-qrcode/physical-card-app",
  "code_path": "/opt/citytsm-qrcode/physical-card-app/code/physical-card-app",
  "branch": "develop",
  "label": "实体卡应用"
}
```

字段说明：
- 服务名（键）：用现网 `<服务>` 目录名（和脚本名、jar 名对得上），不用仓库名
- `script_path`: 执行部署命令时 cd 到的目录，即发布脚本所在目录（脚本里的 `$bash_path` 就是它）
- `script_name`: 脚本相对 `script_path` 的路径（如 `equities-bm/equities-bm`）
- `code_path`: 第 1 步给的仓库绝对路径（分支管理和 mvn 构建用）
- `branch`: 第 1 步报的当前分支；不是 `develop`/`stable` 的要明确告诉用户
- `label`: 中文服务名，仅显示用

4. **同步两份副本**：改仓库侧 `D:/dev/code/simple-skills/sit-124-deploy/deploy_config.json`，然后 `./sync_skill.sh sit-124-deploy` 同步到 `~/.qoder/skills`（`deploy_config.json` 在同步范围内）。只改一侧会让两个入口行为不一致。
5. **本地校验**：`./deploy.sh -l` 能列出新服务；没列出来通常是 JSON 多了尾部逗号。
6. **首次接入只跑只读动作**：`-a verify` 通路即可。注意 `-a <动作>` 会先在 `code_path` 上 `git fetch/checkout/pull`，那已经是改服务器状态；`deploy` / `issue` / `restart` / `stop` 只在用户明确要求时执行。
7. 把新服务补进下面的「当前已注册服务」清单，带上运行机和端口。

## 当前已注册服务

- equities-core (权益中心) [develop] — 同步到 sityun124 + sityun151，端口 9005
- citytsm-pm (项目管理) [stable] — 同步到 sityun124 + sityun206，端口 9210
- citytsm-sys-equities (权益中心后管) [develop]
- citytsm-sys-advert (广告后管) [stable]
- citytsm-module-system (云枢系统管理) [stable]
- citytsm-tcapp-gateway (小程序网关) [develop]
- physical-card-app (实体卡应用) [develop] — 同步到 sityun124 + sityun208，端口 8065（同名仓库还有 `physical-card-app-finance` 一份 checkout，端口 8165，分支 stable）
- physical-card-message (实体卡消息) [develop] — 同步到 sityun124 + sityun206，端口 8195
- physical-card (实体卡核心) [develop] — 同步到 sityun124 + sityun207，端口 8196

> `physical-card-message` 与 `physical-card` 同属仓库 `physical_card_message`，但现网是**两份独立 checkout、各自切自己的分支**（2026-12-10 起均跟 `develop`，此前分别是 `stable-message` / `stable-card`），各出一个 maven 模块的 jar（`physical-message-core` / `physical-card-core`）。两者的 `code_path` 不能互换：消息那份在 `physical-card-message/code/`，核心那份嵌在 `physical-card-message/physical-card/code/`。

## 技术架构

```
本地 → paramiko SSH → JumpServer(8.139.6.141:2222) → 交互菜单 → 目标服务器(sityun124)
```

关键实现：
- JumpServer 是开源堡垒机，登录后显示交互菜单（非普通 shell）
- 使用 `get_pty + invoke_shell` 获取伪终端
- 资产搜索：发送 `/IP` 或 `/主机名`，解析管道分隔表格（`1 | 名称 | IP`）
- 账号选择：匹配 `target_user`(tsm)，发送编号，提示符为 `ID>`
- 命令执行：通过 sentinel 标记检测命令完成
- 服务配置从 `deploy_config.json` 加载，`save_config` 会保留 services 节点

## 常见问题

- **"搜索完成 (原因: idle)"**: 正常现象，JumpServer 返回结果后 10 秒无新数据自动结束，不影响功能
- **JSON 解析失败**: 检查 deploy_config.json 是否有尾部逗号（Python json 不容忍），save_config 已改为合并写入保留 services 节点
- **`-l` 无数据**: 检查 deploy_config.json 格式是否正确
- **修改代码后测试**: 用 `./deploy.sh -l` 验证配置加载，用 `./deploy.sh -s 服务名 -a verify` 测试连接
- **`-f /opt/...` 报「只允许 /opt 下的路径」**: Git Bash 会把 `/` 开头的参数改写成 `C:/Program Files/Git/opt/...`，`deploy.sh` 已用 `MSYS_NO_PATHCONV=1` + `MSYS2_ARG_CONV_EXCL='*'` 关掉转换；绕过 `deploy.sh` 直接跑 `python deploy.py` 时要自己带上这两个环境变量。
- **`-f` 命中 0 个**: 工具已自动按服务目录名兜底；两边都空才是真没有——关键词按整条路径匹配，换更短的词或去掉 `-d`；前端仓库在 tsm-227，这台机没有。

## 安全约束（必须遵守）

本工具只做**服务部署相关操作**，不对服务器做任何修改、删除类高危动作。

- 允许的动作只有这六个：`deploy` / `issue` / `start` / `stop` / `restart` / `verify`（即 `./deploy.sh -s <服务> -a <动作>`），以及工具内置的配套 git 分支切换（fetch/checkout/pull）与 mvn 构建；不要用 `bash -c` 拼别的命令。
- 只读通道两个：`-f <关键词>` 检索代码仓库与发布脚本，`-f /opt/...` 看目录或脚本内容；两者都只做 `ls`/`find`/`grep`/`head`/`git` 查询，可作为部署前的常规取证，不需要额外确认。
- 允许在目标机执行的其它命令仅限**只读排查**：`ls`、`cat`、`head`、`tail`、`ps`、`ss`、`netstat`、`grep`、`find`（只检索不 `-delete`）、`git status/log/remote -v/rev-parse --abbrev-ref HEAD`、`test -d/-f`。
- 禁止执行（即使用户没提到也不行，需要先取得用户明确同意并说明影响）：
  - 文件与权限：`rm`、`mv`、`cp` 覆盖、`touch`/`>` 写配置、`chmod`、`chown`、`mkdir`、建软链、改 `/etc` 下任何文件
  - 进程与服务：`kill`、`pkill`、`systemctl`、`service`、重启机器或数据库实例
  - 包与环境：`yum`/`apt`、安装或卸载 JDK/Maven/Node、改 `~/.bashrc`、改 crontab
  - Git 破坏性操作：`reset --hard`、`clean`、`checkout -- <file>`、`push`、删分支、`rebase`
  - 数据库：DDL、`UPDATE`/`DELETE`、导入导出、直接改配置中心里的值
- 不在目标机留下任何临时文件、备份或日志；本地临时探测脚本（`_probe.py` 之类）用完即删。
- 动作有破坏性后果的（`deploy`/`issue`/`restart`/`stop` 会影响 SIT 运行中的服务）只在用户明确要求时执行，绝不作为"顺手验证"或"清理"的一部分；`verify` 不改服务状态，但 `-a` 通道会先在 `code_path` 上 `git fetch/checkout/pull`（动仓库工作副本），所以它不是零副作用——纯取证用 `-f`。
- 范围限制：命令只作用于 `deploy_config.json` 中已注册服务对应的 `script_path` / `code_path` 目录，不得越界操作其他目录或服务。

## 已知 Bug 修复

- **哨兵提前匹配 (已修复)**: `exec_on_target` 中 `echo 'sentinel'` 的命令回显包含完整哨兵字符串，导致在命令实际输出到达前就匹配结束。修复方法：将哨兵拆分为 `echo 'part1''part2'`，回显不含完整串但 echo 输出完整。
- **哨兵串号 (已修复)**: 哨兵原本只由 `id(cmd)` + 秒组成，两条间隔不到 1s 的命令会拿到同一个哨兵，新命令刚发出就被上一行残留回显判为完成、返回空输出（`-f` 的两段命令首当其冲）。现在哨兵带 `os.urandom` 后缀。
