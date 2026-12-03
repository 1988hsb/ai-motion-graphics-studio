from flask import Flask, jsonify, render_template, request
from backend.services.ai_provider_manager import AIProviderManager
from backend.services.pipeline_manager import PipelineManager
from pathlib import Path
from flask import send_file
from backend.services.studio_executor import StudioExecutor

app = Flask(__name__, template_folder="../frontend/templates")
ai_manager = AIProviderManager()
pipeline_manager = PipelineManager(base_storage="storage")
studio_executor = StudioExecutor(ai_manager=ai_manager, base_storage="storage")
pipeline_manager.set_stage_handler(studio_executor.run_stage)

agents = [
    ("AI Director", "Koordinator seluruh tim", "🎯"),
    ("Trend Researcher", "Peneliti tren desain", "🔎"),
    ("Content Researcher", "Peneliti bahan konten", "📚"),
    ("Script Writer", "Penulis naskah", "✍️"),
    ("Storyboard Designer", "Perancang storyboard", "🎬"),
    ("Visual Designer", "Desainer visual", "🎨"),
    ("Motion Designer", "Animator Motion Graphics", "✨"),
    ("Typography Specialist", "Animator teks", "🔤"),
    ("Voice Assistant", "Pengisi suara", "🎙️"),
    ("Audio Specialist", "Spesialis audio", "🎧"),
    ("Video Editor", "Editor video", "🎞️"),
    ("Quality and Delivery", "Pemeriksa hasil akhir", "✅")
]

@app.route("/")
def home():
    return render_template("index.html", agents=agents)

@app.route("/api/agents")
def get_agents():
    return jsonify({
        "total": len(agents),
        "agents": [
            {"id": i + 1, "name": a[0], "role": a[1]}
            for i, a in enumerate(agents)
        ]
    })

@app.route("/api/command", methods=["POST"])
def command():
    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "").strip()

    if not prompt:
        return jsonify({"error": "Perintah masih kosong"}), 400

    return jsonify({
        "status": "received",
        "message": "Perintah diterima oleh pusat kendali.",
        "prompt": prompt,
        "next_step": "Integrasi mesin AI akan dibuat pada tahap berikutnya."
    })



@app.route("/api/ai/config", methods=["GET", "POST"])
def ai_config():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        return jsonify(ai_manager.update_config(data))
    return jsonify(ai_manager.get_info())


@app.route("/api/ai/status", methods=["GET"])
def ai_status():
    return jsonify({
        "config": ai_manager.get_info(),
        "availability": ai_manager.check_availability(),
    })



@app.route("/api/projects", methods=["GET", "POST"])
def api_projects():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        title = str(data.get("title", "")).strip()
        prompt = str(data.get("prompt", "")).strip()
        if not prompt:
            return jsonify({"error": "Prompt/topik proyek tidak boleh kosong."}), 400
        options = data.get("options") if isinstance(data.get("options"), dict) else {}
        project = pipeline_manager.create_project(title=title, prompt=prompt, options=options)
        return jsonify({"project": project, "queue": pipeline_manager.queue_snapshot()}), 201
    return jsonify({
        "projects": pipeline_manager.list_projects(),
        "queue": pipeline_manager.queue_snapshot(),
    })


@app.route("/api/projects/<project_id>", methods=["GET"])
def api_project_detail(project_id):
    project = pipeline_manager.load_project(project_id)
    if not project:
        return jsonify({"error": "Proyek tidak ditemukan."}), 404
    return jsonify({"project": project, "queue": pipeline_manager.queue_snapshot()})


@app.route("/api/projects/<project_id>/resume", methods=["POST"])
def api_project_resume(project_id):
    project = pipeline_manager.resume_project(project_id)
    if not project:
        return jsonify({"error": "Proyek tidak ditemukan."}), 404
    return jsonify({"project": project, "queue": pipeline_manager.queue_snapshot()})


@app.route("/api/cache/clear", methods=["POST"])
def api_cache_clear():
    result = pipeline_manager.clear_cache_safely()
    return jsonify(result)



@app.route("/api/projects/<project_id>/download", methods=["GET"])
def api_project_download(project_id):
    safe_id = Path(project_id).name
    video_path = Path("storage/videos") / safe_id / "output_720p.mp4"
    if not video_path.exists():
        return jsonify({
            "error": "File video 720p belum tersedia untuk proyek ini.",
            "hint": "Pastikan tahap render_720p sudah selesai atau gunakan /api/projects/<id>/resume.",
        }), 404
    return send_file(video_path.resolve(), as_attachment=True, download_name=f"{safe_id}_720p.mp4")

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)