import os
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
from google import genai
from google.genai import types

import db

# Memuat variabel dari file .env
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "arif_ai_secret_key_2026")

# Model Gemini Flash yang digunakan
GEMINI_MODEL = "gemini-3.5-flash-lite"

# Instruksi kepribadian dasar Arif AI
SYSTEM_INSTRUCTION = (
    "Kamu adalah Arif AI, asisten kecerdasan buatan yang cerdas, ramah, "
    "to-the-point, dan membantu. Jawablah menggunakan bahasa yang sesuai dengan "
    "pertanyaan pengguna (utamakan Bahasa Indonesia yang natural dan jelas). "
    "Gunakan format Markdown yang rapi saat menjelaskan poin-poin atau menulis kode."
)


def get_gemini_client():
    """Menginisialisasi client Gemini dengan validasi API Key."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "masukkan_api_key_gemini_kamu_di_sini":
        raise ValueError(
            "GEMINI_API_KEY belum diatur. Silakan isi API Key kamu di file .env."
        )
    return genai.Client(api_key=api_key)


def make_session_title(text, max_length=38):
    """Membuat judul sesi singkat dari pesan pertama pengguna."""
    clean_text = " ".join(text.strip().split())
    if len(clean_text) <= max_length:
        return clean_text
    return clean_text[:max_length].rstrip() + "..."


# Pastikan tabel SQLite selalu siap saat aplikasi dijalankan
db.init_db()


# --- Routes Halaman ---

@app.route("/")
def index():
    return render_template("index.html")


# --- Routes API Sesi & Percakapan ---

@app.route("/api/sessions", methods=["GET"])
def list_sessions():
    sessions = db.get_all_sessions()
    return jsonify({"sessions": sessions})


@app.route("/api/sessions", methods=["POST"])
def new_session():
    session_id = db.create_session("Obrolan Baru")
    session = db.get_session_by_id(session_id)
    return jsonify({"session": session}), 201


@app.route("/api/sessions/<int:session_id>/messages", methods=["GET"])
def session_messages(session_id):
    session = db.get_session_by_id(session_id)
    if not session:
        return jsonify({"error": "Sesi tidak ditemukan."}), 404

    messages = db.get_messages_by_session(session_id)
    return jsonify({
        "session": session,
        "messages": messages
    })


@app.route("/api/sessions/<int:session_id>", methods=["DELETE"])
def remove_session(session_id):
    session = db.get_session_by_id(session_id)
    if not session:
        return jsonify({"error": "Sesi tidak ditemukan."}), 404

    db.delete_session(session_id)
    return jsonify({"message": "Sesi berhasil dihapus."})


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    user_message = (data.get("message") or "").strip()
    session_id = data.get("session_id")

    if not user_message:
        return jsonify({"error": "Pesan tidak boleh kosong."}), 400

    # Buat sesi baru jika belum ada atau ID sesi tidak valid
    session = db.get_session_by_id(session_id) if session_id else None
    if not session:
        title = make_session_title(user_message)
        session_id = db.create_session(title)
        session = db.get_session_by_id(session_id)
    elif session["title"] == "Obrolan Baru":
        # Perbarui judul otomatis saat pesan pertama dikirim di sesi baru
        new_title = make_session_title(user_message)
        db.update_session_title(session_id, new_title)
        session["title"] = new_title

    # 1. Simpan pesan pengguna ke SQLite
    db.add_message(session_id, "user", user_message)

    # 2. Ambil seluruh riwayat sesi agar Gemini ingat konteks obrolan
    history = db.get_messages_by_session(session_id)
    contents = [
        types.Content(
            role=msg["role"],
            parts=[types.Part.from_text(text=msg["content"])]
        )
        for msg in history
    ]

    # 3. Kirim ke Gemini Flash
    try:
        client = get_gemini_client()
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.7,
            ),
        )
        ai_reply = response.text or "Maaf, tidak ada respons yang dihasilkan."
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400
    except Exception as e:
        return jsonify({"error": f"Gagal terhubung ke Gemini API: {str(e)}"}), 500

    # 4. Simpan balasan Gemini ke SQLite
    db.add_message(session_id, "model", ai_reply)

    return jsonify({
        "session_id": session_id,
        "session_title": session["title"],
        "reply": ai_reply
    })


if __name__ == "__main__":
    app.run(debug=True, port=5000)