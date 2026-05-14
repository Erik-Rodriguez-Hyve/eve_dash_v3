from flask import Flask, render_template, request, jsonify
import requests
import sqlite3
import urllib3

urllib3.disable_warnings()

app = Flask(__name__)
DB_NAME = "notes.db"

# ------------------------------------------------------------------
# CONFIG
# ------------------------------------------------------------------
RACKS = [
    "TA.A1-EVE01","TA.A1-EVE02","TA.A1-EVE03","TA.A1-EVE04","TA.A1-EVE05",
    "TA.B2-EVE01","TA.B2-EVE03","TA.B2-EVE04","TA.B2-EVE05","TA.B2-EVE06",
    "TA.B2-EVE07","TA.B2-EVE08","TA.B2-EVE09","TA.B2-EVE10",
    "TA.B3-EVE01","TA.B3-EVE02","TA.B3-EVE03","TA.B3-EVE04","TA.B3-EVE05",
    "TA.B3-EVE06","TA.B3-EVE07","TA.B3-EVE08","TA.B3-EVE09","TA.B3-EVE10",
    "TA.B4-EVE01","TA.B4-EVE02","TA.B4-EVE04","TA.B4-EVE05","TA.B4-EVE06",
    "TA.B4-EVE07","TA.B4-EVE08","TA.B4-EVE10","TA.B4-EVE11","TA.B4-EVE12",
    "TA.B5-EVE02","TA.B5-EVE03","TA.B5-EVE04","TA.B5-EVE05","TA.B5-EVE06",
    "TA.B5-EVE07","TA.B5-EVE08","TA.B5-EVE09","TA.B5-EVE10","TA.B5-EVE11",
    "TA.B7-EVE12","TA.B8-EVE01"
]

API_BASE = "https://slt-dashboard-eve-fmt.hyvesolutions.org/api/"

# ------------------------------------------------------------------
# DATABASE
# ------------------------------------------------------------------
def get_db():
    return sqlite3.connect(DB_NAME, check_same_thread=False)

def init_db():
    with get_db() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            sn_tag TEXT PRIMARY KEY,
            needs_update INTEGER DEFAULT 0,
            notes TEXT DEFAULT ''
        )
        """)
init_db()

def get_note(sn):
    cur = get_db().cursor()
    cur.execute("SELECT needs_update, notes FROM notes WHERE sn_tag=?", (sn,))
    row = cur.fetchone()
    return row if row else (0, "")

def save_note(sn, needs, notes):
    with get_db() as conn:
        conn.execute("""
        INSERT INTO notes (sn_tag, needs_update, notes)
        VALUES (?, ?, ?)
        ON CONFLICT(sn_tag)
        DO UPDATE SET needs_update=excluded.needs_update,
                      notes=excluded.notes
        """, (sn, needs, notes))

# ------------------------------------------------------------------
# HELPERS
# ------------------------------------------------------------------
def fetch_rack(rack):
    try:
        r = requests.get(API_BASE + rack, verify=False, timeout=10)
        return r.json()
    except Exception:
        return []

def classify_status(item):
    if item["progress"] == "AC_OFF_SP" and item["finished"]:
        return "PASS"
    if item["finished"] and not item["ok"]:
        return "FAIL"
    if not item["finished"]:
        return "RUNNING"
    return "IDLE"

# ------------------------------------------------------------------
# ROUTES
# ------------------------------------------------------------------
@app.route("/")
def index():
    selected_racks = request.args.getlist("rack")
    search = request.args.get("search", "").lower()

    racks_to_load = selected_racks if selected_racks else RACKS

    servers = []
    totals = dict(running=0, passed=0, failed=0, idle=0)

    for rack in racks_to_load:
        for item in fetch_rack(rack):
            status = classify_status(item)
            needs, notes = get_note(item["sn_tag"])

            record = {
                "rack": rack,
                "sn": item["sn_tag"],
                "model": item["model"],
                "position": item["position"],
                "progress": item["progress"],
                "started": item["started"],
                "finished": item["finished"],
                "status": status,
                "url": item["url"],
                "needs_update": needs,
                "notes": notes
            }

            row_text = " ".join(map(lambda v: str(v or ""), record.values())).lower()
            if search and search not in row_text:
                continue

            servers.append(record)

            if status == "RUNNING":
                totals["running"] += 1
            elif status == "PASS":
                totals["passed"] += 1
            elif status == "FAIL":
                totals["failed"] += 1
            else:
                totals["idle"] += 1

    return render_template(
        "index.html",
        servers=servers,
        racks=RACKS,
        selected_racks=selected_racks,
        totals=totals,
        search=search
    )

# ------------------------------------------------------------------
# AJAX
# ------------------------------------------------------------------
@app.route("/update-te-flag", methods=["POST"])
def update_te_flag():
    data = request.json
    save_note(data["uut_sn"], int(data["needs"]), get_note(data["uut_sn"])[1])
    return "", 204

@app.route("/update-notes", methods=["POST"])
def update_notes():
    data = request.json
    save_note(data["uut_sn"], get_note(data["uut_sn"])[0], data["notes"])
    return "", 204

@app.route("/notepad")
def notepad():
    return render_template("notepad.html")

# ------------------------------------------------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8001, debug=True)