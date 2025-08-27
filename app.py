from __future__ import annotations
import os, json, random, textwrap
from datetime import datetime
from pathlib import Path

import requests
from flask import Flask, jsonify, request, render_template_string, abort
from flask_sqlalchemy import SQLAlchemy

BASE_DIR = Path(__file__).parent
DB_PATH = Path(os.getenv("DB_PATH", str(BASE_DIR / "waity.db")))
OSM_OVERPASS = "https://overpass-api.de/api/interpreter"
CITY_NAME = "Caen"

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{DB_PATH}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

class Bar(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    osm_id = db.Column(db.String, unique=True)
    name = db.Column(db.String, nullable=False)
    lat = db.Column(db.Float, nullable=False)
    lng = db.Column(db.Float, nullable=False)
    address = db.Column(db.String, default="")
    capacity_inside = db.Column(db.Integer, default=0)
    capacity_outside = db.Column(db.Integer, default=0)
    inside = db.Column(db.Integer, default=0)
    outside = db.Column(db.Integer, default=0)
    queue = db.Column(db.Integer, default=0)
    hours_json = db.Column(db.Text, default="{}")
    menu_items = db.relationship("MenuItem", backref="bar", cascade="all, delete-orphan")
    reservations = db.relationship("Reservation", backref="bar", cascade="all, delete-orphan")

    @property
    def hours(self):
        try:
            return json.loads(self.hours_json or "{}")
        except Exception:
            return {}

class MenuItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    bar_id = db.Column(db.Integer, db.ForeignKey("bar.id"), nullable=False)
    category = db.Column(db.String, default="")
    name = db.Column(db.String, nullable=False)
    price_eur = db.Column(db.Float, nullable=False)

class Reservation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    bar_id = db.Column(db.Integer, db.ForeignKey("bar.id"), nullable=False)
    name = db.Column(db.String, nullable=False)
    email = db.Column(db.String, nullable=False)
    size = db.Column(db.Integer, nullable=False)
    date = db.Column(db.String, nullable=False)
    time = db.Column(db.String, nullable=False)
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

def seed_demo():
    bars = Bar.query.all()
    for b in bars:
        if b.capacity_inside == 0: b.capacity_inside = random.choice([60,100,120])
        if b.capacity_outside == 0: b.capacity_outside = random.choice([20,40,60])
        if b.inside == 0: b.inside = random.randint(5, b.capacity_inside//2)
        if b.outside == 0: b.outside = random.randint(0, b.capacity_outside//2)
        if b.queue == 0: b.queue = random.randint(0, 10)
        if not b.menu_items:
            db.session.add_all([
                MenuItem(bar=b, category="Bière", name="Pinte blonde", price_eur=6.0),
                MenuItem(bar=b, category="Cocktail", name="Mojito", price_eur=8.5),
                MenuItem(bar=b, category="Tapas", name="Planche mixte", price_eur=12.0),
            ])
    db.session.commit()

def first_boot():
    db.create_all()
    if Bar.query.count() == 0:
        demo = [
            Bar(name="Les Arcades", lat=49.182, lng=-0.370, address="Caen"),
            Bar(name="Le 101", lat=49.184, lng=-0.355, address="Caen"),
        ]
        db.session.add_all(demo)
        db.session.commit()
    seed_demo()

HTML_PAGE = """
<!doctype html>
<html><head><meta charset="utf-8"><title>Waity</title></head>
<body><h1>Waity — Démo</h1>
<div id="bars"></div>
<script>
async function load(){
  let r=await fetch('/api/stats'); let data=await r.json();
  document.getElementById('bars').innerHTML = data.map(b=> `<div><b>${b.name}</b> — dedans: ${b.inside}, dehors: ${b.outside}, file: ${b.queue}</div>`).join('');
}
load();
</script>
</body></html>
"""

@app.route("/")
def index():
    return render_template_string(HTML_PAGE)

@app.route("/api/stats")
def stats():
    bars = Bar.query.all()
    return jsonify([{ "id":b.id,"name":b.name,"inside":b.inside,"outside":b.outside,"queue":b.queue } for b in bars])

if __name__ == "__main__":
    with app.app_context():
        first_boot()
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
