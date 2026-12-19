"""Module 10: Recommendation Display
Ranked list of scholarships the student qualifies for (JSON API and a simple HTML page).
Hides scholarships already applied for; flags closing-soon."""
from flask import Blueprint, jsonify, render_template_string
from common.auth_utils import login_required, page_login_required, current_user, current_user_id
from common.db import get_db
from common.eligibility import match_all
from common.time_utils import days_until

bp = Blueprint("recommend", __name__)
CLOSING_SOON_DAYS = 14


def build_recommendations(db, uid, limit=None):
    docs = {}
    for r in db.execute("SELECT scholarship_id, doc_type FROM scholarship_documents ORDER BY doc_type"):
        docs.setdefault(r["scholarship_id"], []).append(r["doc_type"])
    out = []
    for r in match_all(db, uid):
        if not r["eligible"] or r["application_id"] is not None:   # eligible only, not yet applied
            continue
        dl = days_until(r["deadline"])
        out.append({
            "scholarship_id": r["scholarship_id"], "name": r["name"], "provider": r["provider"],
            "amount": r["amount"], "deadline": r["deadline"], "days_left": dl,
            "closing_soon": dl is not None and dl <= CLOSING_SOON_DAYS,
            "match_score": r["score"], "required_docs": docs.get(r["scholarship_id"], []),
        })
    return out[:limit] if limit else out


@bp.get("/api/recommendations")
@login_required
def recommendations_json():
    return jsonify(build_recommendations(get_db(), current_user_id()))


PAGE = """
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Recommended Scholarships - Fund MyFuture</title>
<link rel="stylesheet" href="/static/style.css">
</head><body class="legacy-page">
<div class="legacy-wrap">
  <div class="spread">
    <h1>Scholarships recommended for {{ name }}</h1>
    <div class="row">
      <a class="btn sm" href="/app#/home">Open Portal</a>
      <form method="post" action="/logout"><button class="btn sm" type="submit">Log out</button></form>
    </div>
  </div>
  {% if items %}
    {% for s in items %}
    <div class="card">
      <div class="spread"><strong>{{ s.name }}</strong><span class="score">{{ s.match_score }}% match</span></div>
      <div class="muted">{{ s.provider or "" }} &middot; &#8377;{{ "{:,.0f}".format(s.amount or 0) }}</div>
      <div class="muted">Deadline: {{ s.deadline or "none" }}{% if s.days_left is not none %} ({{ s.days_left }} days left){% endif %}
        {% if s.closing_soon %}<span class="badge b-warn">Closing soon</span>{% endif %}</div>
      <div class="muted">Documents needed: {{ s.required_docs | join(", ") or "none" }}</div>
    </div>
    {% endfor %}
  {% else %}
    <div class="card empty">No matching scholarships right now. Update your profile and check again.</div>
  {% endif %}
</div>
</body></html>
"""


@bp.get("/recommendations")
@page_login_required
def recommendations_page():
    return render_template_string(PAGE, name=current_user()["name"],
                                  items=build_recommendations(get_db(), current_user_id()))
