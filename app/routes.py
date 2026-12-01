import logging
import re
import time

from flask import Blueprint, current_app, jsonify, request

from . import db
from .status import FINAL_STATUSES, InvalidTransition, validate_transition

bp = Blueprint("api", __name__)
log = logging.getLogger("courier.api")

PHONE_RE = re.compile(r"^\+?7\d{10}$")
TRANSPORTS = {"foot", "bike", "car"}


def error(message: str, code: int = 400):
    return jsonify({"error": message}), code


# ---------- Мониторинг ----------

@bp.get("/health")
def health():
    db_ok = db.ping()
    body = {
        "status": "ok" if db_ok else "degraded",
        "database": "up" if db_ok else "down",
        "version": current_app.config["APP_VERSION"],
        "uptime_sec": int(time.time() - current_app.config["STARTED_AT"]),
    }
    if not db_ok:
        log.error("Health check: деректер қоры қолжетімсіз")
    return jsonify(body), (200 if db_ok else 503)


@bp.get("/metrics")
def metrics():
    """Prometheus форматындағы қарапайым метрикалар."""
    rows = db.query("SELECT status, COUNT(*) AS cnt FROM orders GROUP BY status")
    couriers = db.query("SELECT COUNT(*) AS cnt FROM couriers WHERE is_active = 1", one=True)
    lines = [
        "# HELP courier_orders_total Мәртебе бойынша тапсырыстар саны",
        "# TYPE courier_orders_total gauge",
    ]
    for r in rows:
        lines.append(f'courier_orders_total{{status="{r["status"]}"}} {r["cnt"]}')
    lines += [
        "# HELP courier_active_couriers Белсенді курьерлер саны",
        "# TYPE courier_active_couriers gauge",
        f"courier_active_couriers {couriers['cnt']}",
    ]
    return "\n".join(lines) + "\n", 200, {"Content-Type": "text/plain; version=0.0.4"}


# ---------- Курьерлер ----------

@bp.get("/api/couriers")
def list_couriers():
    return jsonify(db.query("SELECT * FROM couriers ORDER BY id"))


@bp.post("/api/couriers")
def create_courier():
    data = request.get_json(silent=True) or {}
    name = (data.get("full_name") or "").strip()
    phone = (data.get("phone") or "").strip()
    transport = data.get("transport", "bike")
    if not name:
        return error("full_name міндетті")
    if not PHONE_RE.match(phone):
        return error("phone пішімі: +7XXXXXXXXXX")
    if transport not in TRANSPORTS:
        return error(f"transport мәндері: {sorted(TRANSPORTS)}")
    if db.query("SELECT id FROM couriers WHERE phone = ?", (phone,), one=True):
        return error("Бұл телефон нөмірі тіркелген", 409)
    new_id = db.execute(
        "INSERT INTO couriers (full_name, phone, transport) VALUES (?, ?, ?)",
        (name, phone, transport), returning=True,
    )
    db.commit()
    log.info("Жаңа курьер тіркелді id=%s", new_id)
    return jsonify(db.query("SELECT * FROM couriers WHERE id = ?", (new_id,), one=True)), 201


# ---------- Тапсырыстар ----------

def _get_order(order_id: int):
    return db.query("SELECT * FROM orders WHERE id = ?", (order_id,), one=True)


def _add_history(order_id, old, new, comment=None):
    db.execute(
        "INSERT INTO status_history (order_id, old_status, new_status, comment) "
        "VALUES (?, ?, ?, ?)",
        (order_id, old, new, comment),
    )


@bp.get("/api/orders")
def list_orders():
    status = request.args.get("status")
    if status:
        rows = db.query("SELECT * FROM orders WHERE status = ? ORDER BY id", (status,))
    else:
        rows = db.query("SELECT * FROM orders ORDER BY id")
    return jsonify(rows)


@bp.post("/api/orders")
def create_order():
    data = request.get_json(silent=True) or {}
    required = ["customer_name", "customer_phone", "pickup_address", "delivery_address"]
    missing = [f for f in required if not str(data.get(f, "")).strip()]
    if missing:
        return error(f"Міндетті өрістер жоқ: {', '.join(missing)}")
    if not PHONE_RE.match(data["customer_phone"]):
        return error("customer_phone пішімі: +7XXXXXXXXXX")
    try:
        weight = float(data.get("weight_kg", 1))
    except (TypeError, ValueError):
        return error("weight_kg сан болуы керек")
    if not 0 < weight <= 50:
        return error("weight_kg 0-ден 50 кг-ға дейін")
    new_id = db.execute(
        "INSERT INTO orders (customer_name, customer_phone, pickup_address, "
        "delivery_address, weight_kg) VALUES (?, ?, ?, ?, ?)",
        (data["customer_name"], data["customer_phone"], data["pickup_address"],
         data["delivery_address"], weight),
        returning=True,
    )
    _add_history(new_id, None, "created", "Тапсырыс тіркелді")
    db.commit()
    log.info("Жаңа тапсырыс id=%s", new_id)
    return jsonify(_get_order(new_id)), 201


@bp.get("/api/orders/<int:order_id>")
def get_order(order_id):
    order = _get_order(order_id)
    if not order:
        return error("Тапсырыс табылмады", 404)
    return jsonify(order)


@bp.post("/api/orders/<int:order_id>/assign")
def assign_courier(order_id):
    order = _get_order(order_id)
    if not order:
        return error("Тапсырыс табылмады", 404)
    courier_id = (request.get_json(silent=True) or {}).get("courier_id")
    courier = db.query("SELECT * FROM couriers WHERE id = ?", (courier_id,), one=True)
    if not courier or not courier["is_active"]:
        return error("Белсенді курьер табылмады", 404)
    active = db.query(
        "SELECT COUNT(*) AS cnt FROM orders WHERE courier_id = ? "
        "AND status IN ('assigned', 'picked_up', 'in_transit')",
        (courier_id,), one=True,
    )
    if active["cnt"] >= 3:
        return error("Курьерде 3 белсенді тапсырыс бар (шектеу)", 409)
    try:
        validate_transition(order["status"], "assigned")
    except InvalidTransition as exc:
        return error(str(exc), 409)
    db.execute(
        "UPDATE orders SET courier_id = ?, status = 'assigned', "
        "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (courier_id, order_id),
    )
    _add_history(order_id, order["status"], "assigned", f"Курьер #{courier_id}")
    db.commit()
    log.info("Тапсырыс %s курьерге %s тағайындалды", order_id, courier_id)
    return jsonify(_get_order(order_id))


@bp.patch("/api/orders/<int:order_id>/status")
def change_status(order_id):
    order = _get_order(order_id)
    if not order:
        return error("Тапсырыс табылмады", 404)
    data = request.get_json(silent=True) or {}
    new_status = data.get("status", "")
    if new_status == "assigned":
        return error("Тағайындау үшін /assign эндпоинтін қолданыңыз")
    try:
        validate_transition(order["status"], new_status)
    except InvalidTransition as exc:
        log.warning("Қате өту: order=%s %s", order_id, exc)
        return error(str(exc), 409)
    db.execute(
        "UPDATE orders SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (new_status, order_id),
    )
    _add_history(order_id, order["status"], new_status, data.get("comment"))
    db.commit()
    log.info("Тапсырыс %s: %s -> %s", order_id, order["status"], new_status)
    return jsonify(_get_order(order_id))


@bp.get("/api/orders/<int:order_id>/history")
def order_history(order_id):
    if not _get_order(order_id):
        return error("Тапсырыс табылмады", 404)
    return jsonify(db.query(
        "SELECT old_status, new_status, comment, changed_at FROM status_history "
        "WHERE order_id = ? ORDER BY id", (order_id,)))


@bp.get("/api/stats")
def stats():
    rows = db.query("SELECT status, COUNT(*) AS cnt FROM orders GROUP BY status")
    by_status = {r["status"]: r["cnt"] for r in rows}
    total = sum(by_status.values())
    done = by_status.get("delivered", 0)
    finished = sum(by_status.get(s, 0) for s in FINAL_STATUSES)
    return jsonify({
        "total_orders": total,
        "by_status": by_status,
        "delivered_rate": round(done / finished, 2) if finished else None,
    })
