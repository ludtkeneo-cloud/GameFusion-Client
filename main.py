import json
import os
import subprocess
import threading
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk
import minecraft_launcher_lib as mclib

# ==========================================
# KONFIGURATION
# ==========================================
APP_NAME = "GameFusion Client"
APP_VERSION = "1.0.0"
DEFAULT_SERVER = "voidsmp.ipv64.net"
VERSIONS = ["1.21.11", "1.20.1", "1.21.4", "1.21.1"]

# Für echten Microsoft-Login (Online-Server wie VoidSMP):
# Kostenlose Azure App Client-ID hier eintragen (Anleitung unten)
AZURE_CLIENT_ID = "HIER_DEINE_AZURE_CLIENT_ID_EINTRAGEN"
REDIRECT_URL = "http://127.0.0.1:8080/callback"

MC_DIR = mclib.utils.get_minecraft_directory()
CONFIG_DIR = Path(os.getenv("APPDATA", Path.home())) / "GameFusionClient"
CONFIG_DIR.mkdir(parents=True, exist_ok=True)
ACCOUNT_FILE = CONFIG_DIR / "account.json"

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class GameFusionClient(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.geometry("820x520")
        self.resizable(False, False)
        self.configure(fg_color="#0b1020")

        self.account_data = None
        self.is_launching = False
        self.max_progress = 100

        self._build_ui()
        self._load_saved_account()

    def _build_ui(self):
        # --- Linke Sidebar ---
        sidebar = ctk.CTkFrame(self, width=230, corner_radius=0, fg_color="#10182f")
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        ctk.CTkLabel(
            sidebar,
            text="GAMEFUSION",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color="#38bdf8",
        ).pack(pady=(28, 2))

        ctk.CTkLabel(
            sidebar,
            text=f"MINECRAFT CLIENT • v{APP_VERSION}",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#64748b",
        ).pack(pady=(0, 24))

        # Account-Box
        acc_box = ctk.CTkFrame(sidebar, fg_color="#172240", corner_radius=12)
        acc_box.pack(fill="x", padx=16, pady=(0, 18))

        self.account_label = ctk.CTkLabel(
            acc_box,
            text="Nicht angemeldet",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#e2e8f0",
        )
        self.account_label.pack(pady=(12, 8), padx=10)

        self.login_btn = ctk.CTkButton(
            acc_box,
            text="Microsoft Login",
            command=self.start_microsoft_login,
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            height=34,
        )
        self.login_btn.pack(fill="x", padx=12, pady=(0, 12))

        # Ordner-Schnellzugriff
        ctk.CTkLabel(
            sidebar,
            text="SCHNELLZUGRIFF",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#64748b",
        ).pack(anchor="w", padx=20, pady=(6, 6))

        ctk.CTkButton(
            sidebar,
            text="Mods-Ordner öffnen",
            command=lambda: self.open_mc_subfolder("mods"),
            fg_color="#1e293b",
            hover_color="#334155",
            anchor="w",
        ).pack(fill="x", padx=16, pady=4)

        ctk.CTkButton(
            sidebar,
            text="Resourcepacks öffnen",
            command=lambda: self.open_mc_subfolder("resourcepacks"),
            fg_color="#1e293b",
            hover_color="#334155",
            anchor="w",
        ).pack(fill="x", padx=16, pady=4)

        ctk.CTkButton(
            sidebar,
            text="GameFusion Website",
            command=lambda: webbrowser.open("https://gamefusionyt.pages.dev"),
            fg_color="#1e293b",
            hover_color="#334155",
            anchor="w",
        ).pack(fill="x", padx=16, pady=4)

        # --- Hauptbereich rechts ---
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(side="right", fill="both", expand=True, padx=26, pady=24)

        # Hero-Karte
        hero = ctk.CTkFrame(main, fg_color="#131d38", corner_radius=16, border_width=1, border_color="#1e3a8a")
        hero.pack(fill="x", pady=(0, 18))

        ctk.CTkLabel(
            hero,
            text="Bereit für VoidSMP?",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#f8fafc",
        ).pack(anchor="w", padx=20, pady=(16, 4))

        ctk.CTkLabel(
            hero,
            text="Fabric-Support für Sodium, Iris, Litematica, Tweakeroo, Axiom & Item Scroller.",
            font=ctk.CTkFont(size=12),
            text_color="#94a3b8",
        ).pack(anchor="w", padx=20, pady=(0, 16))

        # Einstellungen-Karte
        settings = ctk.CTkFrame(main, fg_color="#111930", corner_radius=14)
        settings.pack(fill="x", pady=(0, 18))

        row1 = ctk.CTkFrame(settings, fg_color="transparent")
        row1.pack(fill="x", padx=18, pady=(16, 10))

        ctk.CTkLabel(row1, text="Minecraft-Version:", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left")
        self.version_var = ctk.StringVar(value=VERSIONS[0])
        self.version_menu = ctk.CTkOptionMenu(
            row1,
            values=VERSIONS,
            variable=self.version_var,
            fg_color="#1e293b",
            button_color="#2563eb",
            width=140,
        )
        self.version_menu.pack(side="left", padx=(12, 24))

        self.fabric_var = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(
            row1,
            text="Fabric-Mods aktiv",
            variable=self.fabric_var,
            progress_color="#38bdf8",
        ).pack(side="left")

        # RAM-Slider
        row2 = ctk.CTkFrame(settings, fg_color="transparent")
        row2.pack(fill="x", padx=18, pady=8)

        self.ram_label = ctk.CTkLabel(row2, text="RAM: 4 GB", font=ctk.CTkFont(size=13, weight="bold"), width=95, anchor="w")
        self.ram_label.pack(side="left")

        self.ram_slider = ctk.CTkSlider(
            row2,
            from_=2,
            to=12,
            number_of_steps=10,
            command=self._update_ram_label,
            progress_color="#38bdf8",
        )
        self.ram_slider.set(4)
        self.ram_slider.pack(side="left", fill="x", expand=True, padx=(10, 0))

        # VoidSMP & Singleplayer-Test Optionen
        row3 = ctk.CTkFrame(settings, fg_color="transparent")
        row3.pack(fill="x", padx=18, pady=(8, 16))

        self.voidsmp_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            row3,
            text=f"Direkt auf {DEFAULT_SERVER} joinen",
            variable=self.voidsmp_var,
            fg_color="#2563eb",
        ).pack(side="left")

        self.offline_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            row3,
            text="Singleplayer-Testmodus (ohne Login)",
            variable=self.offline_var,
            fg_color="#475569",
        ).pack(side="right")

        # Status & Fortschrittsbalken
        self.status_label = ctk.CTkLabel(
            main,
            text="Bereit zum Starten.",
            font=ctk.CTkFont(size=12),
            text_color="#94a3b8",
        )
        self.status_label.pack(anchor="w", pady=(0, 6))

        self.progress_bar = ctk.CTkProgressBar(main, height=12, progress_color="#38bdf8")
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", pady=(0, 16))

        # Großer PLAY-Button
        self.play_btn = ctk.CTkButton(
            main,
            text="MINECRAFT STARTEN",
            height=54,
            corner_radius=12,
            font=ctk.CTkFont(size=18, weight="bold"),
            fg_color="#0284c7",
            hover_color="#0369a1",
            command=self.start_launch_thread,
        )
        self.play_btn.pack(fill="x")

    def _update_ram_label(self, value):
        self.ram_label.configure(text=f"RAM: {int(round(value))} GB")

    def set_status(self, text, progress=None):
        self.after(0, lambda: self.status_label.configure(text=text))
        if progress is not None:
            self.after(0, lambda: self.progress_bar.set(max(0.0, min(1.0, progress))))

    def open_mc_subfolder(self, folder_name):
        target = Path(MC_DIR) / folder_name
        target.mkdir(parents=True, exist_ok=True)
        os.startfile(target)

    # ==========================================
    # MICROSOFT LOGIN (AUTOMATISCH IM BROWSER)
    # ==========================================
    def _load_saved_account(self):
        if not ACCOUNT_FILE.exists() or AZURE_CLIENT_ID.startswith("HIER_"):
            return
        try:
            saved = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))
            refresh_token = saved.get("refresh_token")
            if refresh_token:
                self.set_status("Stelle Microsoft-Sitzung wieder her...")
                threading.Thread(target=self._refresh_login_worker, args=(refresh_token,), daemon=True).start()
        except Exception:
            pass

    def _refresh_login_worker(self, refresh_token):
        try:
            data = mclib.microsoft_account.complete_refresh(AZURE_CLIENT_ID, None, REDIRECT_URL, refresh_token)
            self._save_account(data)
            self.after(0, lambda: self.account_label.configure(text=f"Online: {data['name']}"))
            self.set_status(f"Willkommen zurück, {data['name']}!")
        except Exception:
            self.set_status("Bitte neu mit Microsoft anmelden.")

    def _save_account(self, data):
        self.account_data = data
        ACCOUNT_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def start_microsoft_login(self):
        if AZURE_CLIENT_ID.startswith("HIER_"):
            messagebox.showinfo(
                "Azure Client-ID fehlt",
                "Trage zuerst deine kostenlose Microsoft Azure Client-ID oben in der main.py ein.\n\n"
                "Zum Testen im Singleplayer kannst du bis dahin unten rechts den Testmodus aktivieren.",
            )
            return

        self.login_btn.configure(state="disabled", text="Warte auf Browser...")
        threading.Thread(target=self._microsoft_login_worker, daemon=True).start()

    def _microsoft_login_worker(self):
        try:
            login_url, state, code_verifier = mclib.microsoft_account.get_secure_login_data(
                AZURE_CLIENT_ID, REDIRECT_URL
            )
            received = {"url": None}

            class CallbackHandler(BaseHTTPRequestHandler):
                def do_GET(self):
                    if self.path.startswith("/callback"):
                        received["url"] = f"http://127.0.0.1:8080{self.path}"
                        self.send_response(200)
                        self.send_header("Content-type", "text/html; charset=utf-8")
                        self.end_headers()
                        self.wfile.write(
                            b"<html><body style='background:#0b1020;color:#fff;font-family:sans-serif;text-align:center;padding-top:80px;'>"
                            b"<h1>Login erfolgreich!</h1><p>Du kannst dieses Fenster schliessen und zum GameFusion Client zurueckkehren.</p></body></html>"
                        )
                def log_message(self, format, *args):
                    pass

            server = HTTPServer(("127.0.0.1", 8080), CallbackHandler)
            server.timeout = 180
            webbrowser.open(login_url)
            self.set_status("Melde dich im Browser bei Microsoft an...")

            while received["url"] is None:
                server.handle_request()
            server.server_close()

            auth_code = mclib.microsoft_account.parse_auth_code_url(received["url"], state)
            login_data = mclib.microsoft_account.complete_login(
                AZURE_CLIENT_ID, None, REDIRECT_URL, auth_code, code_verifier
            )
            self._save_account(login_data)
            self.after(0, lambda: self.account_label.configure(text=f"Online: {login_data['name']}"))
            self.set_status(f"Erfolgreich angemeldet als {login_data['name']}!")
        except Exception as exc:
            self.set_status(f"Login fehlgeschlagen: {exc}")
        finally:
            self.after(0, lambda: self.login_btn.configure(state="normal", text="Microsoft Login"))

    # ==========================================
    # MINECRAFT INSTALLIEREN & STARTEN
    # ==========================================
    def start_launch_thread(self):
        if self.is_launching:
            return

        if not self.account_data and not self.offline_var.get():
            messagebox.showwarning(
                "Login erforderlich",
                "Bitte melde dich links mit Microsoft an (oder aktiviere den Singleplayer-Testmodus).",
            )
            return

        self.is_launching = True
        self.play_btn.configure(state="disabled", text="WIRD GESTARTET...")
        threading.Thread(target=self._launch_worker, daemon=True).start()

    def _launch_worker(self):
        try:
            mc_ver = self.version_var.get()
            use_fabric = self.fabric_var.get()
            ram_gb = int(round(self.ram_slider.get()))
            join_voidsmp = self.voidsmp_var.get()

            callback = {
                "setStatus": lambda text: self.set_status(text),
                "setProgress": lambda val: self.set_status(
                    self.status_label.cget("text"),
                    val / max(1, self.max_progress),
                ),
                "setMax": lambda val: setattr(self, "max_progress", max(1, val)),
            }

            installed_ids = [v["id"] for v in mclib.utils.get_installed_versions(MC_DIR)]

            if use_fabric:
                self.set_status(f"Prüfe Fabric für {mc_ver}...", 0.1)
                loader_ver = mclib.fabric.get_latest_loader_version()
                target_version = f"fabric-loader-{loader_ver}-{mc_ver}"
                if target_version not in installed_ids:
                    mclib.fabric.install_fabric(mc_ver, MC_DIR, loader_version=loader_ver, callback=callback)
            else:
                target_version = mc_ver
                if target_version not in installed_ids:
                    self.set_status(f"Installiere Minecraft {mc_ver}...", 0.1)
                    mclib.install.install_minecraft_version(mc_ver, MC_DIR, callback=callback)

            if self.account_data and not self.offline_var.get():
                username = self.account_data["name"]
                user_uuid = self.account_data["id"]
                token = self.account_data["access_token"]
            else:
                username = "GameFusion_Test"
                user_uuid = str(uuid.uuid3(uuid.NAMESPACE_DNS, username))
                token = "0"

            options = {
                "username": username,
                "uuid": user_uuid,
                "token": token,
                "launcherName": APP_NAME,
                "launcherVersion": APP_VERSION,
                "jvmArguments": [f"-Xmx{ram_gb}G", f"-Xms{max(2, ram_gb // 2)}G"],
            }

            if join_voidsmp and not self.offline_var.get():
                options["quickPlayMultiplayer"] = DEFAULT_SERVER

            self.set_status(f"Starte {target_version}...", 1.0)
            command = mclib.command.get_minecraft_command(target_version, MC_DIR, options)

            creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            subprocess.Popen(command, cwd=MC_DIR, creationflags=creation_flags)
            self.set_status(f"Minecraft ({target_version}) läuft!", 1.0)
        except Exception as exc:
            self.set_status(f"Fehler: {exc}", 0.0)
            self.after(0, lambda: messagebox.showerror("Startfehler", str(exc)))
        finally:
            self.is_launching = False
            self.after(0, lambda: self.play_btn.configure(state="normal", text="MINECRAFT STARTEN"))


if __name__ == "__main__":
    app = GameFusionClient()
    app.mainloop()
