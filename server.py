"""
Servidor web y API para Dermadoc.pe (Flask + WSGI para cPanel / desarrollo local).
Sirve el frontend estático, las imágenes en assets/ y expone endpoints REST
para subir nuevos productos con fotos y gestionar campañas/promociones.
"""

import hashlib
import json
import secrets
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from flask import Flask, jsonify, redirect, request, send_from_directory

from config.settings import ASSETS_DIR, BASE_DIR, DATA_DIR
from core.logger import setup_logger

logger = setup_logger("Backend.AdminAPI")

PRODUCTS_FILE = DATA_DIR / "dermashop_products.json"
CAMPAIGNS_FILE = DATA_DIR / "campaigns.json"
AUTH_FILE = DATA_DIR / "admin_auth.json"
TOKENS_FILE = DATA_DIR / "admin_tokens.json"
UPLOAD_DIR = ASSETS_DIR / "images" / "uploads"

PASSWORD_EXPIRY_DAYS = 90  # 3 meses
TOKEN_TTL_SECONDS = 12 * 3600  # 12 horas

app = Flask(__name__, static_folder=None)


def _hash_password(password: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


def ensure_auth_file():
    if not AUTH_FILE.exists():
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        salt = secrets.token_hex(16)
        # Contraseña inicial por defecto: dermadoc2026
        default_auth = {
            "salt": salt,
            "password_hash": _hash_password("dermadoc2026", salt),
            "updated_at": datetime.now().isoformat(),
            "expires_at": (datetime.now() + timedelta(days=PASSWORD_EXPIRY_DAYS)).isoformat(),
        }
        with open(AUTH_FILE, "w", encoding="utf-8") as f:
            json.dump(default_auth, f, indent=2)


def ensure_campaigns_file():
    if not CAMPAIGNS_FILE.exists():
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        default_campaigns = {
            "banner_text": "✨ Envío GRATIS por compras mayores a S/. 199 | Hasta 25% OFF en marcas seleccionadas",
            "active_discounts": [],
        }
        with open(CAMPAIGNS_FILE, "w", encoding="utf-8") as f:
            json.dump(default_campaigns, f, indent=2, ensure_ascii=False)


def _load_tokens() -> dict:
    if not TOKENS_FILE.exists():
        return {}
    try:
        with open(TOKENS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_tokens(tokens: dict):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(TOKENS_FILE, "w", encoding="utf-8") as f:
        json.dump(tokens, f, indent=2)


def is_password_expired(auth_data: dict) -> bool:
    expires_at = datetime.fromisoformat(auth_data["expires_at"])
    return datetime.now() >= expires_at


def verify_token() -> bool:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return False
    token = auth_header.replace("Bearer ", "").strip()
    tokens = _load_tokens()
    now = time.time()
    expiry = tokens.get(token)
    if not expiry or now > expiry:
        if token in tokens:
            tokens.pop(token, None)
            _save_tokens(tokens)
        return False
    return True


@app.route("/")
def index():
    return redirect("/frontend/index.html", code=302)


@app.route("/api/campaigns", methods=["GET"])
def get_campaigns():
    ensure_campaigns_file()
    with open(CAMPAIGNS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    return jsonify(data)


@app.route("/api/admin/status", methods=["GET"])
def admin_status():
    if not verify_token():
        return jsonify({"authenticated": False}), 401
    ensure_auth_file()
    with open(AUTH_FILE, "r", encoding="utf-8") as f:
        auth_data = json.load(f)
    expires_at = datetime.fromisoformat(auth_data["expires_at"])
    days_left = max(0, (expires_at - datetime.now()).days)
    return jsonify({
        "authenticated": True,
        "expired": is_password_expired(auth_data),
        "days_left": days_left,
        "expires_at": auth_data["expires_at"],
    })


@app.route("/api/admin/login", methods=["POST"])
def admin_login():
    try:
        body = request.get_json(force=True, silent=True) or {}
        password = body.get("password", "")
        ensure_auth_file()
        with open(AUTH_FILE, "r", encoding="utf-8") as f:
            auth_data = json.load(f)

        if _hash_password(password, auth_data["salt"]) != auth_data["password_hash"]:
            return jsonify({"error": "Contraseña incorrecta"}), 401

        token = secrets.token_urlsafe(32)
        now = time.time()
        tokens = {k: v for k, v in _load_tokens().items() if v > now}
        tokens[token] = now + TOKEN_TTL_SECONDS
        _save_tokens(tokens)

        expires_at = datetime.fromisoformat(auth_data["expires_at"])
        days_left = max(0, (expires_at - datetime.now()).days)

        return jsonify({
            "token": token,
            "expired": is_password_expired(auth_data),
            "days_left": days_left,
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/admin/change-password", methods=["POST"])
def admin_change_password():
    if not verify_token():
        return jsonify({"error": "No autorizado"}), 401
    try:
        body = request.get_json(force=True, silent=True) or {}
        current_pw = body.get("current_password", "")
        new_pw = body.get("new_password", "").strip()

        if len(new_pw) < 6:
            return jsonify({"error": "La nueva contraseña debe tener al menos 6 caracteres"}), 400

        ensure_auth_file()
        with open(AUTH_FILE, "r", encoding="utf-8") as f:
            auth_data = json.load(f)

        if _hash_password(current_pw, auth_data["salt"]) != auth_data["password_hash"]:
            return jsonify({"error": "La contraseña actual es incorrecta"}), 401

        new_salt = secrets.token_hex(16)
        new_expires = datetime.now() + timedelta(days=PASSWORD_EXPIRY_DAYS)
        updated_auth = {
            "salt": new_salt,
            "password_hash": _hash_password(new_pw, new_salt),
            "updated_at": datetime.now().isoformat(),
            "expires_at": new_expires.isoformat(),
        }
        with open(AUTH_FILE, "w", encoding="utf-8") as f:
            json.dump(updated_auth, f, indent=2)

        logger.info("Contraseña de administrador renovada por 90 días.")
        return jsonify({
            "status": "ok",
            "days_left": PASSWORD_EXPIRY_DAYS,
            "expires_at": new_expires.isoformat(),
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/products", methods=["POST"])
def create_product():
    if not verify_token():
        return jsonify({"error": "Sesión expirada o no autorizada. Inicia sesión nuevamente."}), 401
    try:
        title = str(request.form.get("title", "")).strip()
        vendor = str(request.form.get("vendor", "Dermadoc")).strip()
        price = float(request.form.get("price", 0))
        stock = max(0, int(float(request.form.get("stock", 0) or 0)))
        description = str(request.form.get("description", "")).strip()

        if not title or price <= 0:
            return jsonify({"error": "Título y precio mayor a 0 son obligatorios"}), 400

        image_url = ""
        uploaded_file = next(iter(request.files.values()), None)
        if uploaded_file and uploaded_file.filename:
            UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            ext = Path(uploaded_file.filename).suffix.lower() or ".jpg"
            safe_name = f"prod_{int(time.time())}_{uuid.uuid4().hex[:6]}{ext}"
            dest_path = UPLOAD_DIR / safe_name
            uploaded_file.save(dest_path)
            image_url = f"/assets/images/uploads/{safe_name}"

        handle = title.lower().replace(" ", "-")[:60]
        new_product = {
            "id": int(time.time() * 1000),
            "title": title,
            "handle": handle,
            "vendor": vendor,
            "price": int(price * 100),
            "price_formatted": price,
            "stock": stock,
            "description": f"<p>{description}</p>",
            "available": stock > 0,
            "images": [image_url] if image_url else [],
        }

        with open(PRODUCTS_FILE, "r", encoding="utf-8") as f:
            products = json.load(f)

        products.insert(0, new_product)

        with open(PRODUCTS_FILE, "w", encoding="utf-8") as f:
            json.dump(products, f, indent=2, ensure_ascii=False)

        logger.info(f"Nuevo producto agregado: {title} (S/. {price})")
        return jsonify({"status": "ok", "product": new_product}), 201
    except Exception as e:
        logger.error(f"Error creando producto: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/campaigns", methods=["POST"])
def save_campaigns():
    if not verify_token():
        return jsonify({"error": "Sesión expirada o no autorizada. Inicia sesión nuevamente."}), 401
    try:
        body = request.get_json(force=True, silent=True) or {}
        ensure_campaigns_file()

        with open(CAMPAIGNS_FILE, "w", encoding="utf-8") as f:
            json.dump(body, f, indent=2, ensure_ascii=False)

        logger.info("Campaña y promociones actualizadas.")
        return jsonify({"status": "ok", "campaigns": body})
    except Exception as e:
        logger.error(f"Error guardando campaña: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/products/delete", methods=["POST"])
def delete_products():
    if not verify_token():
        return jsonify({"error": "Sesión expirada o no autorizada. Inicia sesión nuevamente."}), 401
    try:
        body = request.get_json(force=True, silent=True) or {}
        ids_to_delete = set(body.get("ids", []))

        if not ids_to_delete:
            return jsonify({"error": "No se enviaron IDs para eliminar"}), 400

        with open(PRODUCTS_FILE, "r", encoding="utf-8") as f:
            products = json.load(f)

        before_count = len(products)
        products = [p for p in products if p.get("id") not in ids_to_delete]
        deleted_count = before_count - len(products)

        with open(PRODUCTS_FILE, "w", encoding="utf-8") as f:
            json.dump(products, f, indent=2, ensure_ascii=False)

        logger.info(f"Eliminados {deleted_count} productos del catálogo.")
        return jsonify({"status": "ok", "deleted": deleted_count, "remaining": len(products)})
    except Exception as e:
        logger.error(f"Error eliminando productos: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/products/update", methods=["POST"])
def update_product():
    if not verify_token():
        return jsonify({"error": "Sesión expirada o no autorizada. Inicia sesión nuevamente."}), 401
    try:
        body = request.get_json(force=True, silent=True) or {}
        prod_id = body.get("id")
        if prod_id is None:
            return jsonify({"error": "ID de producto requerido"}), 400

        with open(PRODUCTS_FILE, "r", encoding="utf-8") as f:
            products = json.load(f)

        updated_product = None
        for p in products:
            if str(p.get("id")) == str(prod_id):
                if "title" in body and str(body["title"]).strip():
                    p["title"] = str(body["title"]).strip()
                if "vendor" in body:
                    p["vendor"] = str(body["vendor"]).strip()
                if "description" in body:
                    desc_text = str(body["description"]).strip()
                    p["description"] = f"<p>{desc_text}</p>" if desc_text and not desc_text.startswith("<") else desc_text
                if "price" in body and body["price"] != "":
                    price_val = max(0.0, float(body["price"]))
                    p["price_formatted"] = round(price_val, 2)
                    p["price"] = int(round(price_val * 100))
                if "stock" in body and body["stock"] != "" and body["stock"] is not None:
                    stock_val = max(0, int(float(body["stock"])))
                    p["stock"] = stock_val
                    p["available"] = stock_val > 0
                updated_product = p
                break

        if not updated_product:
            return jsonify({"error": "Producto no encontrado"}), 404

        with open(PRODUCTS_FILE, "w", encoding="utf-8") as f:
            json.dump(products, f, indent=2, ensure_ascii=False)

        logger.info(f"Producto actualizado: {updated_product.get('title')} (stock={updated_product.get('stock')})")
        return jsonify({"status": "ok", "product": updated_product})
    except Exception as e:
        logger.error(f"Error actualizando producto: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/products/checkout", methods=["POST"])
def checkout_products():
    try:
        body = request.get_json(force=True, silent=True) or {}
        items = body.get("items", [])
        if not items:
            return jsonify({"status": "ok", "updated": []})

        qty_by_id = {}
        for item in items:
            pid = str(item.get("id", ""))
            qty = max(0, int(item.get("qty", 0) or 0))
            if pid and qty > 0:
                qty_by_id[pid] = qty_by_id.get(pid, 0) + qty

        if not qty_by_id:
            return jsonify({"status": "ok", "updated": []})

        with open(PRODUCTS_FILE, "r", encoding="utf-8") as f:
            products = json.load(f)

        updated = []
        low_stock = []
        changed = False

        for p in products:
            pid = str(p.get("id", ""))
            if pid in qty_by_id and p.get("stock") is not None:
                current_stock = max(0, int(p["stock"]))
                new_stock = max(0, current_stock - qty_by_id[pid])
                p["stock"] = new_stock
                p["available"] = new_stock > 0
                changed = True
                info = {"id": p.get("id"), "title": p.get("title"), "stock": new_stock}
                updated.append(info)
                if new_stock <= 2:
                    low_stock.append(info)

        if changed:
            with open(PRODUCTS_FILE, "w", encoding="utf-8") as f:
                json.dump(products, f, indent=2, ensure_ascii=False)
            logger.info(f"Stock actualizado tras venta: {updated}")

        return jsonify({"status": "ok", "updated": updated, "low_stock": low_stock})
    except Exception as e:
        logger.error(f"Error descontando stock en checkout: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/<path:filepath>", methods=["GET"])
def serve_static(filepath):
    return send_from_directory(BASE_DIR, filepath)


def run_server(port: int = 8000):
    ensure_campaigns_file()
    ensure_auth_file()
    logger.info(f"Servidor Dermadoc activo en http://localhost:{port}/frontend/index.html")
    logger.info(f"Panel Admin disponible en http://localhost:{port}/frontend/admin.html")
    app.run(host="0.0.0.0", port=port, threaded=True)


if __name__ == "__main__":
    run_server()

