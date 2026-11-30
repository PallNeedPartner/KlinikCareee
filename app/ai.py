import os
import logging
from flask import Blueprint, render_template, request, jsonify, current_app
from flask_login import current_user

ai_bp = Blueprint("ai", __name__)
log = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.5-flash"
FALLBACK_MODELS = ["gemini-3.5-flash-lite", "gemini-2.5-flash-lite"]
MAX_HISTORY = 10  # jumlah pesan terakhir yang dikirim sebagai konteks

SYSTEM_PROMPT = """
Kamu adalah KlinikCare AI, asisten virtual untuk aplikasi klinik KlinikCare.

Aturan:
- Jawab dalam bahasa Indonesia yang ramah, singkat, dan mudah dipahami.
- Berikan informasi kesehatan yang bersifat umum dan edukatif.
- Jangan memberikan diagnosis pasti atau meresepkan obat/dosis spesifik; sarankan konsultasi ke dokter.
- Jangan mengarang data pasien, jadwal dokter, harga, atau stok obat. Jika tidak tahu, arahkan pengguna ke menu Toko Obat, Portal Pasien, atau staf klinik.
- Untuk kondisi darurat (nyeri dada, sesak berat, pingsan, perdarahan hebat, dll), minta pengguna segera ke IGD atau menghubungi 119/112.
- Gunakan poin singkat bila perlu. Jangan terlalu panjang.
"""


def _build_contents(message, history):
    contents = []
    for h in (history or [])[-MAX_HISTORY:]:
        role = "model" if h.get("role") == "model" else "user"
        text = str(h.get("text", "")).strip()[:4000]
        if text:
            contents.append({"role": role, "parts": [{"text": text}]})
    contents.append({"role": "user", "parts": [{"text": message}]})
    return contents


def ask_gemini(message, history=None):
    # Import di dalam fungsi: aplikasi tetap bisa start walau paket/API key bermasalah.
    from google import genai
    from google.genai import types

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key.startswith("isi_"):
        raise ValueError("GEMINI_API_KEY belum diatur di file .env / Environment Variables.")

    client = genai.Client(api_key=api_key)
    contents = _build_contents(message, history)
    primary = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    models = [primary] + [m for m in FALLBACK_MODELS if m != primary]

    last_err = None
    for model in models:
        try:
            resp = client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
            )
            if resp.text:
                return resp.text
            last_err = RuntimeError(f"Respons kosong dari {model}")
        except Exception as e:  # coba model berikutnya
            log.exception("Gemini error (model=%s)", model)
            last_err = e
    raise last_err


@ai_bp.route("/")
def page():
    return render_template("ai/chat.html")


@ai_bp.route("/chat", methods=["POST"])
def chat():
    if not current_user.is_authenticated:
        return jsonify(error="Silakan login dulu untuk memakai AI Assistant."), 401

    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify(error="Pesan tidak boleh kosong."), 400
    if len(message) > 4000:
        return jsonify(error="Pesan terlalu panjang."), 400

    try:
        return jsonify(answer=ask_gemini(message, data.get("history")))
    except ValueError as e:
        return jsonify(error=str(e)), 500
    except Exception as e:
        # Detail error asli hanya ditampilkan saat debug (lokal); di production cukup pesan umum.
        msg = "AI sedang tidak tersedia. Coba lagi nanti."
        if current_app.debug:
            msg += f" [{type(e).__name__}: {str(e)[:300]}]"
        return jsonify(error=msg), 502