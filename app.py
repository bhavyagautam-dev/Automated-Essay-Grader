
import os
import re
import json
import sqlite3

from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

app = Flask(__name__)

MODEL = "openai/gpt-oss-20b"
API_KEY = os.getenv("GROQ_API_KEY")


# Database setup
def init_db():
    conn = sqlite3.connect("essays.db")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            essay TEXT,
            score INTEGER,
            word_count INTEGER
        )
    """)

    conn.commit()
    conn.close()


# Save evaluation
def save_result(essay, result):
    conn = sqlite3.connect("essays.db")

    conn.execute("""
        INSERT INTO results (essay, score, word_count)
        VALUES (?, ?, ?)
    """, (essay, result["score"], result["words"]))

    conn.commit()
    conn.close()


# Rule-based fallback
def fallback_evaluation(essay):

    words = re.findall(r'\b[a-zA-Z]+\b', essay.lower())
    sentences = [
        s for s in re.split(r'[.!?]+', essay) if s.strip()
    ]

    count = len(words)
    unique = len(set(words))

    vocabulary = min(25, round(unique / count * 35))
    length = min(25, round(count / 10))
    structure = min(25, len(sentences) * 4)

    errors = [
        r'\bi is\b',
        r'\bhe go\b',
        r'\bshe go\b',
        r'\bthey is\b',
        r'\bwe was\b',
        r'\btheir is\b'
    ]

    grammar = max(
        0,
        25 - sum(bool(re.search(p, essay.lower())) for p in errors) * 5
    )

    suspicious = sum(
        len(w) >= 7 and
        sum(c in "aeiou" for c in w) / len(w) < 0.15
        for w in words
    )

    score = min(100, length + vocabulary + structure + grammar)

    if suspicious / count > 0.25:
        score = min(score, 10)

    feedback = ["Basic rule-based evaluation was used."]

    if count < 100:
        feedback.append("Try writing a more detailed essay.")

    if grammar < 25:
        feedback.append("Review your grammar.")

    return {
        "score": score,
        "words": count,
        "sentences": len(sentences),
        "content_quality": 0,
        "topic_relevance": 0,
        "organization": structure,
        "grammar": grammar,
        "vocabulary": vocabulary,
        "summary": "Rule-based evaluation only.",
        "strengths": ["Essay was successfully submitted."],
        "improvements": feedback,
        "feedback": feedback,
        "evaluation_mode": "Rule-based fallback"
    }


# Actual GenAI evaluation
def evaluate_with_ai(essay, topic):

    if not API_KEY:
        raise ValueError("Groq API key is missing.")

    client = Groq(api_key=API_KEY)

    prompt = f"""
You are an expert English essay evaluator.

Evaluate the student's essay fairly and objectively.

Essay topic: {topic if topic else "Not specified"}

Student essay:
{essay}

Evaluate these five criteria:

1. Content quality: 0 to 30
2. Topic relevance: 0 to 20
3. Organization: 0 to 20
4. Grammar: 0 to 15
5. Vocabulary: 0 to 15

Total score must equal the sum of these five scores.

Important instructions:
- Understand the actual meaning of the essay.
- Detect meaningless or random text.
- Do not give high marks to gibberish.
- Do not assume an essay is good just because it is long.
- Give constructive and specific feedback.
- Do not invent grammar mistakes.
- If topic is not specified, evaluate general coherence.

Return ONLY valid JSON in this format:

{{
  "content_quality": 0,
  "topic_relevance": 0,
  "organization": 0,
  "grammar": 0,
  "vocabulary": 0,
  "summary": "Short evaluation summary",
  "strengths": ["Strength one", "Strength two"],
  "improvements": ["Suggestion one", "Suggestion two"]
}}
"""

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": "You are an accurate and fair essay evaluation assistant. Return valid JSON only."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.2,
        max_completion_tokens=1200,
        response_format={"type": "json_object"}
    )

    result = json.loads(
        response.choices[0].message.content
    )

    criteria = [
        "content_quality",
        "topic_relevance",
        "organization",
        "grammar",
        "vocabulary"
    ]

    limits = [30, 20, 20, 15, 15]

    for key, limit in zip(criteria, limits):
        value = int(result.get(key, 0))
        result[key] = max(0, min(limit, value))

    score = sum(result[key] for key in criteria)

    words = re.findall(r'\b[a-zA-Z]+\b', essay)
    sentences = [
        s for s in re.split(r'[.!?]+', essay) if s.strip()
    ]

    result.update({
        "score": score,
        "words": len(words),
        "sentences": len(sentences),
        "feedback": result.get("improvements", []),
        "evaluation_mode": "GenAI - GPT-OSS 20B"
    })

    return result


# Home page
@app.route("/")
def home():
    return render_template("index.html")


# Evaluate essay
@app.route("/evaluate", methods=["POST"])
def evaluate():

    data = request.get_json(silent=True) or {}

    essay = data.get("essay", "").strip()
    topic = data.get("topic", "").strip()

    words = re.findall(r'\b[a-zA-Z]+\b', essay)

    if len(words) < 10:
        return jsonify({
            "error": "Please enter at least 10 words."
        }), 400

    if len(essay) > 12000:
        return jsonify({
            "error": "Essay is too long. Maximum 12000 characters."
        }), 400

    try:
        result = evaluate_with_ai(essay, topic)

    except Exception as error:
        print("GenAI Error:", str(error))
        result = fallback_evaluation(essay)
        result["api_warning"] = (
            "GenAI was unavailable. Rule-based fallback was used."
        )

    save_result(essay, result)

    return jsonify(result)


# Evaluation history
@app.route("/history")
def history():

    conn = sqlite3.connect("essays.db")
    conn.row_factory = sqlite3.Row

    records = conn.execute(
        "SELECT * FROM results ORDER BY id DESC"
    ).fetchall()

    conn.close()

    return jsonify([dict(row) for row in records])


# API health check
@app.route("/health")
def health():
    return jsonify({
        "status": "running",
        "model": MODEL,
        "genai_configured": bool(API_KEY)
    })


init_db()

if __name__ == "__main__":
    app.run(debug=True)
