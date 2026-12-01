# CentOS Stream 9 + MySQL 云服务器部署手册（个人日常工作台）

> 适用环境：内核 `5.14.0-444.el9.x86_64`（CentOS Stream 9 / RHEL 9 / Rocky 9 / AlmaLinux 9 / 腾讯云 CentOS 镜像），数据库 MySQL 8.0，个人单用户场景。
> 本文所有命令在 **服务器 root 用户** 下执行，路径统一为 `/opt/workbench`。

---

## 0. 部署架构

```
浏览器
  │ HTTPS 443（有域名）/ HTTP 80（仅 IP + Basic Auth）
  ▼
Nginx（反向代理 + Basic Auth 口令保护 + 可选 HTTPS）
  │ HTTP 127.0.0.1:8000
  ▼
FastAPI（systemd 守护，uvicorn 3 worker，只监听本机）
  │ 同时托管前端 index.html
  ▼
MySQL 8.0（本机 3306，utf8mb4，数据保留 15 天自动清理）
```

**和 Ubuntu 方案的差异（ CentOS 9 必看）**

| 项目 | Ubuntu 方案 | CentOS 9 方案（本文） |
|------|-------------|----------------------|
| 包管理 | `apt` | `dnf` |
| 数据库安装 | `apt install mysql-server` | MySQL 官方 yum 源（AppStream 默认是 MariaDB，非 MySQL） |
| Python | 3.10/3.12 | 系统自带 3.9（满足 Pydantic v2 要求） |
| HTTPS 工具 | `certbot` | EPEL 源的 `certbot` + `python3-certbot-nginx` |
| Basic Auth 工具 | `apache2-utils` | `httpd-tools`（提供 `htpasswd`） |
| **SELinux** | 无 | **默认 enforcing，必须放行 Nginx 联网，否则 502** |
| 防火墙 | ufw | `firewalld` + 云安全组都要放行 |

---

## 步骤 1：云控制台与安全组

1. 云服务器建议 **2 核 4G**，系统 CentOS Stream 9 / RHEL 9 系。
2. 云厂商控制台 **安全组** 入方向放行：`22`（SSH）、`80`（HTTP）、`443`（HTTPS）。
3. 绑定**弹性公网 IP** 或确认已有公网 IP。
4. SSH 登录：
   ```bash
   ssh root@你的服务器公网IP
   ```

## 步骤 2：系统初始化（时区、EPEL、基础软件、防火墙）

```bash
# 1) 更新系统
dnf update -y

# 2) 安装 EPEL（Certbot 依赖它）
dnf install -y epel-release
dnf update -y

# 3) 基础软件
dnf install -y python3 python3-pip python3-devel gcc make nginx git curl wget \
               policycoreutils-python-utils httpd-tools

# 4) 校准时区和时间（15 天数据保留依赖系统时间，务必做）
timedatectl set-timezone Asia/Shanghai
dnf install -y chrony
systemctl enable --now chronyd
timedatectl status        # 确认 Time zone: Asia/Shanghai，System clock synchronized: yes

# 5) 防火墙放行 HTTP/HTTPS（云安全组已开也要在这里开）
systemctl enable --now firewalld
firewall-cmd --permanent --add-service=http
firewall-cmd --permanent --add-service=https
firewall-cmd --reload
firewall-cmd --list-services    # 应看到 http https ssh dhcpv6-client

# 6) 确认 Python 版本（应为 3.9.x，满足要求）
python3 --version
```

## 步骤 3：安装 MySQL 8.0

RHEL 9 的 AppStream 默认提供的是 MariaDB，本项目连接串用 `mysql+pymysql`，MariaDB 也能兼容；但既然你本地用的是 MySQL，建议装官方 MySQL 8.0，保持一致。

```bash
# 1) 添加 MySQL 官方 yum 源（EL9）
#    若此链接失效，去 https://dev.mysql.com/downloads/repo/yum/ 复制最新 el9 的 rpm 链接
dnf install -y https://dev.mysql.com/get/mysql80-community-release-el9-1.noarch.rpm
dnf makecache

# 2) 安装 MySQL 服务
dnf install -y mysql-community-server

# 3) 启动并设开机自启
systemctl enable --now mysqld
systemctl status mysqld       # active (running)

# 4) 从日志取临时 root 密码
grep 'temporary password' /var/log/mysqld.log
```

> ⚠️ **已知坑（MySQL 8.0.46 必现）：GPG check FAILED / wrong key(s)?**
> 症状：装到 `mysql-community-*-8.0.46` 时提示 `Public key ... is not installed`、`Import of key(s) didn't help, wrong key(s)?`、`Error: GPG check FAILED`。
> 原因：MySQL 8.0.46 改用 **2023 版签名密钥**，而 EL9 系统/旧 repo 里存的是 2022 版密钥（`0x3A79BD29`），旧钥匙验不了新包。**不是网络问题，也不是 MySQL 损坏**。
> 修复（依次执行，包已在缓存无需重下）：
> ```bash
> # 1) 导入 2023 版新密钥 + 官方全量密钥环
> rpm --import https://repo.mysql.com/RPM-GPG-KEY-mysql-2023
> rpm --import https://repo.mysql.com/RPM-GPG-KEY-mysql
>
> # 2) 清缓存重建
> dnf clean all && dnf makecache
>
> # 3) 重新安装
> dnf install -y mysql-community-server
> ```
> 若仍报同样错误（系统里残留旧密钥互相干扰），先彻底清掉所有 MySQL 公钥再重装：
> ```bash
> rpm -qa gpg-pubkey | while read k; do
>   rpm -qi "$k" 2>/dev/null | grep -qi mysql && rpm -e --allmatches "$k"
> done
> rpm --import https://repo.mysql.com/RPM-GPG-KEY-mysql
> dnf clean all && dnf makecache
> dnf install -y mysql-community-server
> ```
> 不推荐 `--nogpgcheck` 绕过校验——那是把安全隐患留着，以后还会踩。

如果官方源下载失败（网络受限），用系统自带 MariaDB 替代，连接串完全一样：

```bash
dnf module reset mariadb -y
dnf module enable mariadb:10.11 -y      # 或在 CentOS Stream 9 上直接 dnf install -y mariadb-server
dnf install -y mariadb-server
systemctl enable --now mariadb
```

> 下面命令中 MySQL 和 MariaDB 通用（服务名分别是 `mysqld` / `mariadb`）。

## 步骤 4：创建数据库与用户

```bash
# 用上一步拿到的临时 root 密码登录（粘贴时不含空格）
mysql -uroot -p
```

> ⚠️ **密码策略**：MySQL 8.0 默认要求密码至少 8 位，且含大小写字母 + 数字 + 特殊符号，太简单会报 `ERROR 1819 (HY000)`。示例：`Wb@2026#Cloud!`（请换成你自己的，记牢）。

在 MySQL 提示符执行（把密码换成你自己的强密码，记下来后面要用）：

```sql
ALTER USER 'root'@'localhost' IDENTIFIED BY '你的root强密码';
CREATE DATABASE workbench DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'workbench'@'localhost' IDENTIFIED BY '你的workbench强密码';
GRANT ALL PRIVILEGES ON workbench.* TO 'workbench'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

验证连接（确认密码和库名正确）：

```bash
mysql -uworkbench -p'你的workbench强密码' -h127.0.0.1 -D workbench -e "SELECT VERSION(); SELECT 1;"
```

> ⚠️ 生产库名保持 `workbench`。后面配置里的 `ALLOW_RESET` 必须保持 `false`，任何情况下都不要对正式库调用 `/api/reset`、DELETE 或 TRUNCATE。清空测试数据只在本地 8001 端口的 SQLite 测试库上进行。

## 步骤 5：上传项目代码

在本地 `workbench` 目录执行（`scp` 会连同 `.venv`、`node_modules` 一起传，稍慢；也可先删掉这两个目录再传，服务器上会重建 `.venv`）：

```bash
# 本地执行，替换为你的服务器 IP
scp -r workbench root@你的服务器IP:/opt/
```

或用 git（服务器上）：

```bash
cd /opt && git clone <你的仓库地址> workbench
```

上传后结构应为：

```
/opt/workbench/backend/     # FastAPI 后端
/opt/workbench/frontend/    # index.html
/opt/workbench/deploy/      # systemd / nginx / compose / env 模板
/opt/workbench/docs/        # 部署文档
```

## 步骤 6：创建运行用户与 Python 虚拟环境

```bash
# 1) 专用运行用户（降权，不用 root 跑服务）
useradd -m -s /bin/bash workbench

# 2) 虚拟环境（后端需要 python3-devel + gcc 以编译部分依赖）
cd /opt/workbench/backend
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

# 3) 授权（.env 稍后单独收紧权限）
chown -R workbench:workbench /opt/workbench
```

> 若 `pip install` 因网络慢失败，可加国内镜像：`-i https://pypi.tuna.tsinghua.edu.cn/simple`。
> 服务器是 x86_64，`psycopg[binary]` 与 `PyMySQL` 都有预编译包，一般无需额外编译。

## 步骤 7：配置生产环境变量

```bash
cd /opt/workbench/backend
cp /opt/workbench/deploy/product.env.example .env
vi .env
```

按下面修改（`DATABASE_URL` 一行填上面步骤 4 的密码）：

```ini
APP_NAME=个人日常工作台
DEBUG=false
LOG_LEVEL=INFO

# MySQL 连接串（把密码换成你自己的；特殊字符要 URL 编码，见步骤 7 下方提示）
DATABASE_URL=mysql+pymysql://workbench:你的workbench强密码@localhost:3306/workbench?charset=utf8mb4

DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20

RETENTION_DAYS=15
CLEANUP_INTERVAL_HOURS=6

# 个人单用户：留空（详见"鉴权取舍"）
API_KEY=

# 改成你的真实域名；没有域名、只用 IP 访问时，改成 http://服务器公网IP
# 若 Nginx 对外端口不是 80（见下方"多服务端口区分"），要带上端口，如 http://1.2.3.4:8080
CORS_ORIGINS=https://你的域名.com

# 前端目录（systemd 下显式指定，避免自动探测路径偏差）
FRONTEND_DIR=/opt/workbench/frontend

HOST=127.0.0.1
PORT=8000
```

> ⚠️ **`API_KEY` 必须留空**：前端默认不带 Authorization 头，一旦填非空值，所有 `/api` 请求都会返回 401，页面数据全空。公网入口用下面步骤 10 的 Nginx Basic Auth 保护。

> ⚠️ **密码含特殊字符必须 URL 编码**：连接串里的 `@` 是「账号信息 @ 主机」的分隔符，`#` 是片段符，`?` 是查询符。密码里出现这些字符时不编码会导致解析错乱（`Access denied` 或主机解析错误）。
> 编码对照：`@`→`%40`、`#`→`%23`、`?`→`%3F`、`:`→`%3A`、`/`→`%2F`、`%`→`%25`、`!`→`%21`。
> 例：密码 `Wb@2026#Cloud!` 写成 `Wb%402026%23Cloud%21`，完整连接串：
> ```ini
> DATABASE_URL=mysql+pymysql://workbench:Wb%402026%23Cloud%21@localhost:3306/workbench?charset=utf8mb4
> ```
> 一键生成编码（把示例密码换成你的真实密码）：
> ```bash
> python3 -c "from urllib.parse import quote; print(quote('Wb@2026#Cloud!', safe=''))"
> ```
> 连接时驱动会把 `%40` 还原成 `@`，所以能正常登录；只要 `.env` 里写编码形式即可，命令行 `mysql -uworkbench -p'原始密码'` 仍用原始密码。

> ℹ️ **没有域名、只有 IP，以及和其他服务区分端口**：
> - `CORS_ORIGINS` 填**浏览器地址栏里访问本工作台的完整地址**。只有 IP、用 80 端口、无 HTTPS 时填 `http://你的公网IP`（是 `http` 不是 `https`）。
> - 后端 `8000` 只监听 `127.0.0.1`，不对外，和其他服务不冲突，**不用改**。真正对外的是 **Nginx 的监听端口**（默认 80）。
> - 若服务器上还有其他 Web 服务占用 80，给工作台**换一个对外端口**即可三步联动：① Nginx 配置 `listen 8080;`；② 云安全组 + `firewalld` 放行 `8080`（`firewall-cmd --permanent --add-port=8080/tcp && firewall-cmd --reload`）；③ `CORS_ORIGINS=http://你的公网IP:8080`。浏览器访问 `http://你的公网IP:8080`。
> - 同源部署（页面和 API 都由同一个 Nginx 同一端口提供）时 CORS 实际上不会触发，但按规范填对仍是好习惯。

收紧权限：

```bash
chmod 600 /opt/workbench/backend/.env
chown workbench:workbench /opt/workbench/backend/.env
```

## 步骤 8：初始化数据库表

```bash
cd /opt/workbench/backend
.venv/bin/alembic upgrade head
```

> ⚠️ **Python 3.9 兼容性（服务器 alembic 可能报三类错）**：服务器自带 Python 3.9，本地开发用 3.13，以下写法在 3.9 会报错，代码已全部修好，**用最新版代码上传即可**：
> - `ImportError: cannot import name 'UTC' from 'datetime'` → `datetime.UTC` 改为 `timezone.utc`（3 个文件）。
> - 各种 `X | None` 联合注解 → 加了 `from __future__ import annotations`（8 个模块）。
> - `MappedAnnotationError: Could not resolve 'Mapped[date | None]'` → SQLAlchemy 2.0 会 eval `Mapped[]` 字符串，3.9 上必须用 `Mapped[Optional[date]]` 并导入 `Optional`（`entities.py`）。
> - `TypeError: Unable to evaluate type annotation 'str | None'`（**systemd 启动 uvicorn 时常见**）→ Pydantic v2 / FastAPI 会重新 eval 字符串注解，`from __future__ import annotations` 救不了；所有 `X | None` 必须改成 `Optional[X]` 并导入 `Optional`（7 个模块）。
>
> 若服务器上仍是旧代码，执行幂等补丁一键修复（自动备份，可重复运行）：
> ```bash
> cd /opt/workbench/backend
> python3 /opt/workbench/deploy/patch_py39_compat.py
> ```
> 补丁覆盖以上三类问题。若只需手动修 `Mapped` 那一处：`sed -i 's/Mapped\[date | None\]/Mapped[Optional[date]]/' app/models/entities.py`，并在文件顶部 `from datetime` 行后加 `from typing import Optional`。

验证 9 张表：

```bash
mysql -uworkbench -p'你的workbench强密码' -D workbench -e "SHOW TABLES;"
```

应看到：`wb_tasks`、`wb_schedules`、`wb_goals`、`wb_memos`、`wb_projects`、`wb_notes`、`wb_messages`、`wb_settings`、`wb_time_logs`。

> 以后代码新增表，同样执行 `alembic upgrade head` 升级结构。
> 迁移脚本在 `/opt/workbench/backend/alembic/versions/`，不要手动删改。

## 步骤 9：配置 systemd 服务（开机自启 + 守护）

```bash
# 1) 复制服务模板
cp /opt/workbench/deploy/systemd/workbench.service /etc/systemd/system/

# 2) 日志与运行目录
mkdir -p /var/log/workbench /run/workbench
chown -R workbench:workbench /var/log/workbench /run/workbench

# 3) 重载并启动
systemctl daemon-reload
systemctl enable --now workbench
systemctl status workbench      # 应显示 active (running)
```

验证后端健康检查：

```bash
curl http://127.0.0.1:8000/health
# 返回 {"status":"ok", ...}
curl http://127.0.0.1:8000/ready
# 返回中应含 retention_days: 15
```

排错命令：

```bash
journalctl -u workbench -f          # 实时日志
systemctl restart workbench         # 改代码/改 .env 后重启
```

> ⚠️ **`systemctl enable --now workbench` 报 `Job ... failed because a timeout was exceeded`**：
> 1. **先查服务类型（最常见且已实锤）**：`grep -n '^Type=' /etc/systemd/system/workbench.service`。若是 `Type=notify` → uvicorn 不发 systemd READY 信号，必然等 90 秒超时。改成 `Type=simple` 即可：`sed -i 's/^Type=notify$/Type=simple/' /etc/systemd/system/workbench.service && systemctl daemon-reload && systemctl reset-failed workbench && systemctl restart workbench`。
> 2. 若 `Type=simple` 仍超时，再看 `journalctl -u workbench -n 100 --no-pager`。若是 `TypeError: Unable to evaluate type annotation 'str | None'`，说明源码还没做第 4 类兼容修复（`X | None` → `Optional[X]`），重新上传最新版 `deploy/patch_py39_compat.py` 并执行（见步骤 8）。

## 步骤 10：配置 Nginx 反向代理 + Basic Auth 口令保护

> ⚠️ **服务器已有 WordPress（80/443 被占）→ 工作台必须用独立端口 8080，不要动 WordPress**
> 用 IP 访问时，443 的默认站点是 WordPress，无法靠域名（SNI）区分两个 HTTPS 站点。所以给工作台**单独开一个 HTTP 端口（8080）**，两者完全隔离、互不影响。步骤 11（HTTPS/Certbot）**跳过**。

### 10.1 先确认端口占用

```bash
ss -tlnp | grep -E ':80 |:443 |:8080 '
```

确认 8080 空闲。若已被占用，换一个（如 **9098**），下面所有 `8080` 同步替换成 `9098`：Nginx `listen 9098`、`firewall-cmd --add-port=9098/tcp`、`semanage port ... 9098`、`CORS_ORIGINS=http://公网IP:9098`、安全组入方向 9098、浏览器访问 `http://公网IP:9098`。

> 若 `nginx -t` 出现 `warning: conflicting server name "x.x.x.x" on 0.0.0.0:8088, ignored`，这是**另一个端口（8088）上已有重复 server_name** 的警告，语法测试仍会显示 successful，通常不影响我们新加的 9098 站点。用 `grep -rnE 'listen|server_name' /etc/nginx/nginx.conf /etc/nginx/conf.d/*.conf` 只读确认各配置在哪个端口；不要修改 WordPress 的配置。若那个 8088 配置是遗留的工作台配置，可改名禁用（如 `mv xxx.conf xxx.conf.bak`）。

### 10.2 Nginx 只监听 8080（不碰 WordPress 的配置）

```bash
cp /opt/workbench/deploy/nginx/workbench.conf /etc/nginx/conf.d/workbench.conf
vi /etc/nginx/conf.d/workbench.conf
```

把头两行改成：

```nginx
server {
    listen 8080;
    server_name _;
```

其余 `location /` 的 `proxy_pass http://127.0.0.1:8000;` 等保持模板不变。**不要修改任何其他 Nginx 配置文件**（那些是 WordPress 的）。

若 `nginx -t` 或 `reload` 报 80 端口冲突：通常是 Nginx 默认站点 `/etc/nginx/conf.d/default.conf` 在监听 80。先确认它不是 WordPress：

```bash
grep -nE 'root|listen|server_name' /etc/nginx/conf.d/default.conf
```

- **`grep: /etc/nginx/conf.d/default.conf: No such file or directory` 是正常的**（你的 WordPress 配置在别的文件里），直接继续，不需要做任何处理。
- 只是默认空站点 → 禁用它：`mv /etc/nginx/conf.d/default.conf /etc/nginx/conf.d/default.conf.bak`
- 它正是 WordPress → **不要动**，把报错发我，另找端口方案。

可用下面的命令只读定位 WordPress 配置在哪，不要修改它：

```bash
grep -rlnE 'listen[[:space:]]+(80|443)' /etc/nginx 2>/dev/null
```

### 10.3 SELinux 放行（否则 502，必做）

```bash
setsebool -P httpd_can_network_connect 1
semanage port -a -t http_port_t -p tcp 8080 2>/dev/null || true
```

### 10.4 防火墙 + 云安全组放行 8080

```bash
firewall-cmd --permanent --add-port=8080/tcp
firewall-cmd --reload
```

云厂商控制台的**安全组**也要放行入方向 TCP `8080`（只开防火墙不够）。

Basic Auth 给整站加一层口令（个人公网必备）：

```bash
# httpd-tools 提供 htpasswd
htpasswd -c /etc/nginx/.htpasswd workbench
# 按提示输入两遍密码；以后追加用户去掉 -c 参数

chown root:nginx /etc/nginx/.htpasswd
chmod 640 /etc/nginx/.htpasswd
```

在 `/etc/nginx/conf.d/workbench.conf` 的 `server { ... }` 内、`location` 之前插入两行：

```nginx
    auth_basic "Workbench";
    auth_basic_user_file /etc/nginx/.htpasswd;
```

检查并重载：

```bash
nginx -t && systemctl reload nginx
```

此时浏览器访问（按你的情况选）：

- **有独立端口（如 8080）**：`http://服务器公网IP:8080`
- **独占 80**：`http://服务器公网IP`

应先弹出账号密码框，输入后看到工作台页面；同时 `https://IP` 仍正常打开 WordPress，互不影响。

## 步骤 11（有域名才做）：配置 HTTPS 免费证书

```bash
# Certbot 来自 EPEL（步骤 2 已启用）
certbot --nginx -d 你的域名.com -d www.你的域名.com \
        --email 你的邮箱@example.com --agree-tos --redirect
```

- 前提：域名已 A 记录解析到服务器公网 IP，且安全组/防火墙 80 端口可访问。
- Certbot 会自动改写 Nginx 配置并加 HTTP→HTTPS 跳转。
- 验证自动续期：`certbot renew --dry-run`。
- 若只买不起域名，跳过本步，保持 Basic Auth + HTTP 即可（个人使用够用）。

### 11.2 无域名、只有 IP，也要 HTTPS（自签名证书，不碰 WordPress）

你的 80/443 被 WordPress 占用，且只有 IP 没有域名，**不要**用 Certbot 的 `--nginx`（它要占用 80/443 验证）。用自签名证书即可，5 分钟完成，浏览器首次会提示"不安全"，点「高级 → 继续访问」后可正常用，配合 Basic Auth 对个人工作台足够。

**第一步：生成带 IP SAN 的自签名证书**（把 IP 换成你的实际公网 IP）：

```bash
mkdir -p /etc/nginx/ssl
openssl req -x509 -nodes -days 3650 -newkey rsa:2048 \
  -keyout /etc/nginx/ssl/workbench.key \
  -out /etc/nginx/ssl/workbench.crt \
  -subj "/CN=43.136.174.250" \
  -addext "subjectAltName=IP:43.136.174.250"
chmod 600 /etc/nginx/ssl/workbench.key
```

> `-addext subjectAltName=IP:...` 必须加，否则现代浏览器/新版 curl 会因"证书不含 IP SAN"拒绝，即使点了信任也无效。

**第二步：把 workbench.conf 改成 SSL 端口，并让 HTTP 自动跳 HTTPS**：

```bash
sudo tee /etc/nginx/conf.d/workbench.conf >/dev/null <<'EOF'
server {
    listen 9098 ssl;
    server_name _;

    ssl_certificate /etc/nginx/ssl/workbench.crt;
    ssl_certificate_key /etc/nginx/ssl/workbench.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;

    # 关键：http://IP:9098 自动 307 跳到 https://IP:9098（保留 POST 等方法）
    # $http_host 自带端口；不要写成 $host（会丢掉 :9098）
    error_page 497 =307 https://$http_host$request_uri;

    auth_basic "Workbench";
    auth_basic_user_file /etc/nginx/.htpasswd;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    client_max_body_size 10m;
}
EOF
```

原理：Nginx 收到明文 HTTP 打到 SSL 端口时会产生内部状态码 **497**，`error_page 497` 把它转成 307 跳转到 HTTPS，于是同一个 9098 端口两种协议都能用（HTTP 访问会自动变成 HTTPS）。

**第三步：同步 CORS 并重载**：

```bash
sed -i 's|^CORS_ORIGINS=.*|CORS_ORIGINS=https://43.136.174.250:9098|' /opt/workbench/backend/.env
chown workbench:workbench /opt/workbench/backend/.env
systemctl restart workbench
nginx -t && systemctl reload nginx
```

> 防火墙、安全组、SELinux 都不用改——还是同一个 9098 端口，之前已放行。

**验证**：

```bash
curl -I http://43.136.174.250:9098/                      # 应返回 307，Location 为 https://...
curl -k -u workbench:你的BasicAuth密码 -I https://43.136.174.250:9098/health   # 应返回 200
```

**关于浏览器绿锁**：自签名证书无法消除"不安全"提示。若以后想要真正受信任的证书，两条路：① 买个便宜域名解析到本机，用 **DNS-01** 验证申请证书（完全不占 80/443，不碰 WordPress），再手动配到 9098；② 用 Let's Encrypt 的 IP 证书（2026-01 起 GA，但仅 160 小时有效期、需 certbot 5.4+ 且验证要占 80/443，个人场景不推荐）。

## 步骤 12：最终验证

1. 浏览器打开 `https://你的域名.com`（或 `http://服务器IP`），输入 Basic Auth 口令，看到工作台页面。
2. 新增一条任务，刷新后仍存在 → 数据已写入 MySQL。
3. 检查 9 张表数据：`mysql -uworkbench -p'密码' -D workbench -e "SELECT COUNT(*) FROM wb_tasks;"`
4. 检查接口文档：`https://你的域名.com/docs`（IP 场景为 `http://服务器IP/docs`）。
5. 检查 15 天保留：`curl http://127.0.0.1:8000/ready` 中 `retention_days` 为 15。

---

## 本次实际部署记录（2026-11-26，已跑通）

| 项目 | 实际值 |
|------|--------|
| 服务器 | 腾讯云 CVM，CentOS Stream 9 / EL9 内核 `5.14.0-444.el9`，Python 3.9 |
| 数据库 | MySQL 8.0.46，库 `workbench`，用户 `workbench`@`localhost`，9 张业务表 + `alembic_version` |
| 代码目录 | `/opt/workbench`，虚拟环境 `/opt/workbench/backend/.venv` |
| 后端 | systemd 服务 `workbench`，**`Type=simple`**，`127.0.0.1:8000`，3 worker |
| 对外端口 | **9098**（8080/443 已被 WordPress 占用），Nginx `listen 9098; server_name _;`，配置在 `/etc/nginx/conf.d/workbench.conf` |
| 访问地址 | `http://服务器公网IP:9098`（Basic Auth 口令保护）；WordPress 仍走 `https://IP`，两者互不影响 |
| `.env` 要点 | `API_KEY=` **留空**；`CORS_ORIGINS=http://IP:9098`；MySQL 密码按 URL 编码写；`FRONTEND_DIR=/opt/workbench/frontend` |
| HTTPS | 未配置（无域名、443 被 WordPress 占用），步骤 11 跳过 |

本次踩坑顺序（重装时按此顺序自查可省时间）：MySQL GPG 密钥 → Python 3.9 `datetime.UTC` → `X \| None` 注解 → SQLAlchemy `Mapped[Optional[...]]` → Pydantic `str \| None` → systemd `Type=notify` 超时 → 8088 重复 server_name 警告（无害）→ `API_KEY` 非空导致 401。均已在本手册对应章节记录解法。

---

## 2GB 内存优化（2026-11-30 补充）

**先明确一个常见误区**：容器化 MySQL **不会**降低内存占用——Docker 只是进程隔离，MySQL 吃多少内存和装在哪无关，而且 `dockerd` + `containerd` 本身还要多吃 100~150MB。真正省内存的是**配置调优**。

实测对比（2GB / 2 核）：

| 方案 | mysqld 常驻内存 | 额外开销 | 数据迁移风险 |
|------|----------------|---------|-------------|
| 默认配置 | 400~600MB | 无 | 无 |
| **调优 my.cnf（推荐）** | **150~250MB** | 无 | **无，改配置重启即可** |
| uvicorn worker 3→1 | — | 每个 worker 省 30~50MB，共省 60~100MB | 无 |
| 容器化 MySQL + 同样的调优 | 150~250MB | dockerd 多吃 100~150MB | 中（要导数据、改端口、改连接串） |

### 步骤 A：调优 my.cnf（首选，零风险）

```bash
# 1) 上传配置模板到服务器（本地 Git Bash 执行，替换 IP）
scp C:/Users/57725/WorkBuddy/2026-11-23-17-47-58/workbench/deploy/mysql/my-small.cnf \
    root@你的公网IP:/etc/my.cnf.d/my-small.cnf

# 2) 服务器：先记录调优前内存，方便对比
ps -o rss= -C mysqld | awk '{s+=$1} END {printf "调优前 mysqld 占用: %.0f MB\n", s/1024}'

# 3) 重启并验证
systemctl restart mysqld
mysql -uroot -p -e "SHOW VARIABLES LIKE 'innodb_buffer_pool_size'; SHOW VARIABLES LIKE 'performance_schema'; SHOW VARIABLES LIKE 'max_connections';"

# 4) 看调优后内存（放几天再看更准，缓冲池是逐步填满的）
ps -o rss= -C mysqld | awk '{s+=$1} END {printf "调优后 mysqld 占用: %.0f MB\n", s/1024}'
```

模板已包含：`performance_schema=OFF`（省 100MB+ 的大头）、`innodb_buffer_pool_size=128M`、`max_connections=30`、每连接缓冲区调小、redo 日志 64M。**保留了 binlog**（你之前靠它恢复过数据，别为省内存关掉）。若 WordPress 和工作台共用同一个 mysqld，调 `max_connections` 时要兼顾 WordPress。

### 步骤 B：后端 worker 从 3 降到 1

```bash
# 在 /etc/systemd/system/workbench.service 里把 --workers 3 改成 --workers 1
sed -i 's/--workers 3/--workers 1/' /etc/systemd/system/workbench.service
systemctl daemon-reload && systemctl restart workbench
curl -s http://127.0.0.1:8000/ready
```

### 步骤 C（可选，不推荐单宿主）：容器化 MySQL

如果确实为了**管理/迁移方便**而非省内存，用 `deploy/mysql/docker-compose.db-only.yml`。前提：WordPress 用的是独立数据库（你的情况已确认）。要点：

- 容器映射 `127.0.0.1:3307:3306`，不对外暴露；宿主 `.env` 的 `DATABASE_URL` 改成 `...@127.0.0.1:3307/workbench?charset=utf8mb4`。
- **必须先** `mysqldump` 备份 → `systemctl stop mysqld && systemctl disable mysqld` → 起容器 → 导入数据 → 验证 `/ready` → 确认无误后再考虑停用系统 MySQL 服务。
- 容器里同样带调优参数，且用 cgroup 限制内存上限 640M，防止失控拖垮宿主机。

完整命令写在 compose 文件的头部注释里。**红线**：迁移前必须备份；正式库数据不可丢；切库后先只读验证再开放写入。

---

## 运维手册

### 数据备份（加入 crontab）

```bash
mkdir -p /backup
# 编辑定时任务
crontab -e
# 每天凌晨 2 点备份，保留 30 天
0 2 * * * mysqldump -uworkbench -p'你的workbench强密码' --single-transaction --default-character-set=utf8mb4 workbench > /backup/workbench_$(date +\%F).sql && find /backup -name 'workbench_*.sql' -mtime +30 -delete
```

恢复示例：

```bash
mysql -uworkbench -p'你的workbench强密码' workbench < /backup/workbench_2026-11-26.sql
```

### 更新代码

```bash
# systemd 方案
cd /opt/workbench
git pull                       # 或重新 scp 覆盖
cd backend && .venv/bin/alembic upgrade head
systemctl restart workbench

# 若用 Docker Compose 方案（见原手册方案 B）
cd /opt/workbench/deploy && docker compose up -d --build
```

### 查看日志 / 重启

```bash
systemctl status workbench
journalctl -u workbench -f
systemctl restart workbench
```

### 15 天数据保留

由应用自动完成（查询过滤 + 后台清理任务），无需额外操作。可通过 `.env` 的 `RETENTION_DAYS` 调整，改后重启服务。

---

## 安全红线（务必遵守）

1. **永不**对正式库（本机 `workbench` 库）执行 `/api/reset`、`DELETE`、`TRUNCATE`、`DROP`。
2. 清空测试数据只在**本地 8001 端口 + SQLite 测试库**上做；`clear_test_data.py` 的 `--base` 参数绝不能指向 8000，`.env` 的 `ALLOW_RESET` 在正式环境必须保持 `false`（配置里已有强校验，误填也会启动失败）。
3. `.env` 权限 600，不提交 git；密码只写在服务器 `.env` 中。
4. `API_KEY` 留空 + Nginx Basic Auth 保护入口；CORS 只写真实域名，不写 `*`。
5. 定期 `dnf update -y`、续期 HTTPS 证书、检查备份文件是否生成。

---

## 常见问题排查

| 现象 | 原因 / 解决 |
|------|-------------|
| 网站 502 Bad Gateway | **SELinux 拦截 Nginx 联网**：执行 `setsebool -P httpd_can_network_connect 1`，然后 `systemctl reload nginx`。最常见原因。 |
| 502 且后端没起 | `systemctl status workbench`、`journalctl -u workbench -f` 看报错；检查 `.env` 数据库密码。 |
| 页面数据全空 / 右下角红条 `API Key 无效或缺失` / 接口 401 | `API_KEY` 填了非空值，前端没带 Token → `grep -n '^API_KEY=' /opt/workbench/backend/.env` 确认，改成 `API_KEY=` 空后 `systemctl restart workbench`，浏览器强制刷新（Ctrl+F5）。 |
| 安装 MySQL 报 `GPG check FAILED` / `wrong key(s)?` | 8.0.46 用了 2023 版新密钥，旧 2022 密钥验不过。`rpm --import https://repo.mysql.com/RPM-GPG-KEY-mysql-2023` 后 `dnf clean all && dnf makecache` 重装；仍失败则先删残留 mysql 公钥（见步骤 3 提示框）。 |
| MySQL 连接被拒 | 确认 `mysqld` 运行、`DATABASE_URL` 密码正确、用户是 `'workbench'@'localhost'`。 |
| 中文乱码 | 库/表字符集须为 `utf8mb4`，连接串带 `?charset=utf8mb4`。 |
| HTTPS 证书申请失败 | 域名解析是否生效、80 端口是否放行（`firewall-cmd --list-services`、云安全组）。无域名 IP 场景见步骤 11.2，用自签名证书，不要跑 Certbot。 |
| 改成 HTTPS 后 `http://IP:9098` 报 400 / 打不开 | Nginx 配置缺 `error_page 497 =307 https://$http_host$request_uri;`（必须是 `$http_host`，带端口），加上后 `nginx -t && systemctl reload nginx`。 |
| HTTPS 访问浏览器红锁 | 自签名证书的正常提示，点「高级 → 继续访问」即可；要彻底消除见步骤 11.2 末尾的绿锁方案。 |
| 证书报 IP 不匹配 / no subject alternative name | 生成证书时漏了 `-addext "subjectAltName=IP:你的IP"`，重新生成。 |
| 时间不对导致数据提前被清 | 检查 `timedatectl`，确保时区 Asia/Shanghai 且已同步。 |
| `dnf` 报仓库错误 | `dnf clean all && dnf makecache`，或换腾讯云镜像源。 |

---

## 鉴权取舍说明（个人单用户）

- 推荐：**`API_KEY` 留空 + Nginx Basic Auth**（步骤 10），浏览器访问需输入口令，简单有效。
- 不推荐把 API_KEY 明文写进前端 HTML —— 查看源码即可拿到，形同虚设。
- 若以后要多用户，再引入登录（JWT）+ 用户体系，个人场景通常不必要。
