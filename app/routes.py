from __future__ import annotations

import json
import random
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, render_template, request

from .db import get_db
from .questionnaire import INTEREST_BY_QUESTION, INTEREST_ORDER, get_questionnaire
from .scoring import score_submission

bp = Blueprint("api", __name__)

SCHOOL_POOL = [
    {"name": "启明实验学校", "grades": [("七年级", 12), ("八年级", 13), ("九年级", 14)]},
    {"name": "海川中学", "grades": [("七年级", 12), ("八年级", 13), ("九年级", 14)]},
    {"name": "新禾高级中学", "grades": [("高一", 15), ("高二", 16), ("高三", 17)]},
    {"name": "远航中学", "grades": [("高一", 15), ("高二", 16), ("高三", 17)]},
    {"name": "青云职业学校", "grades": [("职一", 15), ("职二", 16), ("职三", 17)]},
]

PROFILE_TEMPLATES = [
    {
        "name": "稳定进取型",
        "weight": 20,
        "distress": (0.08, 0.28),
        "resilience": (0.68, 0.9),
        "social": (0.58, 0.88),
        "study": (0.7, 0.92),
        "planning": (0.68, 0.92),
        "exploration": (0.45, 0.72),
        "interest_focus": ["探索", "整理"],
        "interest_secondary": ["统筹"],
    },
    {
        "name": "均衡探索型",
        "weight": 18,
        "distress": (0.16, 0.36),
        "resilience": (0.48, 0.76),
        "social": (0.45, 0.74),
        "study": (0.5, 0.78),
        "planning": (0.46, 0.72),
        "exploration": (0.62, 0.88),
        "interest_focus": ["探索", "创意"],
        "interest_secondary": ["社交", "动手"],
    },
    {
        "name": "组织协作型",
        "weight": 16,
        "distress": (0.12, 0.34),
        "resilience": (0.5, 0.8),
        "social": (0.66, 0.92),
        "study": (0.52, 0.82),
        "planning": (0.62, 0.9),
        "exploration": (0.42, 0.72),
        "interest_focus": ["社交", "统筹"],
        "interest_secondary": ["整理"],
    },
    {
        "name": "动手实践型",
        "weight": 16,
        "distress": (0.14, 0.38),
        "resilience": (0.46, 0.76),
        "social": (0.34, 0.66),
        "study": (0.42, 0.74),
        "planning": (0.38, 0.68),
        "exploration": (0.4, 0.68),
        "interest_focus": ["动手", "探索"],
        "interest_secondary": ["整理"],
    },
    {
        "name": "创意表达型",
        "weight": 14,
        "distress": (0.18, 0.42),
        "resilience": (0.42, 0.72),
        "social": (0.38, 0.7),
        "study": (0.36, 0.68),
        "planning": (0.34, 0.64),
        "exploration": (0.58, 0.86),
        "interest_focus": ["创意", "社交"],
        "interest_secondary": ["探索"],
    },
    {
        "name": "压力波动型",
        "weight": 10,
        "distress": (0.52, 0.84),
        "resilience": (0.18, 0.48),
        "social": (0.16, 0.54),
        "study": (0.24, 0.58),
        "planning": (0.18, 0.52),
        "exploration": (0.22, 0.6),
        "interest_focus": ["社交", "创意"],
        "interest_secondary": ["动手", "探索"],
    },
    {
        "name": "方向待定型",
        "weight": 6,
        "distress": (0.24, 0.56),
        "resilience": (0.28, 0.6),
        "social": (0.24, 0.62),
        "study": (0.18, 0.52),
        "planning": (0.12, 0.46),
        "exploration": (0.18, 0.56),
        "interest_focus": [],
        "interest_secondary": INTEREST_ORDER,
    },
]

def _sample_range(low: float, high: float) -> float:
    return round(random.uniform(low, high), 4)


def _clamp(value: float, low: float = 0.03, high: float = 0.97) -> float:
    return max(low, min(high, value))


def _chance(value: float) -> bool:
    return random.random() < value


def _pick_school_record() -> dict:
    school = random.choices(SCHOOL_POOL, weights=[22, 18, 19, 17, 10], k=1)[0]
    grade_name, base_age = random.choice(school["grades"])
    class_name = f"{grade_name}{random.randint(1, 12)}班"
    age = base_age + random.choice([0, 0, 0, 1, -1])
    return {
        "school_name": school["name"],
        "class_name": class_name,
        "age": max(12, min(age, 18)),
    }


def _build_profile() -> dict:
    template = random.choices(PROFILE_TEMPLATES, weights=[item["weight"] for item in PROFILE_TEMPLATES], k=1)[0]
    profile = {
        "name": template["name"],
        "distress": _sample_range(*template["distress"]),
        "resilience": _sample_range(*template["resilience"]),
        "social": _sample_range(*template["social"]),
        "study": _sample_range(*template["study"]),
        "planning": _sample_range(*template["planning"]),
        "exploration": _sample_range(*template["exploration"]),
        "interest_focus": template["interest_focus"],
        "interest_secondary": template["interest_secondary"],
    }
    return profile


def _interest_probability(profile: dict, interest_type: str) -> float:
    base = 0.12 + profile["exploration"] * 0.28

    if interest_type in profile["interest_focus"]:
        base += 0.42
    elif interest_type in profile["interest_secondary"]:
        base += 0.18

    if interest_type == "探索":
        base += profile["study"] * 0.08 + profile["planning"] * 0.06
    elif interest_type == "整理":
        base += profile["planning"] * 0.14
    elif interest_type == "社交":
        base += profile["social"] * 0.16
    elif interest_type == "统筹":
        base += profile["planning"] * 0.12 + profile["social"] * 0.08
    elif interest_type == "创意":
        base += profile["exploration"] * 0.1
    elif interest_type == "动手":
        base += (1 - profile["study"]) * 0.04 + profile["resilience"] * 0.04

    return _clamp(base + random.uniform(-0.08, 0.08), 0.08, 0.96)


def _answer_probability(question_id: int, profile: dict) -> float:
    if question_id in range(1, 7):
        base = 0.1 + profile["distress"] * 0.76
        if question_id in {2, 6}:
            base += 0.04
        return _clamp(base + random.uniform(-0.08, 0.08))

    if question_id in {7, 8, 9, 10}:
        base = 0.08 + profile["distress"] * 0.54 + (1 - profile["resilience"]) * 0.22
        return _clamp(base + random.uniform(-0.1, 0.1))

    if question_id in {11, 12}:
        base = 0.16 + profile["resilience"] * 0.72 - profile["distress"] * 0.18
        return _clamp(base + random.uniform(-0.08, 0.08))

    if question_id in {13, 14, 15, 16}:
        base = 0.08 + profile["distress"] * 0.32 + (1 - profile["social"]) * 0.46
        return _clamp(base + random.uniform(-0.08, 0.1))

    if question_id in {17, 18}:
        base = 0.14 + profile["social"] * 0.74 + profile["resilience"] * 0.08
        return _clamp(base + random.uniform(-0.08, 0.08))

    if question_id in {19, 20, 21, 22, 24}:
        base = 0.18 + profile["study"] * 0.68 + profile["planning"] * 0.1
        if question_id == 21:
            base += profile["exploration"] * 0.05
        return _clamp(base + random.uniform(-0.08, 0.08))

    if question_id == 23:
        base = 0.12 + (1 - profile["study"]) * 0.62 + profile["distress"] * 0.08
        return _clamp(base + random.uniform(-0.08, 0.08))

    if question_id in {25, 26, 27, 28, 30}:
        base = 0.16 + profile["planning"] * 0.7 + profile["study"] * 0.08
        if question_id == 30:
            base += profile["exploration"] * 0.08
        return _clamp(base + random.uniform(-0.08, 0.08))

    if question_id == 29:
        base = 0.14 + (1 - profile["planning"]) * 0.62 + profile["distress"] * 0.05
        return _clamp(base + random.uniform(-0.08, 0.08))

    interest_type = INTEREST_BY_QUESTION[question_id]
    return _interest_probability(profile, interest_type)


def _generate_answers(questions: list[dict], profile: dict) -> dict[int, str]:
    answers: dict[int, str] = {}

    for question in questions:
        question_id = question["question_id"]
        answer_yes = _chance(_answer_probability(question_id, profile))
        if question["answer_type"] == "是/否":
            answers[question_id] = "是" if answer_yes else "否"
        else:
            answers[question_id] = "感兴趣" if answer_yes else "不感兴趣"

    # 保持兴趣维度有主次分层，避免全低或全高导致画像失真。
    positive_interest_count = sum(1 for qid in range(31, 49) if answers[qid] == "感兴趣")
    if positive_interest_count < 3:
        for interest_type in (profile["interest_focus"] or INTEREST_ORDER[:2])[:2]:
            for question_id, mapped_type in INTEREST_BY_QUESTION.items():
                if mapped_type == interest_type:
                    answers[question_id] = "感兴趣"
    elif positive_interest_count > 12:
        for question_id in random.sample(list(range(31, 49)), k=positive_interest_count - 12):
            if INTEREST_BY_QUESTION[question_id] not in profile["interest_focus"]:
                answers[question_id] = "不感兴趣"

    return answers


def _generate_created_at() -> str:
    days_back = int(round(random.triangular(0, 59, 9)))
    base_date = datetime.now() - timedelta(days=days_back)

    weekday = base_date.weekday()
    if weekday < 5:
        hour = random.choices([9, 10, 14, 15, 19, 20, 21], weights=[8, 7, 9, 8, 15, 18, 13], k=1)[0]
    else:
        hour = random.choices([10, 11, 15, 16, 19, 20, 21], weights=[7, 8, 10, 10, 14, 17, 12], k=1)[0]

    minute = random.choice([0, 5, 10, 12, 15, 20, 25, 30, 35, 40, 45, 50, 55]) + random.randint(0, 3)
    created_at = base_date.replace(hour=hour, minute=min(minute, 59), second=random.randint(0, 45), microsecond=0)
    return created_at.strftime("%Y-%m-%d %H:%M:%S")


def _options_response():
    return ("", 204)


def _fetch_submission(submission_id: int):
    db = get_db()
    submission = db.execute(
        """
        SELECT s.*, r.total_score, r.overall_level, r.overall_desc, r.psychological_score,
               r.psychological_level, r.psychological_desc, r.academic_score, r.academic_level,
               r.academic_desc, r.interest_career_score, r.emotion_alert, r.core_interests,
               r.scenario_scores, r.advices
        FROM submissions s
        JOIN submission_results r ON r.submission_id = s.id
        WHERE s.id = ?
        """,
        (submission_id,),
    ).fetchone()
    if submission is None:
        return None

    answer_rows = db.execute(
        """
        SELECT question_id, scenario_id, scenario_name, dimension_type, dimension_name,
               interest_type, answer, score
        FROM submission_answers
        WHERE submission_id = ?
        ORDER BY question_id
        """,
        (submission_id,),
    ).fetchall()

    return {
        "submission": {
            "id": submission["id"],
            "respondent_name": submission["respondent_name"],
            "school_name": submission["school_name"],
            "class_name": submission["class_name"],
            "gender": submission["gender"],
            "age": submission["age"],
            "source": submission["source"],
            "created_at": submission["created_at"],
        },
        "report": {
            "overall": {
                "total": submission["total_score"],
                "max": 48,
                "level": submission["overall_level"],
                "desc": submission["overall_desc"],
            },
            "psychological": {
                "score": submission["psychological_score"],
                "max": 18,
                "level": submission["psychological_level"],
                "desc": submission["psychological_desc"],
            },
            "academic": {
                "score": submission["academic_score"],
                "max": 12,
                "level": submission["academic_level"],
                "desc": submission["academic_desc"],
            },
            "interest_career": {
                "score": submission["interest_career_score"],
                "max": 18,
                "level": "发展参考",
                "desc": "用于识别核心兴趣方向与潜在职业倾向，不做高低等级判定。",
            },
            "emotion_alert": bool(submission["emotion_alert"]),
            "interest_top": json.loads(submission["core_interests"]),
            "scenario_scores": json.loads(submission["scenario_scores"]),
            "advices": json.loads(submission["advices"]),
            "answer_rows": [dict(row) for row in answer_rows],
        },
    }


@bp.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


@bp.route("/api/health", methods=["GET", "OPTIONS"])
def health():
    if request.method == "OPTIONS":
        return _options_response()
    return jsonify({"status": "ok", "service": "xcx-server", "time": datetime.now().isoformat()})


@bp.route("/api/scale", methods=["GET", "OPTIONS"])
def scale():
    if request.method == "OPTIONS":
        return _options_response()
    return jsonify(get_questionnaire())


@bp.route("/api/submissions", methods=["POST", "OPTIONS"])
def create_submission():
    if request.method == "OPTIONS":
        return _options_response()

    payload = request.get_json(silent=True) or {}
    answers = payload.get("answers") or {}

    try:
        report = score_submission(answers)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    respondent = payload.get("respondent", {})
    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO submissions (respondent_name, school_name, class_name, gender, age, source)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            respondent.get("name"),
            respondent.get("school_name"),
            respondent.get("class_name"),
            respondent.get("gender"),
            respondent.get("age"),
            payload.get("source", "api"),
        ),
    )
    submission_id = cursor.lastrowid

    for row in report["answer_rows"]:
        db.execute(
            """
            INSERT INTO submission_answers (
                submission_id, question_id, scenario_id, scenario_name, dimension_type,
                dimension_name, interest_type, answer, score
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                submission_id,
                row["question_id"],
                row["scenario_id"],
                row["scenario_name"],
                row["dimension_type"],
                row["dimension_name"],
                row["interest_type"],
                row["answer"],
                row["score"],
            ),
        )

    db.execute(
        """
        INSERT INTO submission_results (
            submission_id, total_score, overall_level, overall_desc,
            psychological_score, psychological_level, psychological_desc,
            academic_score, academic_level, academic_desc, interest_career_score,
            emotion_alert, core_interests, scenario_scores, advices
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            submission_id,
            report["overall"]["total"],
            report["overall"]["level"],
            report["overall"]["desc"],
            report["psychological"]["score"],
            report["psychological"]["level"],
            report["psychological"]["desc"],
            report["academic"]["score"],
            report["academic"]["level"],
            report["academic"]["desc"],
            report["interest_career"]["score"],
            1 if report["emotion_alert"] else 0,
            json.dumps(report["interest_top"], ensure_ascii=False),
            json.dumps(report["scenario_scores"], ensure_ascii=False),
            json.dumps(report["advices"], ensure_ascii=False),
        ),
    )
    db.commit()

    saved = _fetch_submission(submission_id)
    return jsonify(saved), 201


@bp.route("/api/submissions/<int:submission_id>", methods=["GET", "OPTIONS"])
def get_submission(submission_id: int):
    if request.method == "OPTIONS":
        return _options_response()
    payload = _fetch_submission(submission_id)
    if payload is None:
        return jsonify({"error": "submission not found"}), 404
    return jsonify(payload)


@bp.route("/api/analytics/overview", methods=["GET", "OPTIONS"])
def analytics_overview():
    if request.method == "OPTIONS":
        return _options_response()

    db = get_db()
    totals = db.execute(
        """
        SELECT COUNT(*) AS total_submissions,
               COALESCE(AVG(total_score), 0) AS avg_total_score,
               COALESCE(AVG(psychological_score), 0) AS avg_psychological_score,
               COALESCE(AVG(academic_score), 0) AS avg_academic_score,
               COALESCE(AVG(interest_career_score), 0) AS avg_interest_score,
               COALESCE(AVG(emotion_alert), 0) AS emotion_alert_rate
        FROM submission_results
        """
    ).fetchone()

    overall_distribution = [
        dict(row)
        for row in db.execute(
            """
            SELECT overall_level AS name, COUNT(*) AS value
            FROM submission_results
            GROUP BY overall_level
            ORDER BY value DESC
            """
        ).fetchall()
    ]

    scenario_scores = [
        dict(row)
        for row in db.execute(
            """
            SELECT scenario_name AS name,
                   ROUND(AVG(score), 2) AS avg_score,
                   COUNT(*) / 6 AS sample_count
            FROM submission_answers
            GROUP BY scenario_id, scenario_name
            ORDER BY scenario_id
            """
        ).fetchall()
    ]

    interest_counter = {name: 0 for name in INTEREST_ORDER}
    for row in db.execute("SELECT core_interests FROM submission_results").fetchall():
        for item in json.loads(row["core_interests"]):
            interest_counter[item["type"]] += 1

    latest_submissions = [
        dict(row)
        for row in db.execute(
            """
            SELECT s.id, COALESCE(s.respondent_name, '匿名') AS respondent_name,
                   s.created_at, r.total_score, r.overall_level
            FROM submissions s
            JOIN submission_results r ON r.submission_id = s.id
            ORDER BY s.id DESC
            LIMIT 10
            """
        ).fetchall()
    ]

    return jsonify(
        {
            "totals": {
                "total_submissions": totals["total_submissions"],
                "avg_total_score": round(totals["avg_total_score"], 2),
                "avg_psychological_score": round(totals["avg_psychological_score"], 2),
                "avg_academic_score": round(totals["avg_academic_score"], 2),
                "avg_interest_score": round(totals["avg_interest_score"], 2),
                "emotion_alert_rate": round(float(totals["emotion_alert_rate"]) * 100, 2),
            },
            "overall_distribution": overall_distribution,
            "scenario_scores": scenario_scores,
            "interest_distribution": [{"name": key, "value": value} for key, value in interest_counter.items()],
            "latest_submissions": latest_submissions,
        }
    )


@bp.route("/api/analytics/trends", methods=["GET", "OPTIONS"])
def analytics_trends():
    if request.method == "OPTIONS":
        return _options_response()

    days = max(1, min(int(request.args.get("days", 14)), 90))
    start_date = (datetime.now() - timedelta(days=days - 1)).date().isoformat()
    db = get_db()

    rows = db.execute(
        """
        SELECT substr(created_at, 1, 10) AS date,
               COUNT(*) AS submissions,
               ROUND(AVG(total_score), 2) AS avg_total_score
        FROM submission_results
        WHERE substr(created_at, 1, 10) >= ?
        GROUP BY substr(created_at, 1, 10)
        ORDER BY date
        """,
        (start_date,),
    ).fetchall()

    return jsonify({"days": days, "items": [dict(row) for row in rows]})


@bp.route("/api/admin/seed-demo", methods=["POST", "OPTIONS"])
def seed_demo():
    if request.method == "OPTIONS":
        return _options_response()

    count = max(1, min(int((request.get_json(silent=True) or {}).get("count", 20)), 200))
    questions = get_questionnaire()["questions"]
    db = get_db()

    for _ in range(count):
        profile = _build_profile()
        answers = _generate_answers(questions, profile)
        report = score_submission(answers)
        school_record = _pick_school_record()
        created_at = _generate_created_at()
        source = random.choices(
            ["miniapp", "school_batch", "teacher_guided", "career_workshop"],
            weights=[46, 26, 18, 10],
            k=1,
        )[0]

        cursor = db.execute(
            """
            INSERT INTO submissions (respondent_name, school_name, class_name, gender, age, source, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                None,
                school_record["school_name"],
                school_record["class_name"],
                random.choices(["男", "女"], weights=[51, 49], k=1)[0],
                school_record["age"],
                source,
                created_at,
            ),
        )
        submission_id = cursor.lastrowid

        for row in report["answer_rows"]:
            db.execute(
                """
                INSERT INTO submission_answers (
                    submission_id, question_id, scenario_id, scenario_name, dimension_type,
                    dimension_name, interest_type, answer, score
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    submission_id,
                    row["question_id"],
                    row["scenario_id"],
                    row["scenario_name"],
                    row["dimension_type"],
                    row["dimension_name"],
                    row["interest_type"],
                    row["answer"],
                    row["score"],
                ),
            )

        db.execute(
            """
            INSERT INTO submission_results (
                submission_id, total_score, overall_level, overall_desc,
                psychological_score, psychological_level, psychological_desc,
                academic_score, academic_level, academic_desc, interest_career_score,
                emotion_alert, core_interests, scenario_scores, advices, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                submission_id,
                report["overall"]["total"],
                report["overall"]["level"],
                report["overall"]["desc"],
                report["psychological"]["score"],
                report["psychological"]["level"],
                report["psychological"]["desc"],
                report["academic"]["score"],
                report["academic"]["level"],
                report["academic"]["desc"],
                report["interest_career"]["score"],
                1 if report["emotion_alert"] else 0,
                json.dumps(report["interest_top"], ensure_ascii=False),
                json.dumps(report["scenario_scores"], ensure_ascii=False),
                json.dumps(report["advices"], ensure_ascii=False),
                created_at,
            ),
        )

    db.commit()
    return jsonify({"seeded": count})
