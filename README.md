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
- **前端**：原生 HTML / CSS / JavaScript，使用 Bootstrap Icons 与 Noto Sans SC 字体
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
└── static/
    ├── app.js             # 前端交互与接口调用
    ├── styles.css         # 样式（手机框架、卡片、Tab 等）
    └── assets/            # 头像与插画资源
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
| GET  | `/` | 渲染单页前端入口 |
| GET  | `/api/dashboard` | 获取当天仪表盘全量数据（患者、阶段、进度、记录、风险、计划、饮食指南等） |
| POST | `/api/checkin` | 更新当日某项症状，入参 `{ "key": "pain", "value": "轻微" }` |
| POST | `/api/summary` | 刷新当日总结与风险等级 |
| POST | `/api/quick-record` | 快速记录一餐，入参 `{ "meal", "reaction", "note" }` |
| POST | `/api/messages` | 新增家属群留言，入参 `{ "author", "relation", "text" }` |
| POST | `/api/day` | 切换当前查看的天数，入参 `{ "day": 1 }` |

可访问 [http://127.0.0.1:8008/docs](http://127.0.0.1:8008/docs) 查看交互式 API 文档。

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

## License

本项目采用 [MIT License](LICENSE) 开源协议，允许自由使用、修改和分发，请在保留版权声明的前提下使用。

## 免责声明

本项目仅用于家庭照护的辅助记录与提示，不构成医学诊断或治疗建议。出现持续不适、预警症状时请以医生意见为准，必要时及时复诊。