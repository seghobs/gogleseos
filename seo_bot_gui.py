"""
SEO Bot Pro — Modern Dark Mode GUI
Tüm özellikler: çoklu keyword, zamanlayıcı, proxy test, istatistik, log dosyası, geçmiş.
"""

import customtkinter as ctk
import threading
import queue
import os
import sys
import time
import json
import platform
import subprocess
import tkinter as tk
from datetime import datetime

# ─── Tema ────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

ACCENT = "#6C63FF"
ACCENT_HOVER = "#5A52D5"
SUCCESS = "#4CAF50"
WARNING = "#FF9800"
ERROR = "#F44336"
BG_DARK = "#1A1A2E"
BG_CARD = "#16213E"
BG_INPUT = "#0F3460"
TEXT_PRIMARY = "#E8E8E8"
TEXT_SECONDARY = "#A0A0B0"

BASE_DIR = os.path.dirname(__file__)
SETTINGS_FILE = os.path.join(BASE_DIR, "seo_settings.json")
PROXY_FILE = os.path.join(BASE_DIR, "proxies.txt")
HISTORY_FILE = os.path.join(BASE_DIR, "history.json")
LOGS_DIR = os.path.join(BASE_DIR, "logs")


def _open_file(path: str):
    """Dosyayı işletim sisteminin varsayılan uygulamasıyla aç (cross-platform)."""
    try:
        if platform.system() == "Windows":
            os.startfile(path)
        elif platform.system() == "Darwin":  # macOS
            subprocess.Popen(["open", path])
        else:  # Linux
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


class LogRedirector:
    """stdout/stderr'i queue'ya ve log dosyasına yönlendirir."""
    def __init__(self, log_queue: queue.Queue, log_file, tag: str = "info"):
        self.queue = log_queue
        self.tag = tag
        self.log_file = log_file

    def write(self, msg):
        if msg.strip():
            self.queue.put((self.tag, msg.rstrip()))
            if self.log_file:
                try:
                    ts = time.strftime("%H:%M:%S")
                    self.log_file.write(f"[{ts}] {msg.rstrip()}\n")
                    self.log_file.flush()
                except Exception:
                    pass

    def flush(self):
        pass


class SEOBotGUI(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("⚡ SEO Bot Pro")
        self.geometry("960x780")
        self.minsize(860, 650)
        self.configure(fg_color=BG_DARK)

        # State
        self.is_running = False
        self.bot_thread = None
        self.stop_event = threading.Event()
        self.log_queue = queue.Queue()
        self.total_rounds = 0
        self.completed_rounds = 0
        self.log_file = None

        # İstatistikler
        self.stats = {"total": 0, "success": 0, "fail": 0, "ranks": []}

        # Zamanlayıcı
        self.scheduler_after_id = None

        # Kayıtlı ayarları yükle
        self.saved = self._load_settings()

        # Log dizini oluştur
        os.makedirs(LOGS_DIR, exist_ok=True)

        self._build_ui()
        self._poll_log_queue()

        # Pencere kapatma handler
        self.protocol("WM_DELETE_WINDOW", self._on_closing)

    # ═══════════════════════════════════════════════════════
    #  UI OLUŞTUR
    # ═══════════════════════════════════════════════════════

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)  # Log alanı

        # ── HEADER ──
        header = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=0, height=60)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            header, text="⚡ SEO Bot Pro",
            font=ctk.CTkFont(size=22, weight="bold"), text_color=ACCENT
        ).grid(row=0, column=0, padx=20, pady=15)

        ctk.CTkLabel(
            header, text="Google CTR & Sıralama Botu",
            font=ctk.CTkFont(size=13), text_color=TEXT_SECONDARY
        ).grid(row=0, column=1, padx=10, pady=15, sticky="w")

        self.status_label = ctk.CTkLabel(
            header, text="● Hazır", font=ctk.CTkFont(size=13),
            text_color=SUCCESS
        )
        self.status_label.grid(row=0, column=2, padx=20, pady=15)

        # ── AYARLAR PANELİ ──
        settings_frame = ctk.CTkFrame(self, fg_color="transparent")
        settings_frame.grid(row=1, column=0, sticky="ew", padx=15, pady=(10, 5))
        settings_frame.grid_columnconfigure((0, 1, 2), weight=1)

        # Sol: Hedef Ayarları
        target_card = self._card(settings_frame, "🎯 Hedef Ayarları")
        target_card.grid(row=0, column=0, padx=(0, 5), pady=0, sticky="nsew")

        # Çoklu keyword — multi-line textbox
        kw_frame = ctk.CTkFrame(target_card, fg_color="transparent")
        kw_frame.grid(row=1, column=0, sticky="ew", padx=12, pady=(2, 2))
        kw_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(kw_frame, text="Anahtar Kelimeler (her satır bir keyword)",
                      font=ctk.CTkFont(size=11), text_color=TEXT_SECONDARY
                      ).grid(row=0, column=0, sticky="w")

        self.keyword_text = ctk.CTkTextbox(
            kw_frame, height=60, fg_color=BG_INPUT, text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=12), corner_radius=6, border_width=1,
            border_color="#1A4080", wrap="word"
        )
        self.keyword_text.grid(row=1, column=0, sticky="ew", pady=(2, 0))
        saved_kw = self.saved.get("keywords", self.saved.get("keyword", ""))
        if isinstance(saved_kw, list):
            saved_kw = "\n".join(saved_kw)
        if saved_kw:
            self.keyword_text.insert("0.0", saved_kw)

        self.domain_entry = self._labeled_entry(target_card, "Hedef Domain", "örn: python.org", row=2)
        self.domain_entry.insert(0, self.saved.get("domain", ""))

        count_frame = ctk.CTkFrame(target_card, fg_color="transparent")
        count_frame.grid(row=3, column=0, sticky="ew", padx=12, pady=(5, 10))
        count_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(count_frame, text="Tekrar Sayısı", font=ctk.CTkFont(size=12),
                      text_color=TEXT_SECONDARY).grid(row=0, column=0, sticky="w")

        self.count_slider = ctk.CTkSlider(
            count_frame, from_=1, to=50, number_of_steps=49,
            fg_color=BG_INPUT, progress_color=ACCENT, button_color=ACCENT,
            button_hover_color=ACCENT_HOVER, command=self._on_count_slider
        )
        self.count_slider.set(self.saved.get("count", 1))
        self.count_slider.grid(row=0, column=1, padx=(10, 5), sticky="ew")

        self.count_label = ctk.CTkLabel(count_frame, text=str(int(self.count_slider.get())),
                                         font=ctk.CTkFont(size=14, weight="bold"),
                                         text_color=ACCENT, width=30)
        self.count_label.grid(row=0, column=2)

        # Orta: API & Proxy
        api_card = self._card(settings_frame, "🔑 API & Proxy")
        api_card.grid(row=0, column=1, padx=5, pady=0, sticky="nsew")

        self.api_entry = self._labeled_entry(api_card, "2captcha API Key", "API key girin...", row=1, show="●")
        saved_key = self.saved.get("api_key", "") or os.environ.get("TWOCAPTCHA_API_KEY", "")
        self.api_entry.insert(0, saved_key)

        proxy_frame = ctk.CTkFrame(api_card, fg_color="transparent")
        proxy_frame.grid(row=2, column=0, sticky="ew", padx=12, pady=(5, 5))
        proxy_frame.grid_columnconfigure(0, weight=1)

        self.proxy_status = ctk.CTkLabel(
            proxy_frame, text=self._proxy_status_text(),
            font=ctk.CTkFont(size=12), text_color=TEXT_SECONDARY
        )
        self.proxy_status.grid(row=0, column=0, sticky="w")

        btn_frame = ctk.CTkFrame(api_card, fg_color="transparent")
        btn_frame.grid(row=3, column=0, sticky="ew", padx=12, pady=(0, 10))

        ctk.CTkButton(
            btn_frame, text="📂 Proxy Aç", width=85, height=28,
            fg_color=BG_INPUT, hover_color=ACCENT_HOVER,
            font=ctk.CTkFont(size=11), command=self._open_proxy_file
        ).pack(side="left", padx=(0, 4))

        ctk.CTkButton(
            btn_frame, text="🔄 Yenile", width=70, height=28,
            fg_color=BG_INPUT, hover_color=ACCENT_HOVER,
            font=ctk.CTkFont(size=11), command=self._refresh_proxy
        ).pack(side="left", padx=(0, 4))

        ctk.CTkButton(
            btn_frame, text="🧪 Test", width=70, height=28,
            fg_color=BG_INPUT, hover_color=ACCENT_HOVER,
            font=ctk.CTkFont(size=11), command=self._test_proxies
        ).pack(side="left")

        # Sağ: Gelişmiş Ayarlar
        adv_card = self._card(settings_frame, "⚙️ Gelişmiş")
        adv_card.grid(row=0, column=2, padx=(5, 0), pady=0, sticky="nsew")

        self.pages_entry = self._labeled_entry(adv_card, "Max Google Sayfa", "5", row=1)
        self.pages_entry.insert(0, str(self.saved.get("max_pages", 5)))

        self.stay_min_entry = self._labeled_entry(adv_card, "Min Kalma (sn)", "30", row=2)
        self.stay_min_entry.insert(0, str(self.saved.get("stay_min", 30)))

        self.stay_max_entry = self._labeled_entry(adv_card, "Max Kalma (sn)", "90", row=3)
        self.stay_max_entry.insert(0, str(self.saved.get("stay_max", 90)))

        # Zamanlayıcı slider
        sched_frame = ctk.CTkFrame(adv_card, fg_color="transparent")
        sched_frame.grid(row=4, column=0, sticky="ew", padx=12, pady=(5, 10))
        sched_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(sched_frame, text="Tekrar Aralığı (dk)", font=ctk.CTkFont(size=11),
                      text_color=TEXT_SECONDARY).grid(row=0, column=0, sticky="w")

        self.sched_slider = ctk.CTkSlider(
            sched_frame, from_=0, to=240, number_of_steps=48,
            fg_color=BG_INPUT, progress_color=WARNING, button_color=WARNING,
            button_hover_color="#E68900", command=self._on_sched_slider
        )
        self.sched_slider.set(self.saved.get("schedule_min", 0))
        self.sched_slider.grid(row=0, column=1, padx=(10, 5), sticky="ew")

        sched_val = int(self.sched_slider.get())
        self.sched_label = ctk.CTkLabel(
            sched_frame, text="Kapalı" if sched_val == 0 else f"{sched_val}dk",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=WARNING, width=45
        )
        self.sched_label.grid(row=0, column=2)

        # ── İSTATİSTİK PANELİ ──
        stats_frame = ctk.CTkFrame(self, fg_color="transparent")
        stats_frame.grid(row=2, column=0, sticky="ew", padx=15, pady=(5, 0))
        stats_frame.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)

        self.stat_total = self._stat_card(stats_frame, "Toplam Tur", "0", TEXT_PRIMARY, col=0)
        self.stat_success = self._stat_card(stats_frame, "Başarılı", "0", SUCCESS, col=1)
        self.stat_fail = self._stat_card(stats_frame, "Başarısız", "0", ERROR, col=2)
        self.stat_avg_rank = self._stat_card(stats_frame, "Ort. Sıra", "-", ACCENT, col=3)

        # Geçmiş butonu
        ctk.CTkButton(
            stats_frame, text="📊 Geçmiş", width=90, height=36,
            fg_color=BG_CARD, hover_color=ACCENT_HOVER, border_width=1,
            border_color=ACCENT, font=ctk.CTkFont(size=12, weight="bold"),
            text_color=ACCENT, command=self._show_history
        ).grid(row=0, column=4, padx=5, pady=5)

        # ── LOG ALANI ──
        log_frame = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=12)
        log_frame.grid(row=3, column=0, sticky="nsew", padx=15, pady=5)
        log_frame.grid_columnconfigure(0, weight=1)
        log_frame.grid_rowconfigure(1, weight=1)

        log_header = ctk.CTkFrame(log_frame, fg_color="transparent")
        log_header.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 0))
        log_header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            log_header, text="📋 Canlı Log", font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT_PRIMARY
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            log_header, text="🗑️ Temizle", width=80, height=26,
            fg_color="transparent", hover_color=BG_INPUT,
            font=ctk.CTkFont(size=11), text_color=TEXT_SECONDARY,
            command=self._clear_log
        ).grid(row=0, column=1)

        self.log_text = ctk.CTkTextbox(
            log_frame, fg_color="#0D1117", text_color="#C9D1D9",
            font=ctk.CTkFont(family="Consolas", size=12),
            corner_radius=8, border_width=1, border_color="#21262D",
            wrap="word"
        )
        self.log_text.grid(row=1, column=0, sticky="nsew", padx=12, pady=(5, 12))

        # Tag renkleri yapılandır (underlying Tk widget)
        tw = self.log_text._textbox
        tw.tag_configure("error", foreground=ERROR)
        tw.tag_configure("success", foreground=SUCCESS)
        tw.tag_configure("warning", foreground=WARNING)
        tw.tag_configure("target", foreground="#FFD700")
        tw.tag_configure("separator", foreground=TEXT_SECONDARY)
        tw.tag_configure("info", foreground="#C9D1D9")

        # ── ALT BAR ──
        bottom = ctk.CTkFrame(self, fg_color="transparent", height=60)
        bottom.grid(row=4, column=0, sticky="ew", padx=15, pady=(5, 15))
        bottom.grid_columnconfigure(1, weight=1)

        self.progress = ctk.CTkProgressBar(
            bottom, fg_color=BG_INPUT, progress_color=ACCENT,
            height=6, corner_radius=3
        )
        self.progress.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        self.progress.set(0)

        self.progress_label = ctk.CTkLabel(
            bottom, text="", font=ctk.CTkFont(size=11), text_color=TEXT_SECONDARY
        )
        self.progress_label.grid(row=1, column=0, sticky="w")

        self.start_btn = ctk.CTkButton(
            bottom, text="▶  BAŞLAT", width=160, height=42,
            fg_color=ACCENT, hover_color=ACCENT_HOVER,
            font=ctk.CTkFont(size=15, weight="bold"),
            corner_radius=10, command=self._toggle_bot
        )
        self.start_btn.grid(row=1, column=2, sticky="e")

    # ═══════════════════════════════════════════════════════
    #  YARDIMCI UI
    # ═══════════════════════════════════════════════════════

    def _card(self, parent, title: str) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=12)
        frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            frame, text=title, font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT_PRIMARY
        ).grid(row=0, column=0, sticky="w", padx=12, pady=(10, 5))
        return frame

    def _labeled_entry(self, parent, label: str, placeholder: str,
                       row: int, show: str = None) -> ctk.CTkEntry:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=row, column=0, sticky="ew", padx=12, pady=(2, 2))
        frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(frame, text=label, font=ctk.CTkFont(size=11),
                      text_color=TEXT_SECONDARY).grid(row=0, column=0, sticky="w")

        entry = ctk.CTkEntry(
            frame, placeholder_text=placeholder, height=32,
            fg_color=BG_INPUT, border_color="#1A4080", text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=12), corner_radius=6,
            show=show if show else ""
        )
        entry.grid(row=1, column=0, sticky="ew", pady=(2, 0))
        return entry

    def _stat_card(self, parent, label: str, value: str, color: str, col: int) -> ctk.CTkLabel:
        card = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=10)
        card.grid(row=0, column=col, padx=5, pady=5, sticky="ew")
        card.grid_columnconfigure(0, weight=1)

        val_label = ctk.CTkLabel(
            card, text=value, font=ctk.CTkFont(size=20, weight="bold"),
            text_color=color
        )
        val_label.grid(row=0, column=0, padx=10, pady=(8, 0))

        ctk.CTkLabel(
            card, text=label, font=ctk.CTkFont(size=10),
            text_color=TEXT_SECONDARY
        ).grid(row=1, column=0, padx=10, pady=(0, 8))

        return val_label

    def _on_count_slider(self, value):
        self.count_label.configure(text=str(int(value)))

    def _on_sched_slider(self, value):
        v = int(value)
        self.sched_label.configure(text="Kapalı" if v == 0 else f"{v}dk")

    def _safe_int(self, value: str, default: int, name: str = "") -> int:
        """Güvenli int dönüşümü."""
        try:
            v = int(value.strip())
            if v < 0:
                raise ValueError
            return v
        except (ValueError, AttributeError):
            if name:
                self._append_log(f"⚠️ '{name}' geçersiz, varsayılan {default} kullanılıyor", "warning")
            return default

    def _proxy_status_text(self) -> str:
        if os.path.exists(PROXY_FILE):
            try:
                with open(PROXY_FILE, "r", encoding="utf-8") as f:
                    lines = [l.strip() for l in f if l.strip() and not l.startswith("#")]
                return f"✅ {len(lines)} proxy yüklü"
            except Exception:
                pass
        return "⚠️ proxies.txt bulunamadı"

    def _open_proxy_file(self):
        if not os.path.exists(PROXY_FILE):
            with open(PROXY_FILE, "w", encoding="utf-8") as f:
                f.write("# Proxy listesi — her satıra bir proxy\n")
                f.write("# Desteklenen formatlar:\n")
                f.write("#   ip:port\n")
                f.write("#   ip:port:user:pass\n")
                f.write("#   user:pass@ip:port\n")
                f.write("#   user:pass:ip:port\n")
                f.write("#   http://user:pass@ip:port\n")
                f.write("#   socks5://user:pass@ip:port\n\n")
        _open_file(PROXY_FILE)

    def _refresh_proxy(self):
        self.proxy_status.configure(text=self._proxy_status_text())

    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("0.0", "end")
        self.log_text.configure(state="disabled")

    # ═══════════════════════════════════════════════════════
    #  PROXY TEST
    # ═══════════════════════════════════════════════════════

    def _test_proxies(self):
        """Proxy'leri arka planda test et."""
        if self.is_running:
            self._append_log("⚠️ Bot çalışırken proxy test edilemez!", "warning")
            return

        self._append_log("🧪 Proxy testi başlıyor...", "info")
        threading.Thread(target=self._proxy_test_thread, daemon=True).start()

    def _proxy_test_thread(self):
        try:
            import seo_bot_fast as bot
            proxies = bot.load_proxies()
            if not proxies:
                self.log_queue.put(("warning", "⚠️ Proxy bulunamadı (proxies.txt boş)"))
                return

            self.log_queue.put(("info", f"🧪 {len(proxies)} proxy test ediliyor..."))
            ok, fail = 0, 0

            for i, p in enumerate(proxies, 1):
                try:
                    from curl_cffi import requests as curl_requests
                    resp = curl_requests.get(
                        "https://httpbin.org/ip",
                        proxy=p["url"], timeout=10, impersonate="chrome120"
                    )
                    if resp.status_code == 200:
                        ip = resp.json().get("origin", "?")
                        self.log_queue.put(("success", f"   ✅ [{i}] {p['host']}:{p['port']} → IP: {ip}"))
                        ok += 1
                    else:
                        self.log_queue.put(("error", f"   ❌ [{i}] {p['host']}:{p['port']} → HTTP {resp.status_code}"))
                        fail += 1
                except Exception as e:
                    self.log_queue.put(("error", f"   ❌ [{i}] {p['host']}:{p['port']} → {str(e)[:50]}"))
                    fail += 1

            self.log_queue.put(("info", f"🧪 Test tamamlandı: {ok} ✅ / {fail} ❌"))

        except Exception as e:
            self.log_queue.put(("error", f"❌ Proxy test hatası: {e}"))

    # ═══════════════════════════════════════════════════════
    #  LOG
    # ═══════════════════════════════════════════════════════

    def _get_log_tag(self, msg: str) -> str:
        """Mesaja uygun renk tag'ı belirle."""
        if "❌" in msg or "hata" in msg.lower():
            return "error"
        elif "✅" in msg or "BULUNDU" in msg or "Başarılı" in msg:
            return "success"
        elif "⚠️" in msg or "CAPTCHA" in msg:
            return "warning"
        elif "🎯" in msg:
            return "target"
        elif "═" in msg or "─" in msg:
            return "separator"
        return "info"

    def _append_log(self, msg: str, tag: str = "info"):
        self.log_text.configure(state="normal")

        # Renk tag belirle
        color_tag = self._get_log_tag(msg) if tag == "info" else tag
        tw = self.log_text._textbox

        # Satır ekle
        start_idx = tw.index("end-1c")
        tw.insert("end", msg + "\n")
        end_idx = tw.index("end-1c")

        # Tag uygula
        tw.tag_add(color_tag, start_idx, end_idx)

        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _poll_log_queue(self):
        """Queue'dan log mesajlarını al ve göster."""
        try:
            while True:
                tag, msg = self.log_queue.get_nowait()
                self._append_log(msg, tag)

                # Progress güncelle
                if "Tur " in msg and "/" in msg:
                    try:
                        parts = msg.split("Tur ")[1].split("/")
                        current = int(parts[0].strip())
                        total = int(parts[1].strip().split()[0])
                        self.completed_rounds = current - 1
                        self.total_rounds = total
                        prog = self.completed_rounds / total
                        self.progress.set(prog)
                        self.progress_label.configure(text=f"Tur {current}/{total}")
                    except Exception:
                        pass

                if "Başarılı!" in msg or "bulunamadı" in msg:
                    self.completed_rounds += 1
                    if self.total_rounds > 0:
                        prog = min(self.completed_rounds / self.total_rounds, 1.0)
                        self.progress.set(prog)
                        self.progress_label.configure(
                            text=f"{self.completed_rounds}/{self.total_rounds} tamamlandı"
                        )

        except queue.Empty:
            pass
        self.after(100, self._poll_log_queue)

    # ═══════════════════════════════════════════════════════
    #  İSTATİSTİK & GEÇMİŞ
    # ═══════════════════════════════════════════════════════

    def _update_stats(self, result: dict):
        """Tek bir tur sonucuyla istatistikleri güncelle."""
        self.stats["total"] += 1
        if result.get("success"):
            self.stats["success"] += 1
            rank = result.get("rank", 0)
            if rank:
                self.stats["ranks"].append(rank)
        else:
            self.stats["fail"] += 1

        self.stat_total.configure(text=str(self.stats["total"]))
        self.stat_success.configure(text=str(self.stats["success"]))
        self.stat_fail.configure(text=str(self.stats["fail"]))

        if self.stats["ranks"]:
            avg = sum(self.stats["ranks"]) / len(self.stats["ranks"])
            self.stat_avg_rank.configure(text=f"#{avg:.1f}")
        else:
            self.stat_avg_rank.configure(text="-")

    def _save_history(self, result: dict):
        """Sonucu history.json'a ekle."""
        try:
            history = []
            if os.path.exists(HISTORY_FILE):
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    history = json.load(f)

            history.append({
                **result,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            })

            # Son 500 kaydı tut
            history = history[-500:]

            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(history, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _show_history(self):
        """Geçmiş popup penceresi."""
        try:
            history = []
            if os.path.exists(HISTORY_FILE):
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    history = json.load(f)
        except Exception:
            history = []

        popup = ctk.CTkToplevel(self)
        popup.title("📊 Geçmiş")
        popup.geometry("700x500")
        popup.configure(fg_color=BG_DARK)
        popup.transient(self)
        popup.grab_set()

        ctk.CTkLabel(
            popup, text="📊 Bot Geçmişi",
            font=ctk.CTkFont(size=18, weight="bold"), text_color=ACCENT
        ).pack(padx=20, pady=(15, 5))

        if not history:
            ctk.CTkLabel(
                popup, text="Henüz kayıt yok.",
                font=ctk.CTkFont(size=14), text_color=TEXT_SECONDARY
            ).pack(expand=True)
            return

        # Özet
        total = len(history)
        success = sum(1 for h in history if h.get("success"))
        ranks = [h["rank"] for h in history if h.get("success") and h.get("rank")]
        avg_rank = sum(ranks) / len(ranks) if ranks else 0

        summary = f"Toplam: {total}  |  Başarılı: {success}  |  Başarısız: {total - success}"
        if avg_rank:
            summary += f"  |  Ort. Sıra: #{avg_rank:.1f}"

        ctk.CTkLabel(
            popup, text=summary,
            font=ctk.CTkFont(size=12), text_color=TEXT_SECONDARY
        ).pack(padx=20, pady=(0, 10))

        # Detay listesi
        text = ctk.CTkTextbox(
            popup, fg_color="#0D1117", text_color="#C9D1D9",
            font=ctk.CTkFont(family="Consolas", size=11),
            corner_radius=8, wrap="word"
        )
        text.pack(fill="both", expand=True, padx=20, pady=(0, 15))

        # Son 50 kaydı göster (en yenisi üstte)
        for h in reversed(history[-50:]):
            ts = h.get("timestamp", "?")
            kw = h.get("keyword", "?")
            dom = h.get("domain", "?")
            if h.get("success"):
                rank = h.get("rank", "?")
                line = f"[{ts}] ✅ #{rank} — \"{kw}\" → {dom}\n"
            else:
                err = h.get("error", "?")
                line = f"[{ts}] ❌ {err} — \"{kw}\" → {dom}\n"
            text.insert("end", line)

        text.configure(state="disabled")

    # ═══════════════════════════════════════════════════════
    #  BOT KONTROL
    # ═══════════════════════════════════════════════════════

    def _toggle_bot(self):
        if self.is_running:
            self._stop_bot()
        else:
            self._start_bot()

    def _start_bot(self):
        # Keyword'leri al
        raw_text = self.keyword_text.get("0.0", "end").strip()
        keywords = [k.strip() for k in raw_text.splitlines() if k.strip()]
        domain = self.domain_entry.get().strip()

        if not keywords:
            self._append_log("❌ En az bir anahtar kelime girin!", "error")
            return
        if not domain:
            self._append_log("❌ Domain boş!", "error")
            return

        # Güvenli int dönüşümleri
        count = int(self.count_slider.get())
        api_key = self.api_entry.get().strip()
        max_pages = self._safe_int(self.pages_entry.get(), 5, "Max Sayfa")
        stay_min = self._safe_int(self.stay_min_entry.get(), 30, "Min Kalma")
        stay_max = self._safe_int(self.stay_max_entry.get(), 90, "Max Kalma")
        schedule_min = int(self.sched_slider.get())

        if stay_min > stay_max:
            self._append_log("⚠️ Min Kalma > Max Kalma, değerler takas edildi", "warning")
            stay_min, stay_max = stay_max, stay_min

        # Ayarları kaydet
        self._save_settings({
            "keywords": keywords, "domain": domain, "count": count,
            "api_key": api_key, "max_pages": max_pages,
            "stay_min": stay_min, "stay_max": stay_max,
            "schedule_min": schedule_min,
        })

        # UI güncelle
        self.is_running = True
        self.stop_event.clear()
        self.completed_rounds = 0
        self.total_rounds = count * len(keywords)
        self.start_btn.configure(text="⏹  DURDUR", fg_color=ERROR, hover_color="#D32F2F")
        self.status_label.configure(text="● Çalışıyor", text_color=WARNING)
        self.progress.set(0)
        self.progress_label.configure(text=f"0/{self.total_rounds} tamamlandı")

        # Zamanlayıcı iptal
        if self.scheduler_after_id:
            self.after_cancel(self.scheduler_after_id)
            self.scheduler_after_id = None

        # Log dosyası aç
        try:
            log_path = os.path.join(LOGS_DIR, f"{datetime.now().strftime('%Y-%m-%d')}.log")
            self.log_file = open(log_path, "a", encoding="utf-8")
            self.log_file.write(f"\n{'=' * 60}\n")
            self.log_file.write(f"Oturum başladı: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            self.log_file.write(f"Keywords: {keywords}\n")
            self.log_file.write(f"Domain: {domain}\n")
            self.log_file.write(f"{'=' * 60}\n")
            self.log_file.flush()
        except Exception:
            self.log_file = None

        # Bot thread başlat
        self.bot_thread = threading.Thread(
            target=self._run_bot_thread, daemon=True,
            args=(keywords, domain, count, api_key, max_pages, stay_min, stay_max)
        )
        self.bot_thread.start()

    def _stop_bot(self):
        self.is_running = False
        self.stop_event.set()
        self.start_btn.configure(text="▶  BAŞLAT", fg_color=ACCENT, hover_color=ACCENT_HOVER)
        self.status_label.configure(text="● Durduruldu", text_color=ERROR)
        self._append_log("\n⏹ Bot durduruldu!", "error")

        # Zamanlayıcı iptal
        if self.scheduler_after_id:
            self.after_cancel(self.scheduler_after_id)
            self.scheduler_after_id = None

    def _run_bot_thread(self, keywords, domain, count, api_key, max_pages, stay_min, stay_max):
        """Bot'u ayrı thread'de çalıştırır."""
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        sys.stdout = LogRedirector(self.log_queue, self.log_file, "info")
        sys.stderr = LogRedirector(self.log_queue, self.log_file, "error")

        try:
            import seo_bot_fast as bot

            # Stop event'i bot modülüne aktar
            bot.set_stop_event(self.stop_event)

            if api_key:
                bot.TWOCAPTCHA_API_KEY = api_key
                os.environ["TWOCAPTCHA_API_KEY"] = api_key

            bot.MAX_PAGES = max_pages
            bot.STAY_SECONDS_MIN = stay_min
            bot.STAY_SECONDS_MAX = stay_max

            domain_clean = domain.replace("https://", "").replace("http://", "").rstrip("/")
            bot.shuffle_proxies()

            results = []
            round_num = 0

            for kw in keywords:
                if self.stop_event.is_set():
                    break

                if len(keywords) > 1:
                    print(f"\n{'═' * 50}")
                    print(f"📝 Keyword: {kw}")
                    print(f"{'═' * 50}")

                for i in range(count):
                    if self.stop_event.is_set():
                        break

                    round_num += 1
                    if count > 1 or len(keywords) > 1:
                        print(f"\n{'─' * 40}")
                        print(f"Tur {round_num}/{self.total_rounds}")
                        print(f"{'─' * 40}")

                    proxy = bot.get_next_proxy()
                    r = bot.run_bot(kw, domain_clean, proxy=proxy)
                    r["keyword"] = kw
                    results.append(r)

                    # İstatistik ve geçmiş güncelle (thread-safe)
                    self.after(0, lambda res=r: self._update_stats(res))
                    self._save_history(r)

                    if i < count - 1 and not self.stop_event.is_set():
                        import random
                        wait = random.randint(10, 45)
                        print(f"⏳ Sonraki tur: {wait}s...")
                        bot.interruptible_sleep(wait)

                # Keyword arası bekleme
                if kw != keywords[-1] and not self.stop_event.is_set():
                    import random
                    wait = random.randint(15, 60)
                    print(f"⏳ Sonraki keyword: {wait}s...")
                    bot.interruptible_sleep(wait)

            # Özet
            success = sum(1 for r in results if r.get("success"))
            print(f"\n{'═' * 60}")
            print(f"📊 Toplam: {success}/{len(results)} başarılı")
            if success > 0:
                ranks = [r["rank"] for r in results if r.get("success")]
                print(f"   Sıralamalar: {', '.join(f'#{r}' for r in ranks)}")
                print(f"   Ortalama sıra: #{sum(ranks) / len(ranks):.1f}")
            print(f"{'═' * 60}")

        except Exception as e:
            print(f"❌ Hata: {e}")
            import traceback
            traceback.print_exc()

        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

            # Log dosyasını kapat
            if self.log_file:
                try:
                    self.log_file.close()
                except Exception:
                    pass
                self.log_file = None

            self.after(0, self._bot_finished)

    def _bot_finished(self):
        self.is_running = False
        self.start_btn.configure(text="▶  BAŞLAT", fg_color=ACCENT, hover_color=ACCENT_HOVER)
        self.status_label.configure(text="● Tamamlandı", text_color=SUCCESS)
        self.progress.set(1.0)

        # Zamanlayıcı kontrol
        schedule_min = int(self.sched_slider.get())
        if schedule_min > 0 and not self.stop_event.is_set():
            self._append_log(f"\n⏰ Zamanlayıcı: {schedule_min} dakika sonra tekrar başlayacak", "warning")
            self.status_label.configure(text=f"● Bekliyor ({schedule_min}dk)", text_color=WARNING)
            self.scheduler_after_id = self.after(schedule_min * 60 * 1000, self._scheduler_trigger)

    def _scheduler_trigger(self):
        """Zamanlayıcı tetiklendiğinde bot'u yeniden başlat."""
        self.scheduler_after_id = None
        if not self.is_running:
            self._append_log("\n⏰ Zamanlayıcı tetiklendi — yeniden başlıyor!", "warning")
            self._start_bot()

    # ═══════════════════════════════════════════════════════
    #  PENCERE KAPATMA
    # ═══════════════════════════════════════════════════════

    def _on_closing(self):
        """Pencere kapatılırken bot'u temiz şekilde durdur."""
        if self.is_running:
            self.stop_event.set()
            self.is_running = False
            if self.bot_thread and self.bot_thread.is_alive():
                self.bot_thread.join(timeout=3)

        if self.log_file:
            try:
                self.log_file.close()
            except Exception:
                pass

        if self.scheduler_after_id:
            self.after_cancel(self.scheduler_after_id)

        self.destroy()

    # ═══════════════════════════════════════════════════════
    #  AYARLAR KAYDET/YÜKLE
    # ═══════════════════════════════════════════════════════

    def _save_settings(self, data: dict):
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _load_settings(self) -> dict:
        try:
            if os.path.exists(SETTINGS_FILE):
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {}


if __name__ == "__main__":
    app = SEOBotGUI()
    app.mainloop()
