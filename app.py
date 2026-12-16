import os
from datetime import datetime, timezone, timedelta
from secrets import compare_digest

import nh3
import sqlalchemy as sa
from flask import Flask, abort, jsonify, redirect, render_template, request, url_for

app = Flask(__name__)
app.config["CONTACT_URL"] = "https://tax-lawyer.biz/contact/"
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
db = sa.create_engine(os.getenv("DATABASE_URL", "sqlite:///blog.db"), pool_pre_ping=True)
metadata = sa.MetaData()
posts = sa.Table(
    "posts", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("title", sa.Text, nullable=False),
    sa.Column("body", sa.Text, nullable=False),
    sa.Column("category", sa.Text, nullable=False),
    sa.Column("published_at", sa.DateTime, index=True),
)
JST = timezone(timedelta(hours=9))


def initialize():
    with db.begin() as conn:
        if db.dialect.name == "postgresql":
            conn.execute(sa.text("SELECT pg_advisory_xact_lock(8167)"))
        if not sa.inspect(conn).has_table(posts.name):
            metadata.create_all(conn)
            conn.execute(posts.insert().values(
                title="株式会社Experienceを設立しました",
                category="お知らせ",
                body="<p>2025年6月30日、岡山市北区に株式会社Experienceを設立しました。</p>"
                     "<p>このブログでは、事業の取り組みや日々の活動をお伝えします。どうぞよろしくお願いいたします。</p>",
                published_at=datetime(2025, 6, 30),
            ))


initialize()
public = sa.select(posts).where(posts.c.published_at.is_not(None))


@app.get("/")
@app.get("/blog")
def listing():
    home = request.path == "/"
    page = 1 if home else request.args.get("page", 1, type=int)
    if not 1 <= page <= 1000000:
        abort(404)
    query = public.order_by(posts.c.published_at.desc(), posts.c.id.desc())
    with db.connect() as conn:
        rows = conn.execute(query.offset((page - 1) * 10).limit(1 if home else 11)).all()
    if page > 1 and not rows:
        abort(404)
    return render_template("site.html", home=home, rows=rows[:10], more=len(rows)>10, page=page)


@app.get("/blog/<int:pid>")
def article(pid):
    with db.connect() as conn:
        row = conn.execute(public.where(posts.c.id == pid)).first()
    if not row:
        abort(404)
    return render_template("site.html", post=row)


@app.before_request
def authorize():
    if request.path.startswith("/api/"):
        token = os.getenv("KIJIROBO_TOKEN")
        if not token:
            return jsonify(error="Posting disabled"), 503
        auth = request.headers.get("Authorization", "")
        if not compare_digest(auth.encode(), f"Bearer {token}".encode()):
            return jsonify(error="Unauthorized"), 401


@app.get("/api/check")
def check():
    return jsonify(ok=True)


@app.post("/api/articles")
@app.post("/api/articles/<int:pid>/publish")
@app.patch("/api/articles/<int:pid>")
def write(pid=None):
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400)
    publishing = request.path.endswith("/publish")
    values = {}
    for key, limit in (("title", 300), ("category", 60), ("body", 1500000)):
        if key not in data:
            continue
        value = data[key]
        if not isinstance(value, str) or len(value) > limit or "\x00" in value:
            abort(400)
        value = value.strip()
        if key == "body":
            value = nh3.clean(value, url_schemes={"https", "http", "mailto"})
        if not value and key != "category":
            abort(400)
        values[key] = value or "ブログ"
    if not isinstance(data.get("published", False), bool):
        abort(400)
    now = datetime.now(JST).replace(tzinfo=None)
    with db.begin() as conn:
        if pid is None:
            if not {"title", "body"} <= values.keys():
                abort(400)
            values.setdefault("category", "ブログ")
            if data.get("published"):
                values["published_at"] = now
            pid = conn.execute(posts.insert().values(**values)).inserted_primary_key[0]
        else:
            target = posts.c.id == pid
            if publishing:
                values["published_at"] = sa.func.coalesce(posts.c.published_at, now)
            elif not values:
                abort(400)
            if not conn.execute(posts.update().where(target).values(**values)).rowcount:
                abort(404)
    base = os.getenv("SITE_URL", "").rstrip("/") or request.host_url.rstrip("/")
    return jsonify(id=pid, url=base + url_for("article", pid=pid))


@app.get("/contact", strict_slashes=False)
def contact():
    return redirect(app.config["CONTACT_URL"])
