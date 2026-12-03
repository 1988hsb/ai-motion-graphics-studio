import json
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


STAGES: List[str] = [
    "riset_tren",
    "naskah",
    "storyboard",
    "ilustrasi",
    "motion_graphics",
    "voice_dan_subtitle",
    "musik",
    "render_720p",
    "analisis_monetisasi",
    "paket_unduhan",
]


class PipelineManager:
    """Antrean kerja, progres tahap, resume, dan pembersihan cache aman."""

    def __init__(self, base_storage: str = "storage") -> None:
        self.base_dir = Path(base_storage)
        self.projects_dir = self.base_dir / "projects"
        self.cache_dir = self.base_dir / "cache"
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        self._lock = threading.Lock()
        self._queue: List[str] = []
        self._worker_thread: Optional[threading.Thread] = None
        self._stage_handler: Optional[Callable[[Dict[str, Any], str], Dict[str, Any]]] = None

    def set_stage_handler(self, handler: Callable[[Dict[str, Any], str], Dict[str, Any]]) -> None:
        self._stage_handler = handler

    def _project_path(self, project_id: str) -> Path:
        return self.projects_dir / project_id

    def _progress_file(self, project_id: str) -> Path:
        return self._project_path(project_id) / "progress.json"

    def load_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        pf = self._progress_file(project_id)
        if not pf.exists():
            return None
        return json.loads(pf.read_text(encoding="utf-8"))

    def save_project(self, state: Dict[str, Any]) -> Dict[str, Any]:
        pdir = self._project_path(state["project_id"])
        pdir.mkdir(parents=True, exist_ok=True)
        state["updated_at"] = int(time.time())
        self._progress_file(state["project_id"]).write_text(
            json.dumps(state, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return state

    def list_projects(self) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        for pdir in sorted(self.projects_dir.iterdir(), key=lambda p: p.name):
            if pdir.is_dir():
                st = self.load_project(pdir.name)
                if st:
                    items.append(st)
        return items

    def create_project(self, title: str, prompt: str, options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        project_id = f"proj_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        opts = options or {}
        state: Dict[str, Any] = {
            "project_id": project_id,
            "title": title.strip() or "Proyek Motion Graphics",
            "prompt": prompt.strip(),
            "status": "queued",
            "resolution": "1280x720",
            "options": {
                "voice_cloning_consent": bool(opts.get("voice_cloning_consent", False)),
                "skip_heavy_features": bool(opts.get("skip_heavy_features", True)),
            },
            "stages": {
                name: {"status": "pending", "result": None, "notice": None}
                for name in STAGES
            },
            "created_at": int(time.time()),
            "updated_at": int(time.time()),
        }
        self.save_project(state)
        self.enqueue(project_id)
        return state

    def enqueue(self, project_id: str) -> None:
        with self._lock:
            if project_id not in self._queue:
                self._queue.append(project_id)
            if self._worker_thread is None or not self._worker_thread.is_alive():
                self._worker_thread = threading.Thread(target=self._run_queue, daemon=True)
                self._worker_thread.start()

    def resume_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        state = self.load_project(project_id)
        if not state:
            return None
        for name in STAGES:
            if state["stages"][name]["status"] in ("failed", "running"):
                state["stages"][name]["status"] = "pending"
        state["status"] = "queued"
        self.save_project(state)
        self.enqueue(project_id)
        return state

    def _run_queue(self) -> None:
        while True:
            with self._lock:
                if not self._queue:
                    self._worker_thread = None
                    return
                project_id = self._queue.pop(0)

            state = self.load_project(project_id)
            if not state:
                continue

            state["status"] = "running"
            self.save_project(state)

            all_done = True
            for stage_name in STAGES:
                stage_info = state["stages"][stage_name]
                if stage_info["status"] == "completed":
                    continue

                stage_info["status"] = "running"
                self.save_project(state)

                try:
                    if self._stage_handler:
                        out = self._stage_handler(state, stage_name)
                    else:
                        out = {"summary": f"Tahap {stage_name} siap diproses."}
                    stage_info["status"] = "completed"
                    stage_info["result"] = out
                    stage_info["notice"] = out.get("notice") if isinstance(out, dict) else None
                except Exception as exc:
                    stage_info["status"] = "failed"
                    stage_info["notice"] = f"Gagal pada tahap {stage_name}: {exc}"
                    state["status"] = "paused_on_error"
                    all_done = False
                    self.save_project(state)
                    break

                self.save_project(state)
                time.sleep(0.1)

            if all_done:
                state["status"] = "completed"
                self.save_project(state)

    def clear_cache_safely(self) -> Dict[str, Any]:
        removed_bytes = 0
        removed_items = 0
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        for item in self.cache_dir.iterdir():
            try:
                if item.is_file() or item.is_symlink():
                    removed_bytes += item.stat().st_size
                    item.unlink()
                    removed_items += 1
                elif item.is_dir():
                    for sub in item.rglob("*"):
                        if sub.is_file():
                            removed_bytes += sub.stat().st_size
                    shutil.rmtree(item)
                    removed_items += 1
            except OSError:
                continue
        return {
            "status": "cleaned",
            "removed_items": removed_items,
            "freed_bytes": removed_bytes,
            "cache_dir": str(self.cache_dir),
        }

    def queue_snapshot(self) -> Dict[str, Any]:
        with self._lock:
            pending_ids = list(self._queue)
            worker_active = bool(self._worker_thread and self._worker_thread.is_alive())
        return {
            "worker_active": worker_active,
            "pending_count": len(pending_ids),
            "pending_projects": pending_ids,
        }
