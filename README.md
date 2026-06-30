# 出院照护助手（care_log）

一个为家属出院后照护设计的轻量 Web 应用。围绕「肠梗阻恢复观察」这类需要分阶段饮食与症状追踪的场景，把每天的恢复节奏、饮食建议、症状打卡和家属沟通汇集成一个手机端样式的小面板，帮助照护者按计划稳步推进，并在出现异常时及时预警。

## 项目特点

- **分阶段恢复模型**：内置 4 个阶段（适应期 / 半流食阶段 / 软食阶段 / 巩固期），覆盖出院后 14 天的恢复节奏。
- **每日照护计划**：为第 1–14 天分别预设重点、饮食建议与当日任务，开箱即用。
- **症状打卡与风险预警**：记录疼痛、腹胀、呕吐、排气、排便五项指标，系统据此给出绿色稳定 / 黄色观察 / 红色提醒三档提示。
- **饮食进阶指南**：按阶段给出推荐食物、需避免食物、示例食谱与推进规则，方便家属照表执行。
- **快速记录与家属群留言**：随手记下用餐与反应，家属可在群内留言同步情况。
- **手机端视觉框架**：前端以「手机壳」形式呈现，单页多 Tab，适合在手机浏览器中直接使用。
- **零数据库依赖**：全部状态以 JSON 文件持久化，部署只需一个 Python 进程。

## 技术栈

- **后端**：Python + FastAPI + Uvicorn
- **模板**：Jinja2（仅渲染入口 `index.html`）
- **前端**：原生 HTML / CSS / JavaScript，使用本地托管的 Bootstrap Icons 与系统字体（无外链依赖）
- **数据存储**：本地 JSON 文件（`data/care_state.json`）

## 目录结构

```
care_log/
├── app.py                 # FastAPI 应用：路由、状态管理、阶段与风险计算
├── requirements.txt       # Python 依赖
├── data/
│   └── care_state.json    # 运行时状态（首次启动自动生成）
├── templates/
│   └── index.html         # 单页入口模板
├── static/
│   ├── app.js             # 前端交互与接口调用
│   ├── styles.css         # 样式（手机框架、卡片、Tab 等）
│   ├── assets/            # 头像与插画资源
│   └── vendor/            # 本地化的第三方资源（Bootstrap Icons）
└── deploy/                # 部署相关模板
    ├── .env.example       # 环境变量示例（密钥、数据目录等）
    ├── care_log.service   # systemd unit 模板
    └── care_log.nginx     # Nginx 反向代理配置模板
```

## 快速开始

### 1. 安装依赖

建议使用虚拟环境：

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. 启动服务

```bash
uvicorn app:app --host 127.0.0.1 --port 8008
```

启动后浏览器访问 [http://127.0.0.1:8008](http://127.0.0.1:8008) 即可。

开发模式（自动重载）：

```bash
uvicorn app:app --host 127.0.0.1 --port 8008 --reload
```

### 3. 重置数据

删除 `data/care_state.json` 后重新启动，应用会按 [app.py](app.py) 中的 `default_state()` 重新生成一份默认状态。

## API 说明

所有接口均返回 JSON；前端的页面渲染仅由 `GET /` 提供。

| 方法 | 路径 | 说明 |
| ---- | ---- | ---- |
| GET  | `/` | 渲染单页前端入口（设置 `CARE_APP_KEY` 后需 `?key=xxx` 访问） |
| GET  | `/health` | 健康检查，返回 `{"status":"ok"}`，供监控/SLB 探测，不受鉴权影响 |
| GET  | `/api/dashboard` | 获取当天仪表盘全量数据 |
| POST | `/api/checkin` | 更新当日某项症状，入参 `{ "key": "pain", "value": "轻微" }` |
| POST | `/api/summary` | 刷新当日总结与风险等级 |
| POST | `/api/quick-record` | 快速记录一餐，入参 `{ "meal", "reaction", "note" }` |
| POST | `/api/messages` | 新增家属群留言，入参 `{ "author", "relation", "text" }` |
| POST | `/api/day` | 切换当前查看的天数，入参 `{ "day": 1 }` |

> 鉴权：设置环境变量 `CARE_APP_KEY` 后，`/` 与所有 `/api/*` 接口均校验，可通过请求头 `X-App-Key`、查询参数 `?key=xxx` 或 cookie 提供密钥。留空时全部开放。

可访问 [http://127.0.0.1:8008/docs](http://127.0.0.1:8008/docs) 查看交互式 API 文档（设置 `CARE_DISABLE_DOCS` 后将隐藏）。

## 业务概念

### 恢复阶段（STAGES）

| 阶段 | 天数 | 主旨 |
| ---- | ---- | ---- |
| 适应期 | 1–3 天 | 肠道先缓一缓，观察排气、排便、腹胀 |
| 半流食阶段 | 4–6 天 | 稳住节奏，少量多餐、细软好消化 |
| 软食阶段 | 7–10 天 | 慢慢试探饮食边界，逐种增加新食物 |
| 巩固期 | 11–14 天 | 继续稳，不要心急，逐步恢复日常饮食 |

### 症状指标（SYMPTOM_META）

- 疼痛：无 / 轻微 / 明显
- 腹胀：无 / 轻微 / 明显
- 呕吐：无 / 有
- 排气：有 / 没有 / 不确定
- 排便：无 / 1次·正常 / 2-3次·偏稀 / 很多次·腹泻

### 风险等级（compute_risk）

- **红色提醒**：出现呕吐，或同时「无排气 + 明显疼痛」→ 建议尽快联系医生或回院评估。
- **黄色观察**：明显疼痛 / 明显腹胀 / 腹泻，或记录中含腹痛等轻微波动 → 退回清淡饮食并继续观察。
- **绿色稳定**：无明显异常 → 按计划恢复即可。

## 数据说明

`data/care_state.json` 包含以下顶层字段：

- `patient`：患者信息与当前所处天数（`day`，范围 1 ~ `plan_days`）。
- `record.messages`：家属群留言列表。
- `profile`：照护者信息。
- `daily_records`：按天数（字符串键 `"1"`–`"14"`）保存的症状、反应说明与用餐记录。
- `updated_at`：最近一次写入时间（ISO 格式）。

应用在每次读取时会自动补齐缺失字段（`normalize_state`），如检测到结构变更会回写文件，便于无痛升级。

## 自定义与扩展

- **调整阶段或天数**：修改 [app.py](app.py) 中的 `STAGES`、`PLAN_DAY_DETAILS`、`FOOD_PROGRESS_GUIDE` 以及 `DAILY_RECORD_PRESETS`。
- **换患者/照护者信息**：编辑 `default_state()`，或直接修改生成后的 `data/care_state.json`。
- **更换前端风格**：编辑 [static/styles.css](static/styles.css) 与 [static/app.js](static/app.js)。
- **扩展症状项**：在 `SYMPTOM_META` 增加配置，并在 `compute_risk` 中加入对应判定逻辑。

## 部署到阿里云

本节给出在阿里云 ECS（Ubuntu/Debian）上最小化上线的参考步骤。模板文件位于 [deploy/](deploy/)。

### 0. 前置准备

- 一台阿里云 ECS（大陆地域需要在域名接入前完成 **ICP 备案**）。
- 安全组放行 80/443 端口，8008 端口**不要**对公网开放（仅本机访问）。
- 域名解析到 ECS 公网 IP（备案通过后）。

### 1. 上传代码并安装依赖

```bash
sudo mkdir -p /opt/care_log
sudo chown $USER /opt/care_log
git clone git@github.com:LLawliet444/care_log.git /opt/care_log
cd /opt/care_log
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp deploy/.env.example .env
# 生成密钥并写入 CARE_APP_KEY
python3 -c "import secrets; print(secrets.token_urlsafe(24))"
# 编辑 .env：填写 CARE_APP_KEY、可选 CARE_DATA_DIR、保留 CARE_DISABLE_DOCS=1
sudo chown www-data:www-data .env && sudo chmod 600 .env
```

> 说明：设置 `CARE_APP_KEY` 后，首次需通过 `https://你的域名/?key=你的密钥` 访问，浏览器会写入 cookie，之后 30 天内无需重复输入；所有 `/api/*` 同样鉴权。留空则关闭鉴权（仅限内网/临时）。
> 存储采用单个 JSON 文件，因此 uvicorn 使用 **单 worker**（见 service 模板），避免多进程并发写冲突。如需横向扩展请先改用 SQLite。

### 3. 注册 systemd 服务

```bash
sudo cp deploy/care_log.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now care_log
sudo systemctl status care_log   # 确认 active
curl -s 127.0.0.1:8008/health     # 应返回 {"status":"ok"}
```

### 4. 安装并配置 Nginx + HTTPS

```bash
sudo apt install -y nginx
sudo cp deploy/care_log.nginx /etc/nginx/sites-available/care_log
sudo ln -s /etc/nginx/sites-available/care_log /etc/nginx/sites-enabled/
# 编辑 /etc/nginx/sites-available/care_log，把 server_name 改成你的域名
sudo nginx -t && sudo systemctl reload nginx
```

启用 HTTPS（Let's Encrypt，域名需已备案并解析生效）：

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d care.example.com   # 改成你的域名
```

### 5. 数据备份（建议）

`data/care_state.json` 是唯一有状态的文件，建议每日定时打包到 OSS 或备份目录：

```cron
0 3 * * * tar -czf /var/backups/care_log_$(date +\%F).tar.gz /opt/care_log/data/
```

### 6. 访问

打开 `https://你的域名/?key=你的密钥` 即可使用。后续在同一浏览器会自动保持登录。

## License

本项目采用 [MIT License](LICENSE) 开源协议，允许自由使用、修改和分发，请在保留版权声明的前提下使用。

## 免责声明

本项目仅用于家庭照护的辅助记录与提示，不构成医学诊断或治疗建议。出现持续不适、预警症状时请以医生意见为准，必要时及时复诊。