from __future__ import annotations

import json
import random
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, render_template, request

from .db import get_db
from .questionnaire import INTEREST_ORDER, get_questionnaire
from .scoring import score_submission

bp = Blueprint("api", __name__)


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

    schools = ["实验中学", "启明学校", "一中", "育才中学"]
    genders = ["男", "女"]

    for _ in range(count):
        answers = {}
        for question in questions:
            if question["question_id"] <= 18:
                positive = random.random() < 0.48
            elif question["question_id"] <= 30:
                positive = random.random() < 0.62
            else:
                positive = random.random() < 0.5

            answers[question["question_id"]] = question["options"][0] if positive else question["options"][1]

        report = score_submission(answers)
        cursor = db.execute(
            """
            INSERT INTO submissions (respondent_name, school_name, class_name, gender, age, source, created_at)
            VALUES (?, ?, ?, ?, ?, ?, datetime('now', '-' || ? || ' days', 'localtime'))
            """,
            (
                f"学生{random.randint(1000, 9999)}",
                random.choice(schools),
                f"{random.randint(1, 12)}班",
                random.choice(genders),
                random.randint(12, 18),
                "demo_seed",
                random.randint(0, 13),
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

        created_at_shift = random.randint(0, 13)
        db.execute(
            """
            INSERT INTO submission_results (
                submission_id, total_score, overall_level, overall_desc,
                psychological_score, psychological_level, psychological_desc,
                academic_score, academic_level, academic_desc, interest_career_score,
                emotion_alert, core_interests, scenario_scores, advices, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now', '-' || ? || ' days', 'localtime'))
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
                created_at_shift,
            ),
        )

    db.commit()
    return jsonify({"seeded": count})
