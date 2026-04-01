from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.scoring import score_submission


class ScoringTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE": "data/test.sqlite3",
            }
        )
        self.ctx = self.app.app_context()
        self.ctx.push()

    def tearDown(self):
        self.ctx.pop()

    def test_score_submission_all_positive(self):
        answers = {}
        for question_id in range(1, 49):
            answers[question_id] = "是" if question_id <= 30 else "感兴趣"

        report = score_submission(answers)

        self.assertEqual(report["overall"]["total"], 48)
        self.assertEqual(report["psychological"]["score"], 18)
        self.assertEqual(report["academic"]["score"], 12)
        self.assertEqual(report["interest_career"]["score"], 18)
        self.assertTrue(report["emotion_alert"])
        self.assertEqual(len(report["interest_top"]), 3)

    def test_submit_api(self):
        client = self.app.test_client()
        answers = {str(question_id): ("是" if question_id <= 30 else "感兴趣") for question_id in range(1, 49)}

        response = client.post(
            "/api/submissions",
            json={
                "source": "test",
                "respondent": {"name": "测试学生"},
                "answers": answers,
            },
        )

        self.assertEqual(response.status_code, 201)
        payload = response.get_json()
        self.assertEqual(payload["submission"]["respondent_name"], "测试学生")
        self.assertEqual(payload["report"]["overall"]["total"], 48)


if __name__ == "__main__":
    unittest.main()
