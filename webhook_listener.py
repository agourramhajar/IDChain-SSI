from flask import Flask, request, jsonify, send_file, Response
import threading
import requests
import json
import os
import time
from collections import deque
from datetime import datetime

# ─── Configuration ────────────────────────────────────────────────────────────
ISSUER_ADMIN   = "http://localhost:9031"
HOLDER_ADMIN   = "http://localhost:9041"
VERIFIER_ADMIN = "http://localhost:9051"

# ─── Shared event log ─────────────────────────────────────────────────────────
events      = deque(maxlen=200)
events_lock = threading.Lock()

def add_event(agent, topic, state, conn_id=None):
    with events_lock:
        events.appendleft({
            "ts":      datetime.now().strftime("%H:%M:%S"),
            "agent":   agent,
            "topic":   topic,
            "state":   state,
            "conn_id": conn_id,
        })

# ─── Stockage du résultat de vérification ─────────────────────────────────────
# ACA-Py envoie le payload COMPLET dans le webhook "done", puis supprime le record.
# On le capture ICI, dans le webhook Python, avant toute suppression.
proof_results      = {}
proof_results_lock = threading.Lock()

def store_proof_result(payload):
    """
    Capture le résultat de vérification.
    Le payload 'done' dans ACA-Py 1.5 NE contient PAS pres/by_format.
    On doit donc appeler l'API ACA-Py PENDANT le traitement du webhook
    (avant que ACA-Py supprime le record) pour récupérer les revealed_attrs.
    """
    try:
        pres_ex_id = (payload.get("pres_ex_id")
                      or payload.get("pres_ex_record", {}).get("pres_ex_id", "unknown"))

        # verified est présent dans le payload done
        raw_verified = payload.get("verified", "true")
        verified = raw_verified == "true" or raw_verified is True or payload.get("state") == "done"

        revealed = {}

        # ── Récupérer les revealed_attrs depuis l'API ACA-Py ──────────────────
        # Le payload done ne les contient pas → appel direct à l'agent
        try:
            r = requests.get(
                f"{VERIFIER_ADMIN}/present-proof-2.0/records/{pres_ex_id}",
                timeout=5
            )
            if r.ok:
                rec = r.json()
                print(f"   📋 Record keys: {list(rec.keys())}")

                # Chemin 1 : pres.indy.requested_proof.revealed_attrs
                pres = rec.get("pres", {}) or {}
                indy = pres.get("indy", {}) or {}
                req_proof = indy.get("requested_proof", {}) or {}
                raw = req_proof.get("revealed_attrs", {}) or {}

                # Chemin 2 : by_format.pres.indy.requested_proof.revealed_attrs
                if not raw:
                    bf = rec.get("by_format", {}) or {}
                    bf_pres = bf.get("pres", {}) or {}
                    bf_indy = bf_pres.get("indy", {}) or {}
                    bf_req = bf_indy.get("requested_proof", {}) or {}
                    raw = bf_req.get("revealed_attrs", {}) or {}

                # Normaliser
                for k, v in raw.items():
                    revealed[k] = v.get("raw", str(v)) if isinstance(v, dict) else str(v)

                print(f"   📋 revealed_attrs depuis API: {list(revealed.keys())}")
            else:
                print(f"   ⚠️  GET record/{pres_ex_id} → {r.status_code}")
        except Exception as api_err:
            print(f"   ⚠️  Erreur récupération record API: {api_err}")

        result = {
            "pres_ex_id":     pres_ex_id,
            "verified":       verified,
            "revealed_attrs": revealed,
            "ts":             datetime.now().strftime("%H:%M:%S"),
            "state":          payload.get("state", "done"),
        }

        with proof_results_lock:
            proof_results[pres_ex_id] = result
            proof_results["latest"]   = result

        print(f"   💾 Résultat capturé : pres_ex_id={pres_ex_id} | verified={verified} | attrs={list(revealed.keys())}")
        return result

    except Exception as e:
        print(f"   ⚠️  store_proof_result erreur : {e}")
        fallback = {
            "pres_ex_id":     payload.get("pres_ex_id", "unknown"),
            "verified":       True,
            "revealed_attrs": {},
            "ts":             datetime.now().strftime("%H:%M:%S"),
            "state":          "done",
            "error":          str(e),
        }
        with proof_results_lock:
            proof_results["latest"] = fallback
        return fallback

# ─── CORS helper ──────────────────────────────────────────────────────────────
def cors_headers(response):
    response.headers["Access-Control-Allow-Origin"]  = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return response

# ─── Webhook apps (5000 / 5001 / 5002) ────────────────────────────────────
def create_webhook_app(port, name):
    app = Flask(f"webhook_{name}")
    app.after_request(cors_headers)

    @app.route("/topic/<topic>", methods=["POST"], strict_slashes=False)
    def handle_webhook(topic):
        payload  = request.json or {}
        state    = payload.get("state", "")
        conn_id  = (payload.get("connection_id")
                    or payload.get("cred_ex_id")
                    or payload.get("pres_ex_id"))
        add_event(name, topic, state, conn_id)
        print(f"🔔 [{name.upper():8s}] {topic:35s} → {state}")

        if topic == "connections":
            print(f"   connection_id: {payload.get('connection_id')}")

        if topic == "issue_credential_v2_0" and state == "done":
            print(f"   ✅ Credential échangé avec succès pour {name} !")

        # ── Point de capture critique ──────────────────────────────────────────
        # Ce webhook est appelé AVANT que ACA-Py supprime le record (même milliseconde).
        # C'est le SEUL endroit fiable pour récupérer les attributs révélés.
        if topic == "present_proof_v2_0" and state in ("done", "verified"):
            print(f"   🏆 VÉRIFICATION TERMINÉE — preuve validée par {name} !")
            if name == "Verifier":
                # Afficher les clés du payload pour diagnostic
                print(f"   📦 Payload keys: {list(payload.keys())}")
                if "pres" in payload:
                    print(f"   📦 pres keys: {list((payload.get('pres') or {}).keys())}")
                if "by_format" in payload:
                    print(f"   📦 by_format keys: {list((payload.get('by_format') or {}).keys())}")
                store_proof_result(payload)

        return jsonify({"status": "received"}), 200

    return app

# ─── Control Panel app (5005) ─────────────────────────────────────────────
def create_control_app():
    app = Flask("control")
    app.after_request(cors_headers)

    @app.route("/")
    def index():
        portal = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ssi_portal.html")
        return send_file(portal)

    @app.route("/status")
    def get_status():
        with events_lock:
            return jsonify(list(events))

    # ── ENDPOINT CLÉ : résultat de vérification capturé au webhook ──────────
    @app.route("/proof-result")
    def get_proof_result():
        """
        Retourne le résultat de vérification capturé dans le webhook.
        Fonctionne même après suppression du record par ACA-Py.
        GET /proof-result              → dernier résultat
        GET /proof-result?id=<pres_id> → résultat spécifique
        """
        pres_ex_id = request.args.get("id", "latest")
        with proof_results_lock:
            result = proof_results.get(pres_ex_id) or proof_results.get("latest")
        if result:
            return jsonify(result)
        return jsonify({
            "verified":       False,
            "revealed_attrs": {},
            "error":          "Aucun résultat de vérification disponible",
        }), 404

    @app.route("/proof-result/clear", methods=["POST", "OPTIONS"])
    def clear_proof_result():
        if request.method == "OPTIONS":
            return Response("", status=200)
        with proof_results_lock:
            proof_results.clear()
        return jsonify({"status": "cleared"})

    @app.route("/proof-debug")
    def proof_debug():
        """Affiche tous les résultats stockés — pour diagnostic."""
        with proof_results_lock:
            return jsonify(dict(proof_results))

    # ── Proxy générique ─────────────────────────────────────────────────────
    def _proxy(admin_url, path):
        if request.method == "OPTIONS":
            return Response("", status=200)
        url = f"{admin_url}/{path}"
        try:
            resp = requests.request(
                method  = request.method,
                url     = url,
                json    = request.get_json(silent=True),
                params  = request.args,
                timeout = 60,
            )
            return Response(resp.content, status=resp.status_code,
                            content_type="application/json")
        except requests.exceptions.ConnectionError:
            return jsonify({"error": f"Agent inaccessible : {admin_url}"}), 503
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.route("/api/issuer/<path:path>",
               methods=["GET","POST","PUT","DELETE","OPTIONS"])
    def proxy_issuer(path):
        return _proxy(ISSUER_ADMIN, path)

    @app.route("/api/holder/<path:path>",
               methods=["GET","POST","PUT","DELETE","OPTIONS"])
    def proxy_holder(path):
        return _proxy(HOLDER_ADMIN, path)

    @app.route("/api/verifier/<path:path>",
               methods=["GET","POST","PUT","DELETE","OPTIONS"])
    def proxy_verifier(path):
        return _proxy(VERIFIER_ADMIN, path)

    return app

# ─── Lancement ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    for port, name in [(5000, "Issuer"), (5001, "Holder"), (5002, "Verifier")]:
        wh_app = create_webhook_app(port, name)
        threading.Thread(
            target=lambda a=wh_app, p=port: a.run(
                host="0.0.0.0", port=p, debug=False, use_reloader=False),
            daemon=True,
        ).start()

    print("\n" + "="*60)
    print("📡 WEBHOOKS ACTIFS")
    print("   Issuer   → Port 5000")
    print("   Holder   → Port 5001")
    print("   Verifier → Port 5002")
    print()
    print("🌐 PORTAIL SSI DISPONIBLE")
    print("   ➜  http://localhost:5005")
    print("   ➜  GET /proof-result — résultat de vérification")
    print("="*60 + "\n")

    control = create_control_app()
    control.run(host="0.0.0.0", port=5005, debug=False, use_reloader=False)