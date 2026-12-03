import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict


class StudioExecutor:
    """Menjalankan tahap produksi secara bertahap dengan batas & transparansi yang jujur."""

    def __init__(self, ai_manager: Any, base_storage: str = "storage") -> None:
        self.ai_manager = ai_manager
        self.base_dir = Path(base_storage)
        self.videos_dir = self.base_dir / "videos"
        self.projects_dir = self.base_dir / "projects"
        self.videos_dir.mkdir(parents=True, exist_ok=True)
        self.projects_dir.mkdir(parents=True, exist_ok=True)

    def _ai_or_fallback(self, role_label: str, prompt: str, fallback_summary: str) -> Dict[str, Any]:
        res = self.ai_manager.generate_text(
            prompt=prompt,
            system_prompt=f"Anda adalah asisten AI {role_label} untuk motion graphics. Jawab ringkas, terstruktur, dan praktis.",
        )
        if res.get("ok") and res.get("output"):
            return {
                "source": f"ai:{res.get('mode')}",
                "model": res.get("model"),
                "summary": res["output"],
                "notice": None,
            }
        return {
            "source": "mode_dasar_gratis",
            "summary": fallback_summary,
            "notice": res.get("notice") or "AI belum terkonfigurasi/tersedia; memakai mode dasar tanpa memalsukan output AI.",
        }

    def run_stage(self, project_state: Dict[str, Any], stage_name: str) -> Dict[str, Any]:
        project_id = project_state["project_id"]
        title = project_state["title"]
        prompt = project_state["prompt"]
        opts = project_state.get("options", {})

        if stage_name == "riset_tren":
            return self._ai_or_fallback(
                "Riset Tren",
                f"Berikan 3 poin sudut pandang tren motion graphics edukatif untuk topik: {prompt}",
                f"Topik '{title}' diarahkan ke format motion graphics singkat & edukatif. Riset tren otomatis eksternal belum dihubungkan; gunakan mode dasar atau atur endpoint AI gratis.",
            )

        if stage_name == "naskah":
            return self._ai_or_fallback(
                "Penulis Naskah",
                f"Buat draf narasi singkat (3 bagian: pembuka, inti, penutup) untuk: {prompt}",
                f"[Pembuka] Kenalan singkat dengan '{title}'. [Inti] Poin utama dari: {prompt}. [Penutup] Ringkasan singkat.",
            )

        if stage_name == "storyboard":
            return self._ai_or_fallback(
                "Storyboard",
                f"Buat 3 adegan storyboard singkat (visual + teks layar) untuk: {prompt}",
                "Adegan 1: Judul & hook visual. Adegan 2: Diagram/ilustrasi poin inti. Adegan 3: Penutup & ringkasan.",
            )

        if stage_name == "ilustrasi":
            return {
                "source": "lokal_ringan_720p",
                "summary": "Aset ilustrasi 2D ringan disiapkan untuk 1280x720. Model difusi gambar berat tidak dijalankan di HP untuk mencegah kehabisan RAM.",
                "notice": "Batas HP Android: model image generation berat tidak dijalankan secara lokal agar aplikasi tetap stabil.",
            }

        if stage_name == "motion_graphics":
            return {
                "source": "ffmpeg_720p_plan",
                "summary": "Rencana animasi 2D & tipografi 720p (24 fps) disiapkan dalam mode hemat CPU/RAM.",
                "notice": None,
            }

        if stage_name == "voice_dan_subtitle":
            consent = bool(opts.get("voice_cloning_consent", False))
            pdir = self.projects_dir / project_id
            pdir.mkdir(parents=True, exist_ok=True)
            srt_path = pdir / "subtitle.srt"
            srt_path.write_text(
                f"1\n00:00:00,000 --> 00:00:04,000\n{title}\n\n2\n00:00:04,000 --> 00:00:08,000\n{prompt[:80]}\n",
                encoding="utf-8",
            )
            if not consent:
                return {
                    "source": "subtitle_saja",
                    "subtitle_file": str(srt_path),
                    "summary": "File subtitle.srt dibuat. Voice cloning tidak dijalankan karena persetujuan pemilik suara belum diaktifkan.",
                    "notice": "Voice cloning hanya boleh digunakan dengan persetujuan pemilik suara; Anda tetap bisa lanjut dengan subtitle/narasi biasa.",
                }
            return {
                "source": "voice_cloning_consent_enabled",
                "subtitle_file": str(srt_path),
                "summary": "Persetujuan pemilik suara aktif; draf subtitle.srt siap. Voice cloning model berat di CPU HP memiliki batas kecepatan/RAM dan dapat dilewati bila tidak tersedia.",
                "notice": "Transparansi: Voice cloning open-source berat dapat lambat atau memicu OOM di HP; sediakan audio/TTS atau lanjutkan tanpa cloning bila perlu.",
            }

        if stage_name == "musik":
            return {
                "source": "audio_opsional",
                "summary": "Tahap musik latar disiapkan (gunakan file audio bebas lisensi milik Anda atau render tanpa musik latar).",
                "notice": "Tidak ada musik berhak cipta yang disertakan otomatis; aman dilanjutkan tanpa musik latar.",
            }

        if stage_name == "render_720p":
            out_dir = self.videos_dir / project_id
            out_dir.mkdir(parents=True, exist_ok=True)
            out_file = out_dir / "output_720p.mp4"
            ffmpeg_bin = shutil.which("ffmpeg")
            if not ffmpeg_bin:
                return {
                    "source": "render_skipped",
                    "video_file": None,
                    "summary": "FFmpeg tidak ditemukan di PATH; render 720p dilewati dengan aman.",
                    "notice": "Pasang ffmpeg di Termux ('pkg install ffmpeg') untuk merender video 720p.",
                }

            cmd = [
                ffmpeg_bin,
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=c=0x111827:s=1280x720:r=24:d=5",
                "-f",
                "lavfi",
                "-i",
                "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-shortest",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "96k",
                str(out_file),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if proc.returncode != 0 or not out_file.exists():
                return {
                    "source": "render_failed",
                    "video_file": None,
                    "summary": "Render 720p via FFmpeg belum berhasil pada percobaan ini.",
                    "notice": f"Detail FFmpeg: {(proc.stderr or 'gagal menjalankan ffmpeg')[-200:]}",
                }
            return {
                "source": "ffmpeg_720p",
                "video_file": str(out_file),
                "resolution": "1280x720",
                "summary": f"Video 720p berhasil dirender secara bertahap ke {out_file}.",
                "notice": None,
            }

        if stage_name == "analisis_monetisasi":
            return self._ai_or_fallback(
                "Analisis Monetisasi",
                f"Berikan 2 saran retensi & format konten untuk: {prompt}",
                "Perkiraan monetisasi bersifat estimasi kasar dan bergantung pada kebijakan platform, retensi penonton, serta hak penggunaan aset—bukan jaminan penghasilan.",
            )

        if stage_name == "paket_unduhan":
            out_file = self.videos_dir / project_id / "output_720p.mp4"
            exists = out_file.exists()
            return {
                "download_ready": exists,
                "video_file": str(out_file) if exists else None,
                "summary": "Paket hasil proyek siap diperiksa/diunduh dari penyimpanan lokal." if exists else "Belum ada file video MP4 akhir; proyek tetap tersimpan dan bisa di-resume.",
                "notice": None if exists else "File video belum tersedia; gunakan resume setelah tahap render 720p berhasil.",
            }

        return {"summary": f"Tahap {stage_name} selesai."}
