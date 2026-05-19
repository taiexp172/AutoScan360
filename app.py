import math
import os
import secrets
import statistics
from base64 import urlsafe_b64encode
from hashlib import sha256
from html import escape
from urllib.parse import urlencode

import requests
from cryptography.fernet import Fernet, InvalidToken
from flask import Flask, jsonify, redirect, render_template, request, session, url_for


app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-only-change-me-before-deploying")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true",
)

MELI_SEARCH_URL = "https://api.mercadolibre.com/sites/MLA/search"
MELI_AUTH_URL = "https://auth.mercadolibre.com.ar/authorization"
MELI_TOKEN_URL = "https://api.mercadolibre.com/oauth/token"
MELI_ME_URL = "https://api.mercadolibre.com/users/me"
AUTOS_CATEGORY_ID = "MLA1744"
DEFAULT_TIMEOUT = 12
MAX_PAGES = 4
PAGE_SIZE = 50


def normalize_text(value):
    return " ".join(str(value or "").strip().lower().replace("-", " ").split())


def normalize_brand(marca):
    value = marca.strip()
    aliases = {
        "mercedes benz": "mercedes-benz",
        "citroen": "citroën",
    }
    return aliases.get(normalize_text(value), value)


def oauth_config():
    return {
        "client_id": os.getenv("MERCADOLIBRE_CLIENT_ID", "").strip(),
        "client_secret": os.getenv("MERCADOLIBRE_CLIENT_SECRET", "").strip(),
        "redirect_uri": os.getenv("MERCADOLIBRE_REDIRECT_URI", "").strip(),
    }


def user_oauth_enabled():
    return os.getenv("ENABLE_USER_OAUTH", "false").lower() == "true"


def oauth_is_configured():
    if not user_oauth_enabled():
        return False
    config = oauth_config()
    return all(config.values())


def server_token_configured():
    return bool(
        os.getenv("MERCADOLIBRE_REFRESH_TOKEN", "").strip()
        and os.getenv("MERCADOLIBRE_CLIENT_ID", "").strip()
        and os.getenv("MERCADOLIBRE_CLIENT_SECRET", "").strip()
    ) or bool(os.getenv("MERCADOLIBRE_ACCESS_TOKEN", "").strip())


def refresh_server_access_token():
    refresh_token = os.getenv("MERCADOLIBRE_REFRESH_TOKEN", "").strip()
    config = oauth_config()
    if not refresh_token or not config["client_id"] or not config["client_secret"]:
        return None

    response = requests.post(
        MELI_TOKEN_URL,
        data={
            "grant_type": "refresh_token",
            "client_id": config["client_id"],
            "client_secret": config["client_secret"],
            "refresh_token": refresh_token,
        },
        timeout=DEFAULT_TIMEOUT,
    )
    response.raise_for_status()
    return response.json().get("access_token")


def server_access_token():
    try:
        refreshed_token = refresh_server_access_token()
    except requests.RequestException:
        refreshed_token = None
    return refreshed_token or os.getenv("MERCADOLIBRE_ACCESS_TOKEN", "").strip() or None


def callback_url():
    configured_redirect = oauth_config()["redirect_uri"]
    if configured_redirect:
        return configured_redirect
    return url_for("auth_callback", _external=True)


def token_cipher():
    key = urlsafe_b64encode(sha256(app.secret_key.encode("utf-8")).digest())
    return Fernet(key)


def save_meli_token(access_token):
    session["meli_token"] = token_cipher().encrypt(access_token.encode("utf-8")).decode("utf-8")


def current_meli_token():
    encrypted_token = session.get("meli_token")
    if not encrypted_token:
        return None
    try:
        return token_cipher().decrypt(encrypted_token.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        session.pop("meli_token", None)
        session.pop("meli_user", None)
        return None


def current_user_name():
    user = session.get("meli_user") or {}
    return user.get("nickname") or user.get("first_name") or user.get("id")


def fetch_current_user(access_token):
    response = requests.get(
        MELI_ME_URL,
        headers=meli_headers(access_token),
        timeout=DEFAULT_TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    return {
        "id": payload.get("id"),
        "nickname": payload.get("nickname"),
        "first_name": payload.get("first_name"),
    }


def attribute_value(item, possible_ids):
    possible_ids = {value.upper() for value in possible_ids}
    for attribute in item.get("attributes", []):
        if str(attribute.get("id", "")).upper() in possible_ids:
            return attribute.get("value_name") or attribute.get("value_id")
    return None


def item_year(item):
    value = attribute_value(
        item,
        {
            "VEHICLE_YEAR",
            "YEAR",
            "MODEL_YEAR",
            "FABRICATION_YEAR",
        },
    )
    if value is None:
        return None

    digits = "".join(ch for ch in str(value) if ch.isdigit())
    return digits[:4] if len(digits) >= 4 else None


def item_matches(item, marca, modelo, year):
    title = normalize_text(item.get("title"))
    brand = normalize_text(attribute_value(item, {"BRAND", "VEHICLE_BRAND"}))
    model = normalize_text(attribute_value(item, {"MODEL", "VEHICLE_MODEL"}))

    marca_text = normalize_text(marca)
    modelo_words = normalize_text(modelo).split()

    brand_matches = marca_text in title or marca_text in brand
    model_matches = all(word in title for word in modelo_words) or all(
        word in model for word in modelo_words
    )

    found_year = item_year(item)
    year_matches = found_year == str(year) or str(year) in title

    return brand_matches and model_matches and year_matches


def convert_price_to_ars(item, cotizacion_dolar):
    price = item.get("price")
    if price is None:
        return None

    try:
        price = float(price)
    except (TypeError, ValueError):
        return None

    currency_id = str(item.get("currency_id") or "ARS").upper()
    if currency_id == "USD":
        return price * cotizacion_dolar
    return price


def meli_headers(access_token=None):
    headers = {"Accept": "application/json"}
    token = access_token or os.getenv("MERCADOLIBRE_ACCESS_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def search_mercado_libre(marca, modelo, year, cotizacion_dolar, access_token=None):
    query = f"{marca} {modelo} {year}"
    rows = []

    for page in range(MAX_PAGES):
        params = {
            "category": AUTOS_CATEGORY_ID,
            "q": query,
            "limit": PAGE_SIZE,
            "offset": page * PAGE_SIZE,
        }

        try:
            response = requests.get(
                MELI_SEARCH_URL,
                params=params,
                headers=meli_headers(access_token),
                timeout=DEFAULT_TIMEOUT,
            )
            if response.status_code == 403:
                return None, {
                    "error": (
                        "MercadoLibre API respondió 403 Forbidden. "
                        "Probá cargando un access token válido o exportando "
                        "MERCADOLIBRE_ACCESS_TOKEN antes de iniciar la app."
                    )
                }
            response.raise_for_status()
        except requests.RequestException as exc:
            return None, {"error": f"No se pudo consultar MercadoLibre API: {exc}"}

        payload = response.json()
        results = payload.get("results", [])
        if not results:
            break

        for item in results:
            if not item_matches(item, marca, modelo, year):
                continue

            price_ars = convert_price_to_ars(item, cotizacion_dolar)
            if price_ars is None:
                continue

            rows.append(
                {
                    "precio": price_ars,
                    "precio_original": item.get("price"),
                    "moneda_original": item.get("currency_id") or "ARS",
                    "titulo": item.get("title") or "Sin título",
                    "url": item.get("permalink"),
                    "ubicacion": ", ".join(
                        part
                        for part in [
                            item.get("address", {}).get("city_name"),
                            item.get("address", {}).get("state_name"),
                        ]
                        if part
                    )
                    or "No disponible",
                }
            )

        paging = payload.get("paging", {})
        total = int(paging.get("total") or 0)
        if (page + 1) * PAGE_SIZE >= total:
            break

    if not rows:
        return None, {"error": "No se encontraron autos que coincidan."}

    prices = [row["precio"] for row in rows]
    mean = statistics.fmean(prices)
    std = statistics.stdev(prices) if len(prices) > 1 else 0

    stats = {
        "Número de Autos Encontrados": len(rows),
        "Precio Promedio": mean,
        "Precio Mínimo": min(prices),
        "Precio Máximo": max(prices),
        "Precio Mediano": statistics.median(prices),
        "Desviación Estándar Relativa (%)": (std / mean * 100) if mean else 0,
    }

    rows.sort(key=lambda row: row["precio"])
    return rows, stats


@app.template_filter("currency")
def currency(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return value
    return f"$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


@app.route("/")
def home():
    is_oauth_enabled = user_oauth_enabled()
    return render_template(
        "index.html",
        user_oauth_enabled=is_oauth_enabled,
        auth_configured=oauth_is_configured(),
        server_token_configured=server_token_configured(),
        is_connected=is_oauth_enabled and bool(current_meli_token()),
        user_name=current_user_name(),
    )


@app.route("/auth/start")
def auth_start():
    config = oauth_config()
    if not user_oauth_enabled():
        return redirect(url_for("home"))
    if not oauth_is_configured():
        return (
            "Faltan MERCADOLIBRE_CLIENT_ID, MERCADOLIBRE_CLIENT_SECRET o "
            "MERCADOLIBRE_REDIRECT_URI.",
            500,
        )

    state = secrets.token_urlsafe(24)
    session["oauth_state"] = state
    params = {
        "response_type": "code",
        "client_id": config["client_id"],
        "redirect_uri": callback_url(),
        "state": state,
    }
    return redirect(f"{MELI_AUTH_URL}?{urlencode(params)}")


@app.route("/auth/callback")
def auth_callback():
    if not user_oauth_enabled():
        return redirect(url_for("home"))

    if request.args.get("error"):
        return redirect(url_for("home"))

    expected_state = session.pop("oauth_state", None)
    if not expected_state or expected_state != request.args.get("state"):
        return "Estado OAuth inválido. Volvé a intentar la conexión.", 400

    code = request.args.get("code")
    if not code:
        return "MercadoLibre no devolvió un código de autorización.", 400

    config = oauth_config()
    try:
        response = requests.post(
            MELI_TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "client_id": config["client_id"],
                "client_secret": config["client_secret"],
                "code": code,
                "redirect_uri": callback_url(),
            },
            timeout=DEFAULT_TIMEOUT,
        )
        response.raise_for_status()
        token_payload = response.json()
        access_token = token_payload["access_token"]
        save_meli_token(access_token)
        session["meli_user"] = fetch_current_user(access_token)
    except requests.RequestException as exc:
        return f"No se pudo conectar con MercadoLibre: {escape(str(exc))}", 502
    except KeyError:
        return "MercadoLibre no devolvió un access token válido.", 502

    return redirect(url_for("home"))


@app.route("/auth/logout")
def auth_logout():
    session.pop("meli_token", None)
    session.pop("meli_user", None)
    return redirect(url_for("home"))


@app.route("/api/search", methods=["POST"])
def search():
    try:
        marca = normalize_brand(request.form["marca"])
        modelo = request.form["modelo"].strip()
        year = request.form["anio"].strip()
        cotizacion_dolar = float(request.form["cotizacion_dolar"].strip())
        if user_oauth_enabled():
            access_token = current_meli_token() or os.getenv("MERCADOLIBRE_ACCESS_TOKEN")
        else:
            access_token = server_access_token()

        if not year.isdigit() or len(year) != 4:
            return jsonify({"error": "Ingresá un año válido de 4 dígitos."}), 400
        if cotizacion_dolar <= 0:
            return jsonify({"error": "La cotización del dólar debe ser mayor a cero."}), 400
        if not access_token:
            return jsonify(
                {
                    "error": (
                        "La API de MercadoLibre no está configurada. "
                        "Agregá MERCADOLIBRE_CLIENT_ID, MERCADOLIBRE_CLIENT_SECRET "
                        "y MERCADOLIBRE_REFRESH_TOKEN en las variables de entorno."
                    )
                }
            ), 500

        rows, stats = search_mercado_libre(
            marca,
            modelo,
            year,
            cotizacion_dolar,
            access_token=access_token,
        )
        if rows is None:
            return jsonify(stats), 404

        return jsonify({"stats": stats, "rows": rows})
    except KeyError as exc:
        return jsonify({"error": f"Falta el campo requerido: {escape(str(exc))}"}), 400
    except ValueError:
        return jsonify({"error": "La cotización del dólar debe ser numérica."}), 400
    except Exception as exc:
        return jsonify({"error": f"Error inesperado: {exc}"}), 500


@app.route("/api/calculate_percentage", methods=["POST"])
def calculate_percentage():
    try:
        percentage = float(request.form["percentage"])
        value = float(request.form["value"])
        stat_type = request.form["stat_type"]

        if percentage <= 0 or not math.isfinite(percentage):
            return jsonify({"error": "Ingresá un porcentaje válido."}), 400

        return jsonify(
            {
                "result": value * (percentage / 100),
                "percentage": percentage,
                "stat_type": stat_type,
            }
        )
    except Exception as exc:
        return jsonify({"error": f"Error: {exc}"}), 400


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5001)
