from __future__ import annotations

import json
import os
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.requests import Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("CARE_DATA_DIR", str(BASE_DIR / "data"))).resolve()
DATA_FILE = DATA_DIR / "care_state.json"

APP_KEY = os.getenv("CARE_APP_KEY", "").strip()
COOKIE_NAME = "care_app_key"

app = FastAPI(
    title="出院照护助手",
    docs_url="/docs" if not os.getenv("CARE_DISABLE_DOCS") else None,
    redoc_url=None,
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


STAGES = [
    {
        "key": "adapt",
        "title": "适应期",
        "range": "1-3天",
        "days": range(1, 4),
        "headline": "肠道先缓一缓",
        "description": "从住院到回家，需要先观察排气、排便和腹胀情况。",
        "advice": ["少量温水", "白粥、米汤、小口慢吃", "不舒服就先停一停"],
        "avoid": ["油腻和辛辣", "一次吃太多", "急着补营养"],
    },
    {
        "key": "semi-liquid",
        "title": "半流食阶段",
        "range": "4-6天",
        "days": range(4, 7),
        "headline": "稳住节奏最重要",
        "description": "肠道正在恢复中，先以细软、好消化、少量多餐为主。",
        "advice": ["少量多餐，细嚼慢咽", "选择好消化的半流食", "多喝温水，适当活动"],
        "avoid": ["生冷、辛辣、油腻", "高纤维粗粮", "一次进食过多"],
    },
    {
        "key": "soft",
        "title": "软食阶段",
        "range": "7-10天",
        "days": range(7, 11),
        "headline": "慢慢试探饮食边界",
        "description": "如果前几天稳定，可以加入更软烂的主食和蛋白质。",
        "advice": ["软面、蒸蛋、鱼肉泥", "一次只增加一种新食物", "饭后散步10-15分钟"],
        "avoid": ["硬、黏、难消化食物", "奶制品一次吃太多", "晚上吃撑"],
    },
    {
        "key": "solid",
        "title": "巩固期",
        "range": "11-14天",
        "days": range(11, 15),
        "headline": "继续稳，不要心急",
        "description": "接近恢复尾声，也要继续观察腹痛、腹胀和排便变化。",
        "advice": ["逐步恢复正常饮食", "保留症状记录方便复诊", "保持规律作息"],
        "avoid": ["大鱼大肉猛补", "连续几餐都吃得过多", "忽视持续不适"],
    },
]


SYMPTOM_META = {
    "pain": {"label": "疼痛", "options": ["无", "轻微", "明显"]},
    "bloating": {"label": "腹胀", "options": ["无", "轻微", "明显"]},
    "vomiting": {"label": "呕吐", "options": ["无", "有"]},
    "gas": {"label": "排气", "options": ["有", "没有", "不确定"]},
    "bowel_movement": {"label": "排便", "options": ["无", "1次/正常", "2-3次/偏稀", "很多次/腹泻"]},
}


class SymptomUpdate(BaseModel):
    key: str
    value: str


class QuickRecord(BaseModel):
    meal: str
    reaction: str
    note: str = ""


class MessageCreate(BaseModel):
    author: str
    relation: str
    text: str


class DaySelect(BaseModel):
    day: int


PLAN_DAY_DETAILS = {
    1: {
        "focus": "先让肠道安静下来",
        "diet": "温水、米汤、白粥少量多次",
        "tasks": ["观察是否排气", "有腹痛就先暂停进食", "今天以休息为主"],
    },
    2: {
        "focus": "继续观察耐受情况",
        "diet": "白粥、米汤、少量蒸蛋羹",
        "tasks": ["记录腹胀变化", "饭后不要立刻躺下", "继续小口慢吃"],
    },
    3: {
        "focus": "稳定过渡到半流食前夜",
        "diet": "白粥、藕粉、蒸蛋羹",
        "tasks": ["继续观察排便", "若状态稳定可准备半流食", "避免家人急着加营养"],
    },
    4: {
        "focus": "开始半流食，节奏比食量更重要",
        "diet": "小米粥、蒸蛋羹、米汤",
        "tasks": ["少量多餐", "饭后记录腹痛是否缓解", "继续补温水"],
    },
    5: {
        "focus": "增加一种温和食物，但只加一种",
        "diet": "烂面、南瓜粥、鱼肉泥少量",
        "tasks": ["新增食物后观察4-6小时", "若不适就退回前一天", "保持轻微活动"],
    },
    6: {
        "focus": "巩固半流食耐受",
        "diet": "土豆泥、鱼肉泥、蒸蛋羹",
        "tasks": ["继续记录饭后反应", "晚上不要吃撑", "和家人同步今天情况"],
    },
    7: {
        "focus": "尝试进入软食阶段",
        "diet": "软面条、菜泥、豆腐",
        "tasks": ["一天最多新增一种食物", "观察排便是否变稀", "不舒服就先回退"],
    },
    8: {
        "focus": "软食开始要更看重规律",
        "diet": "软米饭少量、烂面、蒸南瓜",
        "tasks": ["固定餐次", "留意腹胀和饭后困倦", "饭后轻走一会儿"],
    },
    9: {
        "focus": "继续试探边界，不要贪快",
        "diet": "瘦肉末、豆腐、软烂青菜",
        "tasks": ["连续稳定再加餐", "仍避免生冷粗纤维", "保留记录准备复诊"],
    },
    10: {
        "focus": "软食收尾，准备更自由饮食",
        "diet": "软饭、鸡蛋、鱼肉、菜泥",
        "tasks": ["总结哪些食物最耐受", "若拉稀就回退清淡", "继续观察腹胀"],
    },
    11: {
        "focus": "进入巩固期，但别突然放松",
        "diet": "正常饮食的七成量，清淡优先",
        "tasks": ["仍避免大鱼大肉", "继续家属同步", "留意排便规律"],
    },
    12: {
        "focus": "逐步恢复日常饮食节奏",
        "diet": "软饭、炖菜、鱼肉、鸡蛋",
        "tasks": ["不舒服就减量", "晚上早点吃", "保持水分摄入"],
    },
    13: {
        "focus": "巩固稳定状态",
        "diet": "清淡家常菜，仍避辛辣油炸",
        "tasks": ["继续少量多餐", "检查这几天有没有反复症状", "准备复诊问题"],
    },
    14: {
        "focus": "收尾复盘，形成家庭经验",
        "diet": "逐步接近平常饮食，但继续温和",
        "tasks": ["总结可吃/慎吃清单", "整理这14天记录", "如仍反复不适及时复诊"],
    },
}


FOOD_PROGRESS_GUIDE = [
    {
        "stage_key": "adapt",
        "title": "适应期",
        "days": "第1-3天",
        "recommended": ["温水", "米汤", "白粥", "藕粉"],
        "avoid": ["牛奶", "粗粮", "生冷水果", "油腻肉类"],
        "recipes": [
            {"name": "温米汤", "desc": "一小碗，分2-3次慢慢喝"},
            {"name": "白粥", "desc": "煮得更稀一点，不加配菜"},
        ],
        "advance_rule": "连续24小时无明显加重，再进入半流食。",
    },
    {
        "stage_key": "semi-liquid",
        "title": "半流食阶段",
        "days": "第4-6天",
        "recommended": ["小米粥", "蒸蛋羹", "烂面", "南瓜粥", "鱼肉泥"],
        "avoid": ["辛辣", "高纤维蔬菜", "整块肉", "一次吃太多"],
        "recipes": [
            {"name": "小米南瓜粥", "desc": "煮软煮烂，半碗起试"},
            {"name": "蒸蛋羹", "desc": "更嫩一点，先吃几勺观察"},
            {"name": "鱼肉泥", "desc": "少量拌粥，不要单独大口吃"},
        ],
        "advance_rule": "新增食物后4-6小时无腹痛加重，再尝试下一种。",
    },
    {
        "stage_key": "soft",
        "title": "软食阶段",
        "days": "第7-10天",
        "recommended": ["软面条", "土豆泥", "豆腐", "软饭少量", "菜泥"],
        "avoid": ["糯米", "韭菜芹菜等粗纤维", "奶油甜点", "冷饮"],
        "recipes": [
            {"name": "番茄豆腐软面", "desc": "面煮烂，番茄去皮，少油少盐"},
            {"name": "土豆胡萝卜泥", "desc": "压得更细，观察是否胀气"},
        ],
        "advance_rule": "连续两餐稳定，再逐步往家常清淡饮食过渡。",
    },
    {
        "stage_key": "solid",
        "title": "巩固期",
        "days": "第11-14天",
        "recommended": ["清淡家常菜", "鱼肉", "鸡蛋", "软饭", "炖菜"],
        "avoid": ["火锅烧烤", "重辣重油", "暴食", "酒精"],
        "recipes": [
            {"name": "清炖鱼块", "desc": "少油少盐，搭配软饭少量"},
            {"name": "山药鸡蛋羹", "desc": "适合继续温和收尾"},
        ],
        "advance_rule": "恢复更自由饮食也要慢，不舒服随时退回清淡版本。",
    },
]


DAILY_RECORD_PRESETS = {
    1: {
        "symptoms": {"pain": "轻微", "bloating": "轻微", "vomiting": "无", "gas": "不确定", "bowel_movement": "无"},
        "reaction_note": "今天刚回家，先少量喝温水，暂时没有明显加重。",
        "meals": [
            {"time": "08:20", "name": "温水", "amount": "几小口", "reaction": "平稳"},
            {"time": "11:40", "name": "米汤", "amount": "半小碗", "reaction": "平稳"},
        ],
        "history_summary": "刚回家，以温水和米汤为主，重点观察排气、腹胀和精神状态。",
    },
    2: {
        "symptoms": {"pain": "轻微", "bloating": "轻微", "vomiting": "无", "gas": "有", "bowel_movement": "无"},
        "reaction_note": "白粥少量能接受，饭后有轻微发紧感，但能慢慢缓解。",
        "meals": [
            {"time": "08:00", "name": "白粥", "amount": "小半碗", "reaction": "平稳"},
            {"time": "12:10", "name": "米汤", "amount": "半碗", "reaction": "饭后轻微发紧"},
        ],
        "history_summary": "开始尝试白粥，整体还能接受，继续少量多餐。",
    },
    3: {
        "symptoms": {"pain": "轻微", "bloating": "无", "vomiting": "无", "gas": "有", "bowel_movement": "1次/正常"},
        "reaction_note": "白粥和米汤为主，无呕吐，有排气，整体比昨天稳定。",
        "meals": [
            {"time": "08:10", "name": "白粥", "amount": "半碗", "reaction": "平稳"},
            {"time": "12:00", "name": "藕粉", "amount": "半碗", "reaction": "平稳"},
        ],
        "history_summary": "白粥和米汤为主，无呕吐，有排气，整体稳定。",
    },
    4: {
        "symptoms": {"pain": "轻微", "bloating": "轻微", "vomiting": "无", "gas": "有", "bowel_movement": "1次/正常"},
        "reaction_note": "饭后轻微腹痛，30分钟后缓解。",
        "meals": [
            {"time": "08:00", "name": "小米粥 + 蒸蛋羹", "amount": "半碗", "reaction": "平稳"},
            {"time": "12:10", "name": "米汤 + 土豆泥 + 鱼肉泥", "amount": "小半碗", "reaction": "饭后轻微腹痛"},
        ],
        "history_summary": "开始半流食，饭后有轻微腹痛，但可以缓解。",
    },
    5: {
        "symptoms": {"pain": "轻微", "bloating": "无", "vomiting": "无", "gas": "有", "bowel_movement": "1次/正常"},
        "reaction_note": "新增南瓜粥后没有明显不适，今天整体更稳一点。",
        "meals": [
            {"time": "08:00", "name": "南瓜粥", "amount": "半碗", "reaction": "平稳"},
            {"time": "12:20", "name": "烂面 + 蒸蛋羹", "amount": "小半碗", "reaction": "平稳"},
        ],
        "history_summary": "尝试新增一种温和食物，没有明显加重。",
    },
    6: {
        "symptoms": {"pain": "无", "bloating": "轻微", "vomiting": "无", "gas": "有", "bowel_movement": "1次/正常"},
        "reaction_note": "晚上如果吃快了会有一点胀，放慢节奏后能缓解。",
        "meals": [
            {"time": "08:15", "name": "蒸蛋羹 + 小米粥", "amount": "半碗", "reaction": "平稳"},
            {"time": "18:00", "name": "鱼肉泥 + 土豆泥", "amount": "几勺", "reaction": "有点腹胀"},
        ],
        "history_summary": "半流食耐受总体不错，但晚上仍要控制节奏。",
    },
    7: {
        "symptoms": {"pain": "无", "bloating": "轻微", "vomiting": "无", "gas": "有", "bowel_movement": "1次/正常"},
        "reaction_note": "开始试软面条，饭后有轻微胀感，先继续观察。",
        "meals": [
            {"time": "08:10", "name": "软面条", "amount": "小半碗", "reaction": "有点腹胀"},
            {"time": "12:00", "name": "豆腐 + 菜泥", "amount": "几勺", "reaction": "平稳"},
        ],
        "history_summary": "进入软食阶段第一天，新增软面后略有胀感。",
    },
    8: {
        "symptoms": {"pain": "无", "bloating": "无", "vomiting": "无", "gas": "有", "bowel_movement": "1次/正常"},
        "reaction_note": "餐次更规律后，今天整体比较舒服。",
        "meals": [
            {"time": "08:00", "name": "软米饭 + 蒸南瓜", "amount": "小半碗", "reaction": "平稳"},
            {"time": "12:15", "name": "烂面 + 豆腐", "amount": "半碗", "reaction": "平稳"},
        ],
        "history_summary": "规律进食后更稳定，可以继续按节奏前进。",
    },
    9: {
        "symptoms": {"pain": "轻微", "bloating": "无", "vomiting": "无", "gas": "有", "bowel_movement": "2-3次/偏稀"},
        "reaction_note": "加了瘦肉末后排便有点偏稀，今天先别再加新食物。",
        "meals": [
            {"time": "08:20", "name": "软饭 + 豆腐", "amount": "半碗", "reaction": "平稳"},
            {"time": "12:00", "name": "瘦肉末粥", "amount": "小半碗", "reaction": "偏稀便"},
        ],
        "history_summary": "尝试更进一步后排便偏稀，建议先稳住。",
    },
    10: {
        "symptoms": {"pain": "无", "bloating": "轻微", "vomiting": "无", "gas": "有", "bowel_movement": "1次/正常"},
        "reaction_note": "把饮食退回清淡一点后，今天状态又稳定下来。",
        "meals": [
            {"time": "08:00", "name": "软饭 + 蒸蛋", "amount": "半碗", "reaction": "平稳"},
            {"time": "12:10", "name": "鱼肉 + 菜泥", "amount": "几勺", "reaction": "平稳"},
        ],
        "history_summary": "回退清淡后恢复稳定，可以准备软食收尾。",
    },
    11: {
        "symptoms": {"pain": "无", "bloating": "无", "vomiting": "无", "gas": "有", "bowel_movement": "1次/正常"},
        "reaction_note": "接近巩固期，今天没有明显不舒服。",
        "meals": [
            {"time": "08:10", "name": "软饭 + 鸡蛋", "amount": "半碗", "reaction": "平稳"},
            {"time": "18:00", "name": "清炖鱼块", "amount": "几块", "reaction": "平稳"},
        ],
        "history_summary": "进入巩固期，整体稳定，继续清淡就好。",
    },
    12: {
        "symptoms": {"pain": "无", "bloating": "无", "vomiting": "无", "gas": "有", "bowel_movement": "1次/正常"},
        "reaction_note": "饮食开始接近日常，但还是维持七成量更舒服。",
        "meals": [
            {"time": "08:00", "name": "软饭 + 炖菜", "amount": "半碗", "reaction": "平稳"},
            {"time": "12:00", "name": "鱼肉 + 鸡蛋", "amount": "少量", "reaction": "平稳"},
        ],
        "history_summary": "逐步恢复日常节奏，但量控制住会更稳。",
    },
    13: {
        "symptoms": {"pain": "无", "bloating": "轻微", "vomiting": "无", "gas": "有", "bowel_movement": "1次/正常"},
        "reaction_note": "晚上稍微吃快一点会有点胀，提醒全家别松劲太早。",
        "meals": [
            {"time": "08:10", "name": "清淡家常菜", "amount": "半碗", "reaction": "平稳"},
            {"time": "18:10", "name": "软饭 + 炖菜", "amount": "七成饱", "reaction": "有点腹胀"},
        ],
        "history_summary": "接近尾声也仍有小波动，吃快吃多还是会不舒服。",
    },
    14: {
        "symptoms": {"pain": "无", "bloating": "无", "vomiting": "无", "gas": "有", "bowel_movement": "1次/正常"},
        "reaction_note": "14天收尾，整体稳定，可以把经验整理给家里以后继续用。",
        "meals": [
            {"time": "08:00", "name": "软饭 + 清炖鱼", "amount": "半碗", "reaction": "平稳"},
            {"time": "12:10", "name": "清淡家常菜", "amount": "七成饱", "reaction": "平稳"},
        ],
        "history_summary": "14天恢复收尾，整体稳定，适合整理复诊和照护经验。",
    },
}


def default_state() -> dict[str, Any]:
    return {
        "patient": {
            "name": "外婆",
            "caregiver_greeting": "早上好，照顾者",
            "subtitle": "我们一起陪伴外婆慢慢恢复",
            "discharge_condition": "肠梗阻恢复观察",
            "day": 1,
            "plan_days": 14,
            "family_group": "家属群",
        },
        "record": {
            "messages": [
                {"author": "妈妈", "relation": "女儿", "text": "辛苦啦！记得午后散散步", "time": "08:10"},
                {"author": "大哥", "relation": "外孙", "text": "我晚上视频看看外婆", "time": "09:05"},
            ],
        },
        "profile": {
            "caregiver_name": "妈妈",
            "relation": "主要照护者",
            "contact_mode": "家属群同步",
        },
        "daily_records": {str(day): deepcopy(record) for day, record in DAILY_RECORD_PRESETS.items()},
        "updated_at": datetime.now().isoformat(),
    }


def ensure_state_file() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        DATA_FILE.write_text(json.dumps(default_state(), ensure_ascii=False, indent=2), encoding="utf-8")


def _request_key(request: Request) -> str:
    if APP_KEY == "":
        return ""
    header_key = request.headers.get("X-App-Key", "").strip()
    if header_key:
        return header_key
    query_key = request.query_params.get("key", "").strip()
    if query_key:
        return query_key
    cookie_key = request.cookies.get(COOKIE_NAME, "").strip()
    return cookie_key


def verify_appkey(request: Request) -> None:
    if APP_KEY == "":
        return
    if _request_key(request) != APP_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="缺少或错误的访问密钥，请通过 ?key=xxx 访问。",
        )


def load_state() -> dict[str, Any]:
    ensure_state_file()
    state = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    changed = normalize_state(state)
    if changed:
        save_state(state)
    return state


def save_state(state: dict[str, Any]) -> None:
    state["updated_at"] = datetime.now().isoformat()
    DATA_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def normalize_state(state: dict[str, Any]) -> bool:
    changed = False
    patient = state.setdefault("patient", {})
    if patient.get("day") is None:
        patient["day"] = 1
        changed = True
    patient["day"] = max(1, min(int(patient["day"]), int(patient.get("plan_days", 14))))

    if "daily_records" not in state:
        state["daily_records"] = {str(day): deepcopy(record) for day, record in DAILY_RECORD_PRESETS.items()}
        changed = True

    record = state.setdefault("record", {})
    if "messages" not in record:
        record["messages"] = deepcopy(default_state()["record"]["messages"])
        changed = True
    return changed


def get_stage(day: int) -> dict[str, Any]:
    for stage in STAGES:
        if day in stage["days"]:
            chosen = deepcopy(stage)
            chosen.pop("days", None)
            return chosen
    chosen = deepcopy(STAGES[-1])
    chosen.pop("days", None)
    return chosen


def progress_nodes(day: int, total_days: int) -> list[dict[str, Any]]:
    nodes = [
        {"kind": "day", "day": index, "done": index < day, "active": index == day}
        for index in range(1, min(total_days, 7) + 1)
    ]
    if total_days > 8:
        nodes.append({"kind": "ellipsis"})
        nodes.append({"kind": "day", "day": total_days, "done": total_days < day, "active": total_days == day})
    return nodes


def compute_risk(record: dict[str, Any]) -> dict[str, str]:
    symptoms = record["symptoms"]
    note = record.get("reaction_note", "")
    if symptoms["vomiting"] == "有" or (symptoms["gas"] == "没有" and symptoms["pain"] == "明显"):
        return {
            "level": "红色提醒",
            "tone": "red",
            "message": "出现需要警惕的症状，建议尽快联系医生或回医院评估。",
        }
    if symptoms["pain"] == "明显" or symptoms["bloating"] == "明显" or "腹泻" in symptoms["bowel_movement"]:
        return {
            "level": "黄色观察",
            "tone": "yellow",
            "message": "今天肠道耐受一般，建议退回更清淡饮食，并继续观察。",
        }
    if "腹痛" in note or symptoms["pain"] == "轻微" or symptoms["bloating"] == "轻微":
        return {
            "level": "黄色观察",
            "tone": "yellow",
            "message": "目前恢复在可控范围内，继续按计划执行，并留意饭后反应。",
        }
    return {
        "level": "绿色稳定",
        "tone": "green",
        "message": "今天整体稳定，继续少量多餐，按计划恢复即可。",
    }


def build_summary(day: int, record: dict[str, Any]) -> dict[str, str]:
    meals = "、".join(meal["name"] for meal in record["meals"][:2])
    symptoms = record["symptoms"]
    risk = compute_risk(record)
    return {
        "diet": f"{meals}，以{get_stage(day)['title']}为主",
        "symptom": f"{record['reaction_note']}，其余症状相对稳定",
        "bowel": f"今天排便{symptoms['bowel_movement']}，排气{symptoms['gas']}",
        "advice": "明天继续清淡观察，如无加重可逐步尝试过渡饮食" if risk["tone"] != "red" else "建议尽快联系医生，必要时回医院评估",
    }


def get_day_record(state: dict[str, Any], day: int) -> dict[str, Any]:
    record = deepcopy(state["daily_records"][str(day)])
    record["messages"] = state.get("record", {}).get("messages", [])
    record["history"] = build_history(day)
    return record


def build_history(current_day: int) -> list[dict[str, str]]:
    history = []
    for day in range(current_day - 1, max(current_day - 4, 0), -1):
        history.append(
            {
                "label": f"第{day}天",
                "summary": DAILY_RECORD_PRESETS[day]["history_summary"],
            }
        )
    if not history:
        history.append({"label": "第1天起点", "summary": "从今天开始记录，先按最稳妥的节奏陪着恢复。"})
    return history


def build_dashboard(state: dict[str, Any]) -> dict[str, Any]:
    day = state["patient"]["day"]
    total_days = state["patient"]["plan_days"]
    stage = get_stage(day)
    record = get_day_record(state, day)
    risk = compute_risk(record)
    summary = build_summary(day, record)
    return {
        "patient": state["patient"],
        "stage": stage,
        "progress": progress_nodes(day, total_days),
        "stages": [
            {"title": item["title"], "range": item["range"], "active": item["key"] == stage["key"]}
            for item in STAGES
        ],
        "record": record,
        "risk": risk,
        "summary": summary,
        "profile": state["profile"],
        "updated_at": state["updated_at"],
        "symptom_meta": SYMPTOM_META,
        "plan_days": build_plan_days(day),
        "food_guide": build_food_guide(stage["key"]),
    }


def build_plan_days(current_day: int) -> list[dict[str, Any]]:
    rows = []
    for day in range(1, 15):
        stage = get_stage(day)
        detail = PLAN_DAY_DETAILS[day]
        rows.append(
            {
                "day": day,
                "stage": stage["title"],
                "active": day == current_day,
                "done": day < current_day,
                "focus": detail["focus"],
                "diet": detail["diet"],
                "tasks": detail["tasks"],
            }
        )
    return rows


def build_food_guide(current_stage_key: str) -> list[dict[str, Any]]:
    guide = []
    for item in FOOD_PROGRESS_GUIDE:
        guide.append(
            {
                **item,
                "active": item["stage_key"] == current_stage_key,
            }
        )
    return guide


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
async def index(request: Request, _: None = Depends(verify_appkey)) -> HTMLResponse:
    response = templates.TemplateResponse(request, "index.html", {})
    if APP_KEY and request.query_params.get("key", "").strip() == APP_KEY:
        response.set_cookie(COOKIE_NAME, APP_KEY, httponly=True, samesite="lax", max_age=60 * 60 * 24 * 30)
    return response


@app.get("/api/dashboard")
async def dashboard(_: None = Depends(verify_appkey)) -> dict[str, Any]:
    return build_dashboard(load_state())


@app.post("/api/checkin")
async def update_checkin(payload: SymptomUpdate, _: None = Depends(verify_appkey)) -> dict[str, Any]:
    if payload.key not in SYMPTOM_META:
        raise HTTPException(status_code=400, detail="未知症状项")
    state = load_state()
    state["daily_records"][str(state["patient"]["day"])]["symptoms"][payload.key] = payload.value
    save_state(state)
    return build_dashboard(state)


@app.post("/api/summary")
async def refresh_summary(_: None = Depends(verify_appkey)) -> dict[str, Any]:
    state = load_state()
    day = state["patient"]["day"]
    record = get_day_record(state, day)
    return {"summary": build_summary(day, record), "risk": compute_risk(record)}


@app.post("/api/quick-record")
async def quick_record(payload: QuickRecord, _: None = Depends(verify_appkey)) -> dict[str, Any]:
    state = load_state()
    current_record = state["daily_records"][str(state["patient"]["day"])]
    record = {
        "time": datetime.now().strftime("%H:%M"),
        "name": payload.meal,
        "amount": "少量",
        "reaction": payload.reaction,
    }
    current_record["meals"].insert(0, record)
    if payload.note:
        current_record["reaction_note"] = payload.note
    save_state(state)
    return build_dashboard(state)


@app.post("/api/messages")
async def add_message(payload: MessageCreate, _: None = Depends(verify_appkey)) -> dict[str, Any]:
    state = load_state()
    state["record"]["messages"].insert(
        0,
        {
            "author": payload.author,
            "relation": payload.relation,
            "text": payload.text,
            "time": datetime.now().strftime("%H:%M"),
        },
    )
    save_state(state)
    return build_dashboard(state)


@app.post("/api/day")
async def select_day(payload: DaySelect, _: None = Depends(verify_appkey)) -> dict[str, Any]:
    state = load_state()
    total_days = int(state["patient"]["plan_days"])
    if payload.day < 1 or payload.day > total_days:
        raise HTTPException(status_code=400, detail="超出计划天数")
    state["patient"]["day"] = payload.day
    save_state(state)
    return build_dashboard(state)
