from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from flask import current_app


INTEREST_ORDER = ["动手", "探索", "创意", "社交", "统筹", "整理"]
INTEREST_MAP = {
    "动手": {"holland": "现实型（R）", "jobs": "工程师、技师、运动员、手工匠人、机械维修、农业技术等"},
    "探索": {"holland": "研究型（I）", "jobs": "科学家、研究员、程序员、数据分析、医生、理科教师等"},
    "创意": {"holland": "艺术型（A）", "jobs": "设计师、艺术家、作家、音乐人、剪辑师、文创策划等"},
    "社交": {"holland": "社会型（S）", "jobs": "心理咨询师、教师、社工、护士、公益从业者、客服管理等"},
    "统筹": {"holland": "企业型（E）", "jobs": "企业家、管理者、销售、策划、公关、人力资源等"},
    "整理": {"holland": "常规型（C）", "jobs": "会计、文员、行政人员、档案管理、数据统计、图书管理等"},
}

INTEREST_BY_QUESTION = {
    31: "动手",
    32: "探索",
    33: "创意",
    34: "社交",
    35: "统筹",
    36: "整理",
    37: "动手",
    38: "探索",
    39: "创意",
    40: "社交",
    41: "统筹",
    42: "整理",
    43: "动手",
    44: "探索",
    45: "创意",
    46: "社交",
    47: "统筹",
    48: "整理",
}


def _resolve_questions_path() -> Path:
    configured = Path(current_app.config["QUESTIONS_PATH"])
    if configured.is_absolute():
        return configured
    return Path(current_app.root_path).joinpath(configured).resolve()


@lru_cache(maxsize=1)
def _load_questions(path_str: str) -> dict:
    with Path(path_str).open("r", encoding="utf-8") as f:
        return json.load(f)


def get_questionnaire() -> dict:
    path = _resolve_questions_path()
    return _load_questions(str(path))


def get_questions() -> list[dict]:
    return get_questionnaire()["questions"]


def get_scenarios() -> list[dict]:
    return get_questionnaire()["scenarios"]
