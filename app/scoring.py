from __future__ import annotations

from collections import Counter

from .questionnaire import INTEREST_BY_QUESTION, INTEREST_MAP, INTEREST_ORDER, get_questions


def normalize_answer(answer: str) -> str:
    mapping = {
        "是": "是",
        "否": "否",
        "感兴趣": "感兴趣",
        "不感兴趣": "不感兴趣",
    }
    if answer not in mapping:
        raise ValueError(f"不支持的作答值: {answer}")
    return mapping[answer]


def answer_to_score(answer: str) -> int:
    return 1 if answer in {"是", "感兴趣"} else 0


def get_psychological_summary(score: int) -> dict:
    if score <= 6:
        return {
            "score": score,
            "max": 18,
            "level": "良好状态",
            "desc": "情绪稳定，自我认知积极，人际适应能力强，能较好应对学习生活中的压力和挫折，无明显心理困扰。",
        }
    if score <= 12:
        return {
            "score": score,
            "max": 18,
            "level": "轻度困扰",
            "desc": "偶尔会出现情绪波动、自我怀疑或人际不适，面对压力时调节能力一般，建议加强自我调节并获得更多支持。",
        }
    return {
        "score": score,
        "max": 18,
        "level": "中度及以上困扰",
        "desc": "频繁出现情绪低落、焦虑、自卑等负面感受，人际适应困难，面对挫折易逃避，建议及时介入专业心理支持。",
    }


def get_academic_summary(score: int) -> dict:
    if score >= 9:
        return {
            "score": score,
            "max": 12,
            "level": "优秀适配",
            "desc": "有良好的学习习惯，能认知自身学科优劣势，并具备较明确的学业目标和规划能力。",
        }
    if score >= 4:
        return {
            "score": score,
            "max": 12,
            "level": "一般适配",
            "desc": "具备基本学习习惯，但系统性和目标感仍有提升空间，建议进一步强化计划与执行。",
        }
    return {
        "score": score,
        "max": 12,
        "level": "适配不足",
        "desc": "学习习惯和规划意识较弱，容易受到外界干扰，建议从基础学习流程和小目标管理开始提升。",
    }


def get_overall_summary(total: int) -> dict:
    if total >= 40:
        return {
            "total": total,
            "max": 48,
            "level": "优秀发展状态",
            "desc": "心理健康状态良好，学业适配性高，兴趣方向较清晰，具备较好的自主发展和规划能力。",
        }
    if total >= 25:
        return {
            "total": total,
            "max": 48,
            "level": "中等发展状态",
            "desc": "心理状态基本稳定或存在轻度困扰，学业适配性一般，兴趣方向有初步倾向，建议继续优化学习习惯并深入探索兴趣。",
        }
    return {
        "total": total,
        "max": 48,
        "level": "待提升发展状态",
        "desc": "心理状态、学业适配与兴趣探索存在较明显提升空间，建议优先关注心理支持，再逐步提升学习习惯与方向感。",
    }


def build_advices(psychological: dict, academic: dict, interest_top: list[dict], emotion_alert: bool) -> list[str]:
    advices: list[str] = []

    if psychological["level"] == "良好状态":
        advices.append("心理维度保持良好，可继续参与集体活动和兴趣拓展，持续培养心理韧性。")
    elif psychological["level"] == "轻度困扰":
        advices.append("建议练习深呼吸、运动、倾诉或情绪日记等基础情绪调节方法，并获得家长或老师更多肯定与支持。")
    else:
        advices.append("建议尽快联系学校心理教师或专业心理咨询资源，优先稳定情绪并减少不必要的学业压力。")

    if emotion_alert:
        advices.append("情绪状态模块得分较高，建议对睡眠、烦躁、压抑和逃避反应做重点追踪，必要时尽快安排进一步访谈。")

    if academic["level"] == "优秀适配":
        advices.append("学业维度较好，可围绕核心兴趣制定进阶目标，并提前了解目标专业或院校的能力要求。")
    elif academic["level"] == "一般适配":
        advices.append("建议梳理学科优劣势，建立周计划和固定的预习、听课、复习流程，提升学习系统性。")
    else:
        advices.append("建议从短时专注训练和小目标达成开始，逐步建立基本学习习惯与规划意识。")

    if interest_top:
        joined = " + ".join(item["type"] for item in interest_top[:2])
        advices.append(f"当前较突出的兴趣方向为 {joined}，可优先安排对应的校园活动、社团或实践体验来验证长期匹配度。")
    else:
        advices.append("兴趣方向暂不清晰，建议增加科创、文创、公益、组织协作等多类型活动体验。")

    return advices


def score_submission(answers: dict[int, str] | dict[str, str]) -> dict:
    normalized_answers = {int(k): normalize_answer(v) for k, v in answers.items()}
    questions = get_questions()

    missing = [q["question_id"] for q in questions if q["question_id"] not in normalized_answers]
    if missing:
        raise ValueError(f"缺少题目答案: {missing[:5]}")

    answer_rows: list[dict] = []
    scenario_scores_map: dict[int, dict] = {}
    interest_counter: Counter[str] = Counter()

    for question in questions:
        question_id = question["question_id"]
        answer = normalized_answers[question_id]
        score = answer_to_score(answer)
        interest_type = INTEREST_BY_QUESTION.get(question_id)

        if interest_type and score == 1:
            interest_counter[interest_type] += 1

        scenario_id = question["scenario"]
        row = scenario_scores_map.setdefault(
            scenario_id,
            {
                "id": scenario_id,
                "name": question["scenario_name"],
                "score": 0,
                "max": 0,
            },
        )
        row["score"] += score
        row["max"] += 1

        answer_rows.append(
            {
                "question_id": question_id,
                "scenario_id": scenario_id,
                "scenario_name": question["scenario_name"],
                "dimension_type": question["dimension_type"],
                "dimension_name": question["dimension"],
                "interest_type": interest_type,
                "answer": answer,
                "score": score,
            }
        )

    scenario_scores = [scenario_scores_map[idx] for idx in sorted(scenario_scores_map)]
    psychological_score = sum(item["score"] for item in scenario_scores if item["id"] <= 3)
    academic_score = sum(item["score"] for item in scenario_scores if 4 <= item["id"] <= 5)
    interest_career_score = sum(item["score"] for item in scenario_scores if item["id"] >= 6)
    total = psychological_score + academic_score + interest_career_score
    emotion_alert = scenario_scores_map[1]["score"] >= 4

    psychological = get_psychological_summary(psychological_score)
    academic = get_academic_summary(academic_score)
    overall = get_overall_summary(total)

    interest_top = []
    for interest_type, count in sorted(
        interest_counter.items(),
        key=lambda item: (-item[1], INTEREST_ORDER.index(item[0])),
    )[:3]:
        mapping = INTEREST_MAP[interest_type]
        interest_top.append(
            {
                "type": interest_type,
                "count": count,
                "holland": mapping["holland"],
                "jobs": mapping["jobs"],
            }
        )

    advices = build_advices(psychological, academic, interest_top, emotion_alert)

    return {
        "scenario_scores": scenario_scores,
        "psychological": psychological,
        "academic": academic,
        "interest_career": {
            "score": interest_career_score,
            "max": 18,
            "level": "发展参考",
            "desc": "用于识别核心兴趣方向与潜在职业倾向，不做高低等级判定。",
        },
        "overall": overall,
        "emotion_alert": emotion_alert,
        "interest_top": interest_top,
        "advices": advices,
        "answer_rows": answer_rows,
    }
