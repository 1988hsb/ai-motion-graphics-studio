import os
import time
from typing import Any, Dict, Optional
import requests


class AIProviderManager:
    """Mengelola penyedia AI (mode gratis bawaan & lokal) tanpa mengubah aplikasi utama."""

    def __init__(self) -> None:
        self.mode = os.getenv("AI_MODE", "free").strip().lower()
        self.default_provider = os.getenv("DEFAULT_PROVIDER", "free_endpoint").strip()
        self.free_base_url = os.getenv("FREE_API_BASE_URL", "").strip().rstrip("/")
        self.free_api_key = os.getenv("FREE_API_KEY", "").strip()
        self.free_model = os.getenv("FREE_MODEL_NAME", "").strip()
        self.local_base_url = os.getenv("LOCAL_ENDPOINT_URL", "http://127.0.0.1:8080/v1").strip().rstrip("/")
        self.local_model = os.getenv("LOCAL_MODEL_NAME", "").strip()

    def update_config(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Perbarui pengaturan mode, provider, model, atau API key secara runtime."""
        if "mode" in payload and payload["mode"] in ("free", "local"):
            self.mode = payload["mode"]
        if "provider" in payload and isinstance(payload["provider"], str):
            self.default_provider = payload["provider"].strip()
        if "free_base_url" in payload and isinstance(payload["free_base_url"], str):
            self.free_base_url = payload["free_base_url"].strip().rstrip("/")
        if "free_api_key" in payload and isinstance(payload["free_api_key"], str):
            self.free_api_key = payload["free_api_key"].strip()
        if "free_model" in payload and isinstance(payload["free_model"], str):
            self.free_model = payload["free_model"].strip()
        if "local_base_url" in payload and isinstance(payload["local_base_url"], str):
            self.local_base_url = payload["local_base_url"].strip().rstrip("/")
        if "local_model" in payload and isinstance(payload["local_model"], str):
            self.local_model = payload["local_model"].strip()
        return self.get_info()

    def get_info(self) -> Dict[str, Any]:
        """Kembalikan informasi pengaturan, batas penggunaan, dan biaya secara transparan."""
        is_local = self.mode == "local"
        return {
            "mode": self.mode,
            "default_provider": self.default_provider,
            "free_config": {
                "base_url_configured": bool(self.free_base_url),
                "api_key_configured": bool(self.free_api_key),
                "model": self.free_model or "(belum diatur)",
                "cost_info": "Gratis selama menggunakan tier/endpoint gratis; periksa kuota penyedia agar tidak terkena batas rate-limit.",
                "usage_limit_info": "Tergantung batas harian/menit penyedia gratis; jika habis, mode fallback/tanpa AI dapat dipakai.",
            },
            "local_config": {
                "base_url": self.local_base_url,
                "model": self.local_model or "(otomatis/belum diatur)",
                "cost_info": "Gratis secara layanan (tanpa biaya API); biaya listrik & beban RAM/CPU/baterai HP ditanggung perangkat.",
                "usage_limit_info": "Dibatasi RAM/CPU HP Android; jalankan 1 peran AI pada satu waktu agar tidak memicu OOM.",
            },
            "active_target": "local" if is_local else "free",
        }

    def check_availability(self) -> Dict[str, Any]:
        """Periksa ketersediaan endpoint aktif dengan timeout singkat agar aman di HP."""
        target = "local" if self.mode == "local" else "free"
        url = self.local_base_url if target == "local" else self.free_base_url
        start = time.time()

        if not url:
            return {
                "target": target,
                "available": False,
                "latency_ms": None,
                "reason": "URL endpoint belum dikonfigurasi. Aplikasi tetap dapat berjalan dalam mode dasar/tanpa panggilan AI eksternal.",
            }

        headers: Dict[str, str] = {}
        if target == "free" and self.free_api_key:
            headers["Authorization"] = f"Bearer {self.free_api_key}"

        models_url = f"{url}/models" if not url.endswith("/models") else url
        try:
            resp = requests.get(models_url, headers=headers, timeout=5)
            latency_ms = int((time.time() - start) * 1000)
            if 200 <= resp.status_code < 300:
                return {
                    "target": target,
                    "available": True,
                    "status_code": resp.status_code,
                    "latency_ms": latency_ms,
                    "reason": "Endpoint merespons normal.",
                }
            return {
                "target": target,
                "available": False,
                "status_code": resp.status_code,
                "latency_ms": latency_ms,
                "reason": f"Endpoint mengembalikan status HTTP {resp.status_code}. Periksa API key/kuota atau lanjutkan tanpa AI.",
            }
        except requests.RequestException as exc:
            latency_ms = int((time.time() - start) * 1000)
            return {
                "target": target,
                "available": False,
                "latency_ms": latency_ms,
                "reason": f"Tidak dapat terhubung ke endpoint ({exc}). Periksa koneksi atau jalankan dalam mode dasar/lokal.",
            }

    def generate_text(self, prompt: str, system_prompt: Optional[str] = None) -> Dict[str, Any]:
        """Kirim permintaan teks ke provider aktif; jika belum dikonfigurasi/gagal, beri status jujur tanpa memalsukan hasil."""
        target = "local" if self.mode == "local" else "free"
        url = self.local_base_url if target == "local" else self.free_base_url
        model = self.local_model if target == "local" else self.free_model

        if not url:
            return {
                "ok": False,
                "mode": target,
                "output": None,
                "notice": "Provider AI belum dikonfigurasi. Anda tetap bisa melanjutkan proyek dalam mode dasar/manual.",
            }

        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if target == "free" and self.free_api_key:
            headers["Authorization"] = f"Bearer {self.free_api_key}"

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: Dict[str, Any] = {
            "messages": messages,
            "max_tokens": 600,
            "temperature": 0.7,
        }
        if model:
            payload["model"] = model

        chat_url = f"{url}/chat/completions" if not url.endswith("/chat/completions") else url
        try:
            resp = requests.post(chat_url, json=payload, headers=headers, timeout=30)
            if resp.status_code >= 400:
                return {
                    "ok": False,
                    "mode": target,
                    "status_code": resp.status_code,
                    "output": None,
                    "notice": f"Permintaan AI gagal (HTTP {resp.status_code}). Kemungkinan batas penggunaan tercapai atau konfigurasi perlu dicek.",
                }
            data = resp.json()
            content = (
                data.get("choices", [{}])[0]
                .get("message", {})
                .get("content", "")
            )
            return {
                "ok": True,
                "mode": target,
                "model": model or data.get("model", "default"),
                "output": content,
            }
        except requests.RequestException as exc:
            return {
                "ok": False,
                "mode": target,
                "output": None,
                "notice": f"Gagal menghubungi provider AI: {exc}",
            }
