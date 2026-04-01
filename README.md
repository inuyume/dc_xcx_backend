# xcx-server

基于 Flask 的测评后端，服务于 `xcx` 项目的量表提交、结果解读、聚合分析和数据大屏展示。

## 功能

- 读取 `../xcx/tk/questions.json` 题库
- 按 `xcx/tk/main.md` 的规则计算心理、学业、兴趣职业三个维度
- 保存原始答题、汇总结果和兴趣方向到 SQLite
- 提供提交测评、查询单份报告、聚合分析接口
- 提供 `/dashboard` 大屏页面
- 提供示例数据生成接口，方便本地演示

## 目录

```text
xcx-server/
├── app/
│   ├── __init__.py
│   ├── db.py
│   ├── questionnaire.py
│   ├── routes.py
│   ├── scoring.py
│   ├── static/dashboard.css
│   └── templates/dashboard.html
├── data/
├── tests/
├── requirements.txt
└── run.py
```

## 启动

```bash
cd xcx-server
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 run.py
```

启动后可访问：

- `http://127.0.0.1:5000/api/health`
- `http://127.0.0.1:5000/api/scale`
- `http://127.0.0.1:5000/dashboard`

## API

### `POST /api/submissions`

请求体示例：

```json
{
  "source": "miniapp",
  "respondent": {
    "name": "匿名用户"
  },
  "answers": {
    "1": "是",
    "2": "否",
    "3": "是"
  }
}
```

说明：

- `answers` 需要提交完整 48 题
- 支持的答案值仅有 `是`、`否`、`感兴趣`、`不感兴趣`
- `respondent` 可省略；匿名模式下无需提交年级等身份信息

### `GET /api/submissions/<id>`

返回单次提交的原始信息和评分报告。

### `GET /api/analytics/overview`

返回：

- 提交总数
- 平均总分与三大维度均值
- 情绪预警率
- 整体状态分布
- 情景模块平均得分
- 兴趣方向热度
- 最近提交记录

### `GET /api/analytics/trends?days=14`

返回指定天数内的按日提交趋势。

### `POST /api/admin/seed-demo`

请求体示例：

```json
{
  "count": 20
}
```

用于快速生成演示数据，便于查看大屏效果。

## 数据库

默认数据库文件：

```text
xcx-server/data/xcx.sqlite3
```

包含三张表：

- `submissions`
- `submission_answers`
- `submission_results`
