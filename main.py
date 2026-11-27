import concurrent.futures
import json
import os
import shutil
import subprocess
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import requests
import webview

# ==========================================
# KONFIGURATION
# ==========================================
APP_NAME = "GameFusion Client"
APP_VERSION = "3.0.0"
VERSIONS = ["1.21.11", "1.20.1", "1.21.4", "1.21.1"]

# Falls du schon eine Azure Client-ID hast, hier eintragen:
AZURE_CLIENT_ID = "HIER_DEINE_AZURE_CLIENT_ID_EINTRAGEN"
REDIRECT_URL = "http://127.0.0.1:8080/callback"

MODRINTH_API = "https://api.modrinth.com/v2"
HTTP_HEADERS = {"User-Agent": f"GameFusionClient/{APP_VERSION} (gamefusionyt.pages.dev)"}

# Direkt im Client auswählbare Mods (NoRisk-Style Katalog)
MOD_CATALOG = [
    # FPS & Performance
    {"slug": "fabric-api", "name": "Fabric API", "cat": "fps", "tag": "CORE", "desc": "Basis-Bibliothek für fast alle Fabric-Mods."},
    {"slug": "sodium", "name": "Sodium", "cat": "fps", "tag": "FPS+", "desc": "Massiver FPS-Boost & ultraschnelle Render-Engine."},
    {"slug": "lithium", "name": "Lithium", "cat": "fps", "tag": "SPEED", "desc": "Optimiert Spiel-Physik, Tickrate & Welt-Ladezeiten."},
    {"slug": "ferrite-core", "name": "FerriteCore", "cat": "fps", "tag": "RAM", "desc": "Reduziert den RAM-Verbrauch beim Start drastisch."},
    {"slug": "immediatelyfast", "name": "ImmediatelyFast", "cat": "fps", "tag": "HUD", "desc": "Macht Menüs, Entities, Kisten & HUD blitzschnell."},
    {"slug": "entityculling", "name": "Entity Culling", "cat": "fps", "tag": "FPS+", "desc": "Rendert nur sichtbare Mobs & Blöcke hinter Wänden."},
    # Building (Litematica & Co. direkt per Switch auswählbar!)
    {"slug": "litematica", "name": "Litematica", "cat": "build", "tag": "BUILD", "desc": "Schematics & Hologramm-Bauvorlagen (lädt MaLiLib automatisch)."},
    {"slug": "tweakeroo", "name": "Tweakeroo", "cat": "build", "tag": "BUILD", "desc": "Flexible Block Placement, Hand Restock & Client-Tweaks."},
    {"slug": "axiom", "name": "Axiom", "cat": "build", "tag": "BUILD", "desc": "All-in-One 3D World-Editor & Creative-Building Tool."},
    {"slug": "item-scroller", "name": "Item Scroller", "cat": "build", "tag": "INV", "desc": "Blitzschnelles Inventar-, Kisten- & Villager-Trading."},
    # PvP & SMP
    {"slug": "iris", "name": "Iris Shaders", "cat": "pvp", "tag": "SHADER", "desc": "Voller Shader-Support perfekt abgestimmt auf Sodium."},
    {"slug": "zoomify", "name": "Zoomify", "cat": "pvp", "tag": "ZOOM", "desc": "Butterweicher OptiFine-Style Zoom mit Scroll-Stufen."},
    {"slug": "simple-voice-chat", "name": "Simple Voice Chat", "cat": "pvp", "tag": "SMP", "desc": "Proximity Voice Chat für VoidSMP & Multiplayer-Server."},
    {"slug": "appleskin", "name": "AppleSkin", "cat": "pvp", "tag": "HUD", "desc": "Zeigt Sättigung & Hunger-Werte direkt an der Hotbar."},
    {"slug": "modmenu", "name": "Mod Menu", "cat": "pvp", "tag": "UI", "desc": "Übersichtliches Mod-Einstellungsmenü direkt in Minecraft."},
    {"slug": "no-chat-reports", "name": "No Chat Reports", "cat": "pvp", "tag": "SAFE", "desc": "Schützt deinen Multiplayer-Chat vor falschen Reports."},
    # Creator & Visuals
    {"slug": "flashback", "name": "Flashback", "cat": "creator", "tag": "VIDEO", "desc": "Cinematic Replay-Mod für YouTube Shorts & Showcases."},
    {"slug": "freecam", "name": "Freecam", "cat": "creator", "tag": "CAM", "desc": "Freie Kamera für Base-Tours, Builds & Aufnahmen."},
    {"slug": "entitytexturefeatures", "name": "Entity Texture Features", "cat": "creator", "tag": "PACK", "desc": "OptiFine-Custom-Textures für 3D-Resourcepacks."},
    {"slug": "bobby", "name": "Bobby", "cat": "creator", "tag": "VIEW", "desc": "Erhöht deine Render-Distance auf Multiplayer-Servern."},
]

PRESETS = {
    "fps": ["fabric-api", "sodium", "lithium", "ferrite-core", "immediatelyfast", "entityculling", "modmenu"],
    "builder": ["fabric-api", "sodium", "lithium", "ferrite-core", "litematica", "tweakeroo", "axiom", "item-scroller", "modmenu"],
    "pvp": ["fabric-api", "sodium", "lithium", "ferrite-core", "immediatelyfast", "entityculling", "iris", "zoomify", "simple-voice-chat", "appleskin", "modmenu"],
}

SERVERS = [
    {"name": "VoidSMP", "ip": "voidsmp.ipv64.net", "desc": "Haupt-SMP • Clan, Mace PvP & Events", "badge": "HOME"},
    {"name": "DonutSMP", "ip": "donutsmp.net", "desc": "Hardcore Economy & PvP SMP", "badge": "PVP"},
    {"name": "HugoSMP", "ip": "hugosmp.de", "desc": "Community Survival SMP", "badge": "SMP"},
    {"name": "GoofySMP", "ip": "goofysmp.de", "desc": "Action & Survival Multiplayer", "badge": "SMP"},
]

APPDATA = Path(os.getenv("APPDATA", Path.home()))
MC_DIR = APPDATA / ".minecraft"
APP_DIR = APPDATA / "GameFusionClient"
PROFILES_DIR = APP_DIR / "profiles"
ACCOUNT_FILE = APP_DIR / "account.json"
SETTINGS_FILE = APP_DIR / "settings.json"

MC_DIR.mkdir(parents=True, exist_ok=True)
(MC_DIR / "versions").mkdir(parents=True, exist_ok=True)
APP_DIR.mkdir(parents=True, exist_ok=True)
PROFILES_DIR.mkdir(parents=True, exist_ok=True)


class ClientBackend:
    def __init__(self):
        self.window = None
        self.settings = self._load_settings()
        self.account_data = None
        self.is_launching = False
        self.status_text = "System bereit — wähle deine Mods oder starte direkt."
        self.progress = 0.0
        self.max_progress = 100
        self.logs = [f"[{APP_NAME} v{APP_VERSION}] Initialisiert. Bereit für Fast-Launch."]
        self.download_lock = threading.Lock()
        self.busy_slugs = set()
        self.server_cache = {"ts": 0, "data": []}
        self.login_active = False

        threading.Thread(target=self._restore_saved_account, daemon=True).start()

    # ==========================================
    # HELPER & SETTINGS
    # ==========================================
    def log(self, msg):
        ts = time.strftime("%H:%M:%S")
        self.logs.append(f"[{ts}] {msg}")
        if len(self.logs) > 150:
            self.logs = self.logs[-150:]

    def set_status(self, text, progress=None):
        self.status_text = str(text)
        if progress is not None:
            self.progress = max(0.0, min(1.0, float(progress)))

    def _load_settings(self):
        defaults = {
            "version": VERSIONS[0],
            "fabric": True,
            "fast_jvm": True,
            "offline": False,
            "offline_name": "GameFusion_YT",
            "ram": 4,
            "close_on_launch": False,
        }
        if SETTINGS_FILE.exists():
            try:
                saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
                defaults.update(saved)
            except Exception:
                pass
        return defaults

    def save_settings(self, updates):
        allowed = {"version", "fabric", "fast_jvm", "offline", "offline_name", "ram", "close_on_launch"}
        for k, v in updates.items():
            if k in allowed:
                self.settings[k] = v
        if self.settings["version"] not in VERSIONS:
            self.settings["version"] = VERSIONS[0]
        self.settings["ram"] = max(2, min(16, int(self.settings.get("ram", 4))))
        SETTINGS_FILE.write_text(json.dumps(self.settings, indent=2), encoding="utf-8")
        return self.get_state()

    def get_profile_dir(self, version=None):
        ver = version or self.settings["version"]
        p = PROFILES_DIR / ver
        for sub in ("mods", "resourcepacks", "schematics", "screenshots"):
            (p / sub).mkdir(parents=True, exist_ok=True)
        return p

    def get_mods_dir(self, version=None):
        return self.get_profile_dir(version) / "mods"

    def _meta_path(self, version=None):
        return self.get_profile_dir(version) / "mods_meta.json"

    def _load_meta(self, version=None):
        mp = self._meta_path(version)
        if mp.exists():
            try:
                return json.loads(mp.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {}

    def _save_meta(self, meta, version=None):
        self._meta_path(version).write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # ==========================================
    # STATE FÜR DAS UI
    # ==========================================
    def _catalog_status(self, version):
        mods_dir = self.get_mods_dir(version)
        meta = self._load_meta(version)
        all_files = [p.name for p in mods_dir.iterdir() if p.is_file()]
        all_lower = {f.lower(): f for f in all_files}

        result = []
        for item in MOD_CATALOG:
            slug = item["slug"]
            entry = meta.get(slug, {})
            tracked = entry.get("files", [])
            enabled = False
            installed = False

            # Prüfe getrackte Dateien
            for fname in tracked:
                if (mods_dir / fname).exists():
                    installed = True
                    enabled = True
                    break
                if (mods_dir / f"{fname}.disabled").exists():
                    installed = True
                    break

            # Fallback: falls User die .jar manuell in den Ordner gelegt hat
            if not installed:
                key = slug.replace("-", "")
                for low, orig in all_lower.items():
                    clean = low.replace("-", "").replace("_", "")
                    if key in clean and (low.endswith(".jar") or low.endswith(".jar.disabled")):
                        installed = True
                        enabled = low.endswith(".jar")
                        break

            result.append({
                **item,
                "installed": installed,
                "enabled": enabled,
                "busy": slug in self.busy_slugs,
            })
        return result

    def _list_mod_files(self, version):
        mods_dir = self.get_mods_dir(version)
        out = []
        for p in sorted(mods_dir.iterdir(), key=lambda x: x.name.lower()):
            if p.is_file() and (p.name.endswith(".jar") or p.name.endswith(".jar.disabled")):
                enabled = p.name.endswith(".jar")
                size_kb = max(1, p.stat().st_size // 1024)
                out.append({
                    "filename": p.name,
                    "display": p.name.replace(".jar.disabled", "").replace(".jar", ""),
                    "enabled": enabled,
                    "size": f"{size_kb} KB" if size_kb < 1024 else f"{size_kb / 1024:.1f} MB",
                })
        return out

    def get_state(self):
        ver = self.settings["version"]
        files = self._list_mod_files(ver)
        active_count = sum(1 for f in files if f["enabled"])
        display_user = (
            self.account_data["name"]
            if self.account_data and not self.settings["offline"]
            else (self.settings.get("offline_name") or "GameFusion_YT")
        )
        return {
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "versions": VERSIONS,
            "settings": self.settings,
            "account": {
                "logged_in": self.account_data is not None,
                "name": self.account_data["name"] if self.account_data else None,
                "display_name": display_user,
                "azure_configured": not AZURE_CLIENT_ID.startswith("HIER_"),
                "login_active": self.login_active,
            },
            "status": self.status_text,
            "progress": self.progress,
            "is_launching": self.is_launching,
            "active_mods_count": active_count,
            "total_mods_count": len(files),
            "catalog": self._catalog_status(ver),
            "files": files,
            "servers": SERVERS,
            "logs": self.logs[-80:],
            "paths": {
                "profile": str(self.get_profile_dir(ver)),
                "mc": str(MC_DIR),
            },
        }

    # ==========================================
    # MODRINTH DOWNLOADER (LOCKED & ATOMAR)
    # ==========================================
    def _download_project_internal(self, project_id, mc_ver, mods_dir, visited=None, is_root=True):
        if visited is None:
            visited = set()
        if project_id in visited:
            return [], []
        visited.add(project_id)

        params = {"loaders": '["fabric"]', "game_versions": json.dumps([mc_ver])}
        r = requests.get(f"{MODRINTH_API}/project/{project_id}/version", params=params, headers=HTTP_HEADERS, timeout=15)
        r.raise_for_status()
        versions = r.json()
        if not versions:
            return [], []

        ver_obj = versions[0]
        files = ver_obj.get("files", [])
        if not files:
            return [], []

        primary = next((f for f in files if f.get("primary")), files[0])
        filename = primary["filename"]
        dest = mods_dir / filename
        disabled_dest = mods_dir / f"{filename}.disabled"

        with self.download_lock:
            if disabled_dest.exists() and not dest.exists():
                disabled_dest.rename(dest)
            elif not dest.exists():
                dl = requests.get(primary["url"], headers=HTTP_HEADERS, timeout=45)
                dl.raise_for_status()
                tmp = mods_dir / f".{filename}.{uuid.uuid4().hex[:6]}.tmp"
                tmp.write_bytes(dl.content)
                os.replace(tmp, dest)

        root_files = [filename] if is_root else []
        dep_files = [] if is_root else [filename]

        for dep in ver_obj.get("dependencies", []):
            if dep.get("dependency_type") == "required" and dep.get("project_id"):
                rf, df = self._download_project_internal(
                    dep["project_id"], mc_ver, mods_dir, visited=visited, is_root=False
                )
                dep_files.extend(rf)
                dep_files.extend(df)

        return root_files, dep_files

    def toggle_catalog_mod(self, slug, target_enabled):
        ver = self.settings["version"]
        mods_dir = self.get_mods_dir(ver)
        meta = self._load_meta(ver)
        entry = meta.get(slug, {"files": [], "deps": []})

        if slug in self.busy_slugs:
            return {"ok": False, "message": "Mod wird gerade bearbeitet..."}

        self.busy_slugs.add(slug)
        try:
            if not target_enabled:
                changed = False
                for fname in entry.get("files", []):
                    p = mods_dir / fname
                    if p.exists():
                        p.rename(mods_dir / f"{fname}.disabled")
                        changed = True
                if not changed:
                    key = slug.replace("-", "")
                    for p in list(mods_dir.iterdir()):
                        if p.is_file() and p.name.endswith(".jar") and key in p.name.lower().replace("-", "").replace("_", ""):
                            p.rename(mods_dir / f"{p.name}.disabled")
                            changed = True
                self.log(f"Mod deaktiviert: {slug} ({ver})")
                return {"ok": True, "message": f"{slug} deaktiviert."}

            # Aktivieren: zuerst lokal reaktivieren, falls vorhanden
            reactivated = False
            for fname in entry.get("files", []):
                p_en = mods_dir / fname
                p_dis = mods_dir / f"{fname}.disabled"
                if p_dis.exists() and not p_en.exists():
                    p_dis.rename(p_en)
                    reactivated = True
                elif p_en.exists():
                    reactivated = True

            # Sicherstellen, dass Abhängigkeiten (z. B. MaLiLib / Fabric API) aktiv sind
            for df in entry.get("deps", []):
                d_en = mods_dir / df
                d_dis = mods_dir / f"{df}.disabled"
                if d_dis.exists() and not d_en.exists():
                    d_dis.rename(d_en)

            if reactivated:
                self.log(f"Mod aktiviert: {slug} ({ver})")
                return {"ok": True, "message": f"{slug} aktiviert!"}

            # Sonst frisch von Modrinth inkl. Dependencies laden
            self.set_status(f"Lade {slug} (+ Abhängigkeiten) für Fabric {ver}...")
            root_files, dep_files = self._download_project_internal(slug, ver, mods_dir)
            if not root_files:
                msg = f"{slug} ist auf Modrinth noch nicht für Fabric {ver} verfügbar."
                self.log(msg)
                self.set_status(msg)
                return {"ok": False, "message": msg}

            meta[slug] = {
                "files": sorted(set(root_files)),
                "deps": sorted(set(dep_files)),
            }
            self._save_meta(meta, ver)
            msg = f"{slug} installiert & aktiviert ({ver})!"
            self.log(msg)
            self.set_status(msg, 1.0)
            return {"ok": True, "message": msg}
        except Exception as exc:
            msg = f"Fehler bei {slug}: {exc}"
            self.log(msg)
            return {"ok": False, "message": msg}
        finally:
            self.busy_slugs.discard(slug)

    def apply_preset(self, preset_name):
        ver = self.settings["version"]
        mods_dir = self.get_mods_dir(ver)
        if preset_name == "clear":
            for p in list(mods_dir.iterdir()):
                if p.is_file() and p.name.endswith(".jar"):
                    p.rename(mods_dir / f"{p.name}.disabled")
            self.log(f"Alle Mods für {ver} deaktiviert.")
            self.set_status(f"Alle Mods für {ver} deaktiviert.", 0.0)
            return {"ok": True, "message": "Alle Mods deaktiviert."}

        slugs = PRESETS.get(preset_name, [])
        if not slugs:
            return {"ok": False, "message": "Unbekanntes Preset."}

        self.set_status(f"Installiere Preset '{preset_name.upper()}' für {ver}...", 0.15)
        ok_count = 0
        missing = []

        def _work(s):
            res = self.toggle_catalog_mod(s, True)
            return s, res

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for i, (s, res) in enumerate(pool.map(_work, slugs), start=1):
                if res.get("ok"):
                    ok_count += 1
                else:
                    missing.append(s)
                self.set_status(f"Preset '{preset_name.upper()}': {i}/{len(slugs)} Mods...", i / len(slugs))

        msg = f"Preset '{preset_name.upper()}' aktiv ({ok_count}/{len(slugs)} Mods für {ver})."
        if missing:
            msg += f" Nicht verfügbar für {ver}: {', '.join(missing)}"
        self.set_status(msg, 1.0)
        self.log(msg)
        return {"ok": True, "message": msg}

    def toggle_file(self, filename):
        ver = self.settings["version"]
        p = self.get_mods_dir(ver) / filename
        if not p.exists():
            return {"ok": False, "message": "Datei nicht gefunden."}
        if p.name.endswith(".jar"):
            p.rename(p.with_name(p.name + ".disabled"))
        elif p.name.endswith(".jar.disabled"):
            p.rename(p.with_name(p.name[:-len(".disabled")]))
        return {"ok": True}

    def delete_file(self, filename):
        ver = self.settings["version"]
        p = self.get_mods_dir(ver) / filename
        if p.exists():
            p.unlink()
            self.log(f"Mod gelöscht: {filename}")
        return {"ok": True}

    def import_jar_files(self):
        if not self.window:
            return {"ok": False, "message": "Fenster nicht bereit."}
        try:
            dialog_type = getattr(getattr(webview, "FileDialog", webview), "OPEN", getattr(webview, "OPEN_DIALOG", 10))
            paths = self.window.create_file_dialog(
                dialog_type,
                allow_multiple=True,
                file_types=("Minecraft Mods (*.jar)",),
            )
            if not paths:
                return {"ok": True, "added": 0, "message": "Abgebrochen."}
            mods_dir = self.get_mods_dir()
            added = 0
            for src in paths:
                src_p = Path(src)
                if src_p.exists() and src_p.suffix.lower() == ".jar":
                    shutil.copy2(src_p, mods_dir / src_p.name)
                    added += 1
            self.log(f"{added} eigene .jar-Mod(s) importiert.")
            return {"ok": True, "added": added, "message": f"{added} Mod(s) hinzugefügt!"}
        except Exception as exc:
            return {"ok": False, "message": f"Import-Fehler: {exc}"}

    def search_modrinth(self, query):
        ver = self.settings["version"]
        facets = [["project_type:mod"], ["categories:fabric"], [f"versions:{ver}"]]
        params = {
            "query": query.strip(),
            "facets": json.dumps(facets),
            "limit": 18,
            "index": "relevance" if query.strip() else "downloads",
        }
        r = requests.get(f"{MODRINTH_API}/search", params=params, headers=HTTP_HEADERS, timeout=15)
        r.raise_for_status()
        hits = r.json().get("hits", [])
        return {
            "ok": True,
            "version": ver,
            "hits": [
                {
                    "id": h["project_id"],
                    "slug": h.get("slug", h["project_id"]),
                    "title": h["title"],
                    "desc": h.get("description", ""),
                    "downloads": h.get("downloads", 0),
                    "icon": h.get("icon_url", ""),
                }
                for h in hits
            ],
        }

    def install_modrinth_id(self, project_id, title):
        ver = self.settings["version"]
        mods_dir = self.get_mods_dir(ver)
        try:
            self.set_status(f"Lade {title} von Modrinth ({ver})...", 0.35)
            rf, df = self._download_project_internal(project_id, ver, mods_dir)
            if not rf:
                return {"ok": False, "message": f"{title} ist nicht für Fabric {ver} verfügbar."}
            meta = self._load_meta(ver)
            meta[project_id] = {"files": sorted(set(rf)), "deps": sorted(set(df))}
            self._save_meta(meta, ver)
            msg = f"{title} installiert (+{len(df)} Abhängigkeit(en))!"
            self.log(msg)
            self.set_status(msg, 1.0)
            return {"ok": True, "message": msg}
        except Exception as exc:
            return {"ok": False, "message": f"Download-Fehler: {exc}"}

    # ==========================================
    # LIVE SERVER PING
    # ==========================================
    def get_server_statuses(self):
        now = time.time()
        if now - self.server_cache["ts"] < 45 and self.server_cache["data"]:
            return {"ok": True, "servers": self.server_cache["data"]}

        def ping_one(srv):
            info = {**srv, "online": False, "players": 0, "max": 0}
            try:
                r = requests.get(f"https://api.mcsrvstat.us/3/{srv['ip']}", headers=HTTP_HEADERS, timeout=5)
                if r.ok:
                    d = r.json()
                    info["online"] = bool(d.get("online"))
                    p = d.get("players", {})
                    info["players"] = int(p.get("online", 0))
                    info["max"] = int(p.get("max", 0))
            except Exception:
                pass
            return info

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            data = list(pool.map(ping_one, SERVERS))

        self.server_cache = {"ts": now, "data": data}
        return {"ok": True, "servers": data}

    # ==========================================
    # MICROSOFT LOGIN (OHNE ENDLOSSCHLEIFE)
    # ==========================================
    def _restore_saved_account(self):
        if not ACCOUNT_FILE.exists() or AZURE_CLIENT_ID.startswith("HIER_"):
            return
        try:
            saved = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))
            rt = saved.get("refresh_token")
            if not rt:
                return
            import minecraft_launcher_lib as mclib
            data = mclib.microsoft_account.complete_refresh(AZURE_CLIENT_ID, None, REDIRECT_URL, rt)
            self.account_data = data
            ACCOUNT_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
            self.log(f"Microsoft-Sitzung wiederhergestellt: {data['name']}")
            self.set_status(f"Willkommen zurück, {data['name']}!")
        except Exception:
            self.log("Gespeicherte Microsoft-Sitzung abgelaufen — bitte neu anmelden.")

    def logout(self):
        self.account_data = None
        if ACCOUNT_FILE.exists():
            ACCOUNT_FILE.unlink(missing_ok=True)
        self.log("Ausgeloggt.")
        return {"ok": True, "message": "Erfolgreich ausgeloggt."}

    def start_microsoft_login(self):
        if AZURE_CLIENT_ID.startswith("HIER_"):
            return {
                "ok": False,
                "message": "Trage zuerst deine kostenlose Microsoft Azure Client-ID in main.py ein (oder aktiviere den Offline-Testmodus).",
            }
        if self.login_active:
            return {"ok": False, "message": "Login läuft bereits im Browser."}

        self.login_active = True
        threading.Thread(target=self._microsoft_login_worker, daemon=True).start()
        return {"ok": True, "message": "Browser wird geöffnet..."}

    def _microsoft_login_worker(self):
        server = None
        try:
            import minecraft_launcher_lib as mclib

            login_url, state, code_verifier = mclib.microsoft_account.get_secure_login_data(
                AZURE_CLIENT_ID, REDIRECT_URL
            )
            received = {"url": None}

            class ReusableHTTPServer(HTTPServer):
                allow_reuse_address = True

            class CallbackHandler(BaseHTTPRequestHandler):
                def do_GET(self):
                    if self.path.startswith("/callback"):
                        received["url"] = f"http://127.0.0.1:8080{self.path}"
                        self.send_response(200)
                        self.send_header("Content-type", "text/html; charset=utf-8")
                        self.end_headers()
                        self.wfile.write(
                            b"<html><body style='background:#05070e;color:#e2e8f0;font-family:Segoe UI,sans-serif;text-align:center;padding-top:90px;'>"
                            b"<h1 style='color:#38bdf8;'>GameFusion Client Login OK!</h1>"
                            b"<p>Du kannst diesen Tab schliessen und direkt loszocken.</p></body></html>"
                        )

                def log_message(self, format, *args):
                    pass

            server = ReusableHTTPServer(("127.0.0.1", 8080), CallbackHandler)
            server.timeout = 2
            webbrowser.open(login_url)
            self.set_status("Warte auf Microsoft-Login im Browser...")

            deadline = time.time() + 180
            while received["url"] is None and time.time() < deadline:
                server.handle_request()

            if not received["url"]:
                raise TimeoutError("Microsoft-Login hat nach 3 Minuten abgebrochen.")

            auth_code = mclib.microsoft_account.parse_auth_code_url(received["url"], state)
            login_data = mclib.microsoft_account.complete_login(
                AZURE_CLIENT_ID, None, REDIRECT_URL, auth_code, code_verifier
            )
            self.account_data = login_data
            ACCOUNT_FILE.write_text(json.dumps(login_data, indent=2), encoding="utf-8")
            self.log(f"Angemeldet als {login_data['name']}!")
            self.set_status(f"Angemeldet als {login_data['name']}!")
        except Exception as exc:
            self.log(f"Login-Fehler: {exc}")
            self.set_status(f"Login fehlgeschlagen: {exc}")
        finally:
            if server:
                try:
                    server.server_close()
                except Exception:
                    pass
            self.login_active = False

    # ==========================================
    # FAST-LAUNCH ENGINE + LIVE-LOG-WATCHER
    # ==========================================
    def start_launch(self, server_ip=None):
        if self.is_launching:
            return {"ok": False, "message": "Minecraft wird bereits gestartet..."}
        if not self.account_data and not self.settings["offline"]:
            return {
                "ok": False,
                "message": "Bitte melde dich mit Microsoft an oder aktiviere den Singleplayer-Testmodus.",
            }
        self.is_launching = True
        self.progress = 0.05
        threading.Thread(target=self._launch_worker, args=(server_ip,), daemon=True).start()
        return {"ok": True, "message": "Startvorgang läuft..."}

    def _launch_worker(self, server_ip):
        try:
            import minecraft_launcher_lib as mclib

            mc_ver = self.settings["version"]
            use_fabric = bool(self.settings["fabric"])
            ram_gb = int(self.settings["ram"])
            profile_dir = self.get_profile_dir(mc_ver)
            mc_dir_str = str(MC_DIR)

            callback = {
                "setStatus": lambda text: self.set_status(text),
                "setProgress": lambda val: self.set_status(self.status_text, val / max(1, self.max_progress)),
                "setMax": lambda val: setattr(self, "max_progress", max(1, val)),
            }

            try:
                installed_ids = [v["id"] for v in mclib.utils.get_installed_versions(mc_dir_str)]
            except Exception:
                installed_ids = []

            if use_fabric:
                local_fabric = [
                    vid for vid in installed_ids
                    if vid.startswith("fabric-loader-") and vid.endswith(f"-{mc_ver}")
                ]
                vanilla_json = MC_DIR / "versions" / mc_ver / f"{mc_ver}.json"
                if local_fabric and vanilla_json.exists():
                    target_version = sorted(local_fabric)[-1]
                    self.set_status(f"Fast-Cache aktiv: {target_version}", 0.8)
                    self.log(f"Fast-Cache Treffer: {target_version}")
                else:
                    self.set_status(f"Installiere Fabric & Basis für {mc_ver} (einmalig)...", 0.15)
                    self.log(f"Installiere Fabric für {mc_ver}...")
                    loader_ver = mclib.fabric.get_latest_loader_version()
                    target_version = f"fabric-loader-{loader_ver}-{mc_ver}"
                    mclib.fabric.install_fabric(mc_ver, mc_dir_str, loader_version=loader_ver, callback=callback)
            else:
                target_version = mc_ver
                if target_version not in installed_ids:
                    self.set_status(f"Installiere Minecraft {mc_ver}...", 0.15)
                    mclib.install.install_minecraft_version(mc_ver, mc_dir_str, callback=callback)

            if self.account_data and not self.settings["offline"]:
                username = self.account_data["name"]
                user_uuid = self.account_data["id"]
                token = self.account_data["access_token"]
            else:
                username = (self.settings.get("offline_name") or "GameFusion_YT").strip() or "GameFusion_YT"
                user_uuid = str(uuid.uuid3(uuid.NAMESPACE_DNS, username))
                token = "0"

            jvm_args = [f"-Xmx{ram_gb}G", f"-Xms{min(ram_gb, 2)}G"]
            if self.settings.get("fast_jvm", True):
                jvm_args.extend([
                    "-XX:+UseG1GC",
                    "-XX:+ParallelRefProcEnabled",
                    "-XX:MaxGCPauseMillis=200",
                    "-XX:+UnlockExperimentalVMOptions",
                    "-XX:+DisableExplicitGC",
                    "-XX:G1NewSizePercent=30",
                    "-XX:G1MaxNewSizePercent=40",
                    "-XX:G1HeapRegionSize=8M",
                    "-XX:G1ReservePercent=20",
                    "-XX:InitiatingHeapOccupancyPercent=15",
                ])

            options = {
                "username": username,
                "uuid": user_uuid,
                "token": token,
                "launcherName": APP_NAME,
                "launcherVersion": APP_VERSION,
                "gameDirectory": str(profile_dir),
                "jvmArguments": jvm_args,
            }

            if server_ip and not self.settings["offline"]:
                options["quickPlayMultiplayer"] = server_ip

            command = mclib.command.get_minecraft_command(target_version, mc_dir_str, options)
            if "--gameDir" in command:
                idx = command.index("--gameDir")
                if idx + 1 < len(command):
                    command[idx + 1] = str(profile_dir)

            self.set_status(f"Starte {target_version} ({username})...", 1.0)
            self.log(f"Starte Prozess: {target_version} | RAM: {ram_gb}G | Ordner: {profile_dir}")

            creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            proc = subprocess.Popen(
                command,
                cwd=str(profile_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=creation_flags,
            )

            threading.Thread(target=self._watch_game_process, args=(proc, target_version), daemon=True).start()
            self.set_status(f"Minecraft ({target_version}) läuft!", 1.0)
        except Exception as exc:
            self.log(f"STARTFEHLER: {exc}")
            self.set_status(f"Startfehler: {exc}", 0.0)
        finally:
            self.is_launching = False

    def _watch_game_process(self, proc, version_name):
        try:
            for line in iter(proc.stdout.readline, ""):
                cleaned = line.strip()
                if cleaned:
                    self.log(cleaned)
            code = proc.wait()
            if code != 0:
                self.log(f"Minecraft beendet mit Fehlercode {code} — prüfe die Konsole (z. B. fehlende Fabric API oder inkompatible Mod).")
                self.set_status(f"Minecraft Crash (Code {code}) — Details im Tab 'Konsole'!", 0.0)
            else:
                self.log(f"Minecraft ({version_name}) sauber beendet.")
                self.set_status("Bereit zum Starten.", 0.0)
        except Exception as exc:
            self.log(f"Watcher-Fehler: {exc}")

    def open_folder(self, kind):
        ver = self.settings["version"]
        p = self.get_profile_dir(ver)
        mapping = {
            "mods": p / "mods",
            "resourcepacks": p / "resourcepacks",
            "schematics": p / "schematics",
            "screenshots": p / "screenshots",
            "profile": p,
        }
        target = mapping.get(kind, p)
        target.mkdir(parents=True, exist_ok=True)
        os.startfile(target)
        return {"ok": True}


# ==========================================
# CYBER / NORISK-LEVEL HTML5 + CSS3 + JS UI
# ==========================================
HTML_UI = r"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>GameFusion Client</title>
<style>
  :root {
    --bg: #05070e;
    --panel: rgba(13, 19, 36, 0.72);
    --panel-strong: rgba(16, 24, 46, 0.9);
    --border: rgba(148, 163, 184, 0.14);
    --cyan: #00f0ff;
    --blue: #2563eb;
    --purple: #8b5cf6;
    --green: #22c55e;
    --red: #ef4444;
    --text: #f1f5f9;
    --muted: #94a3b8;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; user-select: none; }
  body {
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    background: var(--bg);
    color: var(--text);
    height: 100vh;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    position: relative;
  }

  /* Animierter Cyber-Aurora Hintergrund */
  .bg-fx {
    position: fixed; inset: 0; z-index: 0; pointer-events: none; overflow: hidden;
    background:
      radial-gradient(circle at 12% 18%, rgba(0, 240, 255, 0.16), transparent 40%),
      radial-gradient(circle at 86% 20%, rgba(139, 92, 246, 0.22), transparent 44%),
      radial-gradient(circle at 55% 92%, rgba(37, 99, 235, 0.18), transparent 45%),
      #05070e;
  }
  .bg-grid {
    position: fixed; inset: 0; z-index: 0; pointer-events: none;
    background-image:
      linear-gradient(rgba(56, 189, 248, 0.04) 1px, transparent 1px),
      linear-gradient(90deg, rgba(56, 189, 248, 0.04) 1px, transparent 1px);
    background-size: 38px 38px;
    mask-image: radial-gradient(ellipse at center, black 45%, transparent 90%);
  }
  .orb {
    position: absolute; border-radius: 50%; filter: blur(80px); opacity: 0.35;
    animation: floatOrb 14s ease-in-out infinite alternate;
  }
  .orb1 { width: 320px; height: 320px; background: #00f0ff; top: -110px; left: 16%; }
  .orb2 { width: 360px; height: 360px; background: #8b5cf6; bottom: -130px; right: 10%; animation-delay: -5s; }
  @keyframes floatOrb {
    0% { transform: translate(0, 0) scale(1); }
    100% { transform: translate(40px, 28px) scale(1.12); }
  }

  /* Custom Frameless Topbar */
  .topbar {
    position: relative; z-index: 10; height: 42px;
    background: rgba(8, 12, 24, 0.85);
    backdrop-filter: blur(18px);
    border-bottom: 1px solid var(--border);
    display: flex; align-items: center; justify-content: space-between;
    padding: 0 14px 0 18px;
  }
  .brand-mini { display: flex; align-items: center; gap: 10px; font-weight: 800; letter-spacing: 1.4px; font-size: 13px; }
  .brand-dot {
    width: 10px; height: 10px; border-radius: 50%;
    background: linear-gradient(135deg, var(--cyan), var(--purple));
    box-shadow: 0 0 14px var(--cyan);
  }
  .ver-pill {
    font-size: 10px; font-weight: 700; padding: 2px 8px; border-radius: 999px;
    background: rgba(0, 240, 255, 0.12); color: var(--cyan); border: 1px solid rgba(0, 240, 255, 0.3);
  }
  .win-btns { display: flex; gap: 6px; }
  .win-btn {
    width: 30px; height: 26px; border: none; border-radius: 7px;
    background: rgba(255,255,255,0.05); color: var(--muted); cursor: pointer;
    font-size: 13px; font-weight: 700; transition: 0.15s;
  }
  .win-btn:hover { background: rgba(255,255,255,0.14); color: #fff; }
  .win-btn.close:hover { background: var(--red); color: #fff; }

  /* Haupt-Layout */
  .shell {
    position: relative; z-index: 5; flex: 1; display: flex; overflow: hidden;
  }

  /* Sidebar */
  .sidebar {
    width: 248px; background: rgba(9, 14, 28, 0.78); backdrop-filter: blur(20px);
    border-right: 1px solid var(--border); padding: 18px 14px;
    display: flex; flex-direction: column; gap: 14px;
  }
  .profile-card {
    background: linear-gradient(145deg, rgba(20, 31, 61, 0.85), rgba(11, 17, 34, 0.9));
    border: 1px solid rgba(56, 189, 248, 0.25);
    border-radius: 16px; padding: 14px;
    box-shadow: 0 8px 30px rgba(0, 0, 0, 0.35);
  }
  .profile-row { display: flex; align-items: center; gap: 12px; margin-bottom: 12px; }
  .avatar {
    width: 44px; height: 44px; border-radius: 11px;
    border: 2px solid var(--cyan); box-shadow: 0 0 16px rgba(0, 240, 255, 0.35);
    background: #0f172a; object-fit: cover;
  }
  .p-name { font-weight: 800; font-size: 14px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 145px; }
  .p-sub { font-size: 11px; color: var(--cyan); font-weight: 600; }

  .nav { display: flex; flex-direction: column; gap: 6px; }
  .nav-btn {
    display: flex; align-items: center; justify-content: space-between;
    padding: 11px 14px; border-radius: 12px; border: 1px solid transparent;
    background: transparent; color: #cbd5e1; font-weight: 700; font-size: 13.5px;
    cursor: pointer; transition: all 0.18s ease; text-align: left;
  }
  .nav-btn:hover { background: rgba(255,255,255,0.06); color: #fff; transform: translateX(3px); }
  .nav-btn.active {
    background: linear-gradient(90deg, rgba(0, 240, 255, 0.18), rgba(139, 92, 246, 0.22));
    border-color: rgba(0, 240, 255, 0.45);
    color: #fff;
    box-shadow: 0 0 22px rgba(0, 240, 255, 0.14);
  }
  .badge {
    font-size: 11px; font-weight: 800; padding: 2px 8px; border-radius: 999px;
    background: rgba(0, 240, 255, 0.18); color: var(--cyan);
  }

  .side-footer {
    margin-top: auto; background: rgba(15, 23, 42, 0.65); border: 1px solid var(--border);
    border-radius: 14px; padding: 12px; display: flex; flex-direction: column; gap: 8px;
  }
  .side-link {
    width: 100%; padding: 8px 10px; border-radius: 9px; border: 1px solid var(--border);
    background: rgba(255,255,255,0.04); color: var(--muted); font-size: 12px; font-weight: 700;
    cursor: pointer; transition: 0.16s;
  }
  .side-link:hover { border-color: var(--cyan); color: #fff; background: rgba(0, 240, 255, 0.1); }

  /* Main Area */
  .main { flex: 1; overflow-y: auto; padding: 22px 26px; display: flex; flex-direction: column; gap: 18px; }
  .main::-webkit-scrollbar { width: 7px; }
  .main::-webkit-scrollbar-thumb { background: rgba(148,163,184,0.25); border-radius: 99px; }
  .tab { display: none; flex-direction: column; gap: 16px; animation: fadeIn 0.2s ease; }
  .tab.active { display: flex; }
  @keyframes fadeIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }

  /* Buttons */
  .btn {
    border: none; border-radius: 10px; padding: 9px 15px; font-weight: 700; font-size: 12.5px;
    cursor: pointer; transition: all 0.18s; display: inline-flex; align-items: center; justify-content: center; gap: 7px;
  }
  .btn-primary {
    background: linear-gradient(135deg, #0284c7, #7c3aed); color: #fff;
    box-shadow: 0 4px 18px rgba(56, 189, 248, 0.25);
  }
  .btn-primary:hover { filter: brightness(1.15); transform: translateY(-1px); }
  .btn-ghost {
    background: rgba(255,255,255,0.06); color: #e2e8f0; border: 1px solid var(--border);
  }
  .btn-ghost:hover { border-color: rgba(0, 240, 255, 0.5); background: rgba(0, 240, 255, 0.12); color: #fff; }
  .btn-danger { background: rgba(239, 68, 68, 0.18); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.35); }
  .btn-danger:hover { background: var(--red); color: #fff; }
  .btn:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }

  /* Hero Card (Home) */
  .hero {
    position: relative; overflow: hidden; border-radius: 22px; padding: 26px 28px;
    background: linear-gradient(130deg, rgba(13, 25, 56, 0.92) 0%, rgba(28, 16, 61, 0.88) 55%, rgba(7, 36, 56, 0.92) 100%);
    border: 1px solid rgba(0, 240, 255, 0.35);
    box-shadow: 0 18px 50px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255,255,255,0.12);
  }
  .hero-tag {
    display: inline-block; font-size: 11px; font-weight: 800; letter-spacing: 1.5px;
    color: var(--cyan); background: rgba(0, 240, 255, 0.12); border: 1px solid rgba(0, 240, 255, 0.3);
    padding: 4px 10px; border-radius: 999px; margin-bottom: 10px;
  }
  .hero h1 {
    font-size: 30px; font-weight: 900; letter-spacing: -0.4px; margin-bottom: 6px;
    background: linear-gradient(90deg, #ffffff, #7dd3fc, #c4b5fd);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
  }
  .hero p { color: #cbd5e1; font-size: 13.5px; max-width: 600px; margin-bottom: 18px; }
  .hero-actions { display: flex; flex-wrap: wrap; gap: 10px; }

  /* Quick Stats / Controls */
  .glass-card {
    background: var(--panel); backdrop-filter: blur(16px);
    border: 1px solid var(--border); border-radius: 18px; padding: 18px 20px;
  }
  .controls-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
  .ctrl-box {
    background: rgba(8, 13, 27, 0.72); border: 1px solid var(--border);
    border-radius: 14px; padding: 12px 14px; display: flex; flex-direction: column; gap: 6px;
  }
  .ctrl-label { font-size: 11px; font-weight: 700; color: var(--muted); text-transform: uppercase; letter-spacing: 0.7px; }
  select, input[type="text"] {
    background: rgba(15, 23, 42, 0.95); color: #fff; border: 1px solid rgba(148,163,184,0.25);
    border-radius: 9px; padding: 8px 10px; font-size: 13px; font-weight: 700; outline: none;
  }
  select:focus, input[type="text"]:focus { border-color: var(--cyan); box-shadow: 0 0 0 2px rgba(0,240,255,0.2); }

  /* Quick Folders */
  .folder-bar { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between; }
  .folder-btns { display: flex; flex-wrap: wrap; gap: 8px; }

  /* Massive Glowing PLAY Bar */
  .launch-dock {
    margin-top: auto;
    background: rgba(10, 16, 33, 0.92); backdrop-filter: blur(20px);
    border: 1px solid rgba(0, 240, 255, 0.25); border-radius: 20px; padding: 16px 20px;
    display: flex; flex-direction: column; gap: 12px;
  }
  .status-row { display: flex; justify-content: space-between; align-items: center; font-size: 12.5px; color: #cbd5e1; }
  .prog-track { height: 8px; border-radius: 99px; background: rgba(255,255,255,0.08); overflow: hidden; }
  .prog-fill {
    height: 100%; width: 0%; border-radius: 99px;
    background: linear-gradient(90deg, var(--cyan), var(--purple));
    box-shadow: 0 0 16px var(--cyan); transition: width 0.25s ease;
  }
  .play-btn {
    position: relative; overflow: hidden; width: 100%; height: 58px; border: none; border-radius: 14px;
    background: linear-gradient(90deg, #00c6ff 0%, #2563eb 50%, #8b5cf6 100%);
    background-size: 200% auto;
    color: #fff; font-size: 19px; font-weight: 900; letter-spacing: 1.6px; cursor: pointer;
    box-shadow: 0 0 32px rgba(0, 198, 255, 0.38);
    transition: all 0.25s ease;
  }
  .play-btn:hover { background-position: right center; transform: translateY(-2px); box-shadow: 0 0 42px rgba(139, 92, 246, 0.55); }
  .play-btn:disabled { opacity: 0.6; cursor: not-allowed; transform: none; }

  /* Mod-Hub Grid (NoRisk-Style) */
  .section-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; }
  .section-title { font-size: 22px; font-weight: 900; }
  .cat-pills { display: flex; gap: 8px; flex-wrap: wrap; }
  .pill {
    padding: 7px 14px; border-radius: 999px; border: 1px solid var(--border);
    background: rgba(255,255,255,0.04); color: var(--muted); font-weight: 700; font-size: 12px;
    cursor: pointer; transition: 0.16s;
  }
  .pill:hover { color: #fff; border-color: rgba(0,240,255,0.4); }
  .pill.active {
    background: linear-gradient(135deg, rgba(0,240,255,0.2), rgba(139,92,246,0.28));
    color: #fff; border-color: var(--cyan);
  }
  .mod-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(235px, 1fr)); gap: 12px; }
  .mod-card {
    background: rgba(13, 20, 38, 0.84); border: 1px solid var(--border);
    border-radius: 16px; padding: 15px; display: flex; flex-direction: column; gap: 10px;
    transition: all 0.2s ease; position: relative;
  }
  .mod-card:hover { transform: translateY(-3px); border-color: rgba(56, 189, 248, 0.45); }
  .mod-card.enabled {
    background: linear-gradient(155deg, rgba(14, 34, 62, 0.92), rgba(26, 20, 58, 0.9));
    border-color: rgba(0, 240, 255, 0.65);
    box-shadow: 0 0 24px rgba(0, 240, 255, 0.14);
  }
  .mod-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
  .mod-name { font-size: 15px; font-weight: 800; }
  .mod-tag {
    font-size: 10px; font-weight: 800; padding: 2px 7px; border-radius: 6px;
    background: rgba(139, 92, 246, 0.24); color: #ddd6fe; letter-spacing: 0.6px;
  }
  .mod-card.enabled .mod-tag { background: rgba(0, 240, 255, 0.2); color: var(--cyan); }
  .mod-desc { font-size: 12px; color: var(--muted); line-height: 1.4; flex: 1; }
  .mod-foot { display: flex; align-items: center; justify-content: space-between; margin-top: 4px; }
  .mod-state { font-size: 11px; font-weight: 700; color: var(--muted); }
  .mod-card.enabled .mod-state { color: var(--green); }

  /* Neon Toggle Switch */
  .switch { position: relative; display: inline-block; width: 46px; height: 24px; }
  .switch input { opacity: 0; width: 0; height: 0; }
  .slider {
    position: absolute; inset: 0; cursor: pointer; border-radius: 99px;
    background: #1e293b; border: 1px solid rgba(255,255,255,0.12); transition: 0.22s;
  }
  .slider:before {
    content: ""; position: absolute; width: 18px; height: 18px; left: 2px; top: 2px;
    border-radius: 50%; background: #94a3b8; transition: 0.22s;
  }
  .switch input:checked + .slider {
    background: linear-gradient(90deg, var(--cyan), var(--purple)); border-color: transparent;
    box-shadow: 0 0 14px rgba(0, 240, 255, 0.45);
  }
  .switch input:checked + .slider:before { transform: translateX(22px); background: #fff; }

  /* Listen (Store, Eigene Mods, Server) */
  .list-stack { display: flex; flex-direction: column; gap: 9px; }
  .list-row {
    background: rgba(13, 20, 38, 0.84); border: 1px solid var(--border);
    border-radius: 14px; padding: 13px 16px; display: flex; align-items: center; justify-content: space-between; gap: 14px;
  }
  .row-left { display: flex; align-items: center; gap: 12px; min-width: 0; flex: 1; }
  .mod-icon { width: 38px; height: 38px; border-radius: 10px; background: #1e293b; object-fit: cover; flex-shrink: 0; }
  .row-title { font-weight: 800; font-size: 14px; }
  .row-sub { font-size: 12px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 520px; }

  .srv-dot { width: 10px; height: 10px; border-radius: 50%; background: #475569; flex-shrink: 0; }
  .srv-dot.online { background: var(--green); box-shadow: 0 0 12px var(--green); }

  /* Konsole */
  .console-box {
    background: #03050a; border: 1px solid rgba(56,189,248,0.25); border-radius: 14px;
    padding: 14px; font-family: 'Cascadia Code', Consolas, monospace; font-size: 12px;
    color: #93c5fd; height: 420px; overflow-y: auto; user-select: text; line-height: 1.5;
  }

  /* Toast */
  .toast {
    position: fixed; bottom: 22px; right: 24px; z-index: 99;
    background: rgba(15, 23, 42, 0.96); border: 1px solid var(--cyan);
    color: #fff; padding: 12px 18px; border-radius: 12px; font-size: 13px; font-weight: 700;
    box-shadow: 0 10px 30px rgba(0,0,0,0.5), 0 0 20px rgba(0,240,255,0.2);
    opacity: 0; transform: translateY(14px); pointer-events: none; transition: 0.25s;
  }
  .toast.show { opacity: 1; transform: translateY(0); }

  .search-wrap { display: flex; gap: 10px; }
  .search-wrap input { flex: 1; padding: 11px 14px; }
</style>
</head>
<body>
  <div class="bg-fx"><div class="orb orb1"></div><div class="orb orb2"></div></div>
  <div class="bg-grid"></div>

  <!-- Custom Frameless Titlebar -->
  <div class="topbar pywebview-drag-region">
    <div class="brand-mini">
      <div class="brand-dot"></div>
      <span>GAMEFUSION CLIENT</span>
      <span class="ver-pill" id="topVerPill">v3.0 CYBER</span>
    </div>
    <div class="win-btns">
      <button class="win-btn" onclick="apiPost('/api/window/minimize')">—</button>
      <button class="win-btn close" onclick="apiPost('/api/window/close')">✕</button>
    </div>
  </div>

  <div class="shell">
    <!-- Sidebar -->
    <aside class="sidebar">
      <div class="profile-card">
        <div class="profile-row">
          <img id="skinAvatar" class="avatar" src="https://mc-heads.net/avatar/Steve/64" alt="Skin" />
          <div>
            <div class="p-name" id="playerName">GameFusion_YT</div>
            <div class="p-sub" id="playerMode">Singleplayer-Test</div>
          </div>
        </div>
        <button id="loginBtn" class="btn btn-primary" style="width:100%;" onclick="handleLoginClick()">Microsoft Login</button>
      </div>

      <nav class="nav">
        <button class="nav-btn active" data-tab="home" onclick="switchTab('home')"><span>▶ Spielen</span></button>
        <button class="nav-btn" data-tab="hub" onclick="switchTab('hub')"><span>🧩 Mod-Hub</span><span class="badge" id="navModBadge">0</span></button>
        <button class="nav-btn" data-tab="store" onclick="switchTab('store')"><span>⚡ Modrinth Store</span></button>
        <button class="nav-btn" data-tab="files" onclick="switchTab('files')"><span>📁 Meine .jar Mods</span></button>
        <button class="nav-btn" data-tab="servers" onclick="switchTab('servers')"><span>🌐 Server</span></button>
        <button class="nav-btn" data-tab="settings" onclick="switchTab('settings')"><span>⚙ Einstellungen</span></button>
        <button class="nav-btn" data-tab="console" onclick="switchTab('console')"><span>🖥 Konsole</span></button>
      </nav>

      <div class="side-footer">
        <button class="side-link" onclick="apiPost('/api/open_url', {url:'https://gamefusionyt.pages.dev'})">🌐 gamefusionyt.pages.dev</button>
        <button class="side-link" onclick="apiPost('/api/open_folder', {kind:'mods'})">📂 Mods-Ordner öffnen</button>
      </div>
    </aside>

    <!-- Content -->
    <main class="main">
      <!-- TAB: HOME -->
      <section id="tab-home" class="tab active">
        <div class="hero">
          <div class="hero-tag">FAST-LAUNCH ENGINE • FABRIC READY</div>
          <h1>GAMEFUSION PERFORMANCE CLIENT</h1>
          <p>Wähle im Mod-Hub genau deine Mods (Litematica, Sodium, Iris, Tweakeroo, Axiom, Flashback) per Schalter aus — blitzschneller Start mit isolierten Profilen.</p>
          <div class="hero-actions">
            <button class="btn btn-primary" onclick="switchTab('hub')">🧩 Mods auswählen (Litematica & Co.)</button>
            <button class="btn btn-ghost" onclick="launchGame('voidsmp.ipv64.net')">⚔ Direkt auf VoidSMP joinen</button>
            <button class="btn btn-ghost" onclick="applyPreset('fps')">⚡ 1-Klick FPS Pack</button>
          </div>
        </div>

        <div class="glass-card">
          <div class="controls-grid">
            <div class="ctrl-box">
              <span class="ctrl-label">Minecraft-Version</span>
              <select id="versionSelect" onchange="updateSetting('version', this.value)"></select>
            </div>
            <div class="ctrl-box">
              <span class="ctrl-label">Mod-Loader</span>
              <label style="display:flex;align-items:center;justify-content:space-between;margin-top:4px;">
                <span style="font-size:13px;font-weight:700;">Fabric Aktiv</span>
                <label class="switch"><input type="checkbox" id="fabricToggle" onchange="updateSetting('fabric', this.checked)"><span class="slider"></span></label>
              </label>
            </div>
            <div class="ctrl-box">
              <span class="ctrl-label">Fast-Load JVM</span>
              <label style="display:flex;align-items:center;justify-content:space-between;margin-top:4px;">
                <span style="font-size:13px;font-weight:700;">Turbo G1GC</span>
                <label class="switch"><input type="checkbox" id="jvmToggle" onchange="updateSetting('fast_jvm', this.checked)"><span class="slider"></span></label>
              </label>
            </div>
            <div class="ctrl-box">
              <span class="ctrl-label">Testmodus</span>
              <label style="display:flex;align-items:center;justify-content:space-between;margin-top:4px;">
                <span style="font-size:13px;font-weight:700;">Ohne Login</span>
                <label class="switch"><input type="checkbox" id="offlineToggle" onchange="updateSetting('offline', this.checked)"><span class="slider"></span></label>
              </label>
            </div>
          </div>
        </div>

        <div class="glass-card folder-bar">
          <span style="font-size:13px;font-weight:800;color:#cbd5e1;">SCHNELLZUGRIFF (<span id="folderVerLabel">1.21.11</span>)</span>
          <div class="folder-btns">
            <button class="btn btn-ghost" onclick="apiPost('/api/open_folder', {kind:'mods'})">🧩 Mods</button>
            <button class="btn btn-ghost" onclick="apiPost('/api/open_folder', {kind:'resourcepacks'})">🎨 Resourcepacks</button>
            <button class="btn btn-ghost" onclick="apiPost('/api/open_folder', {kind:'schematics'})">📐 Schematics</button>
            <button class="btn btn-ghost" onclick="apiPost('/api/open_folder', {kind:'screenshots'})">📸 Screenshots</button>
          </div>
        </div>

        <div class="launch-dock">
          <div class="status-row">
            <span id="statusText">Bereit zum Starten.</span>
            <span id="statusPct" style="color:var(--cyan);font-weight:800;">0%</span>
          </div>
          <div class="prog-track"><div class="prog-fill" id="progFill"></div></div>
          <button id="playBtn" class="play-btn" onclick="launchGame(null)">MINECRAFT STARTEN</button>
        </div>
      </section>

      <!-- TAB: MOD-HUB (NORISK-STYLE TOGGLE GRID) -->
      <section id="tab-hub" class="tab">
        <div class="section-head">
          <div>
            <div class="section-title">Mod-Hub (<span id="hubVer">1.21.11</span>)</div>
            <div style="font-size:12.5px;color:var(--muted);">Schalte genau die Mods an, die du willst — inkl. automatischem Download von MaLiLib & Fabric API.</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button class="btn btn-primary" onclick="applyPreset('fps')">⚡ FPS Preset</button>
            <button class="btn btn-ghost" onclick="applyPreset('builder')">🏗 Builder (Litematica + Axiom)</button>
            <button class="btn btn-ghost" onclick="applyPreset('pvp')">⚔ VoidSMP PvP</button>
            <button class="btn btn-danger" onclick="applyPreset('clear')">Alles aus</button>
          </div>
        </div>

        <div class="cat-pills">
          <button class="pill active" onclick="setCategory('all', this)">Alle (20)</button>
          <button class="pill" onclick="setCategory('fps', this)">⚡ FPS & Speed</button>
          <button class="pill" onclick="setCategory('build', this)">🏗 Building (Litematica, Axiom & Co.)</button>
          <button class="pill" onclick="setCategory('pvp', this)">⚔ PvP & SMP</button>
          <button class="pill" onclick="setCategory('creator', this)">🎬 Creator (Flashback, Freecam)</button>
        </div>

        <div id="modGrid" class="mod-grid"></div>
      </section>

      <!-- TAB: MODRINTH STORE -->
      <section id="tab-store" class="tab">
        <div class="section-head">
          <div class="section-title">Modrinth Live-Store</div>
          <span style="font-size:12px;color:var(--cyan);font-weight:700;">Filter: Fabric <span id="storeVer">1.21.11</span></span>
        </div>
        <div class="search-wrap">
          <input type="text" id="storeSearchInput" placeholder="Suche aus tausenden Fabric-Mods (z. B. Distant Horizons, MiniHUD, Replay, ShulkerBoxTooltip)..." onkeydown="if(event.key==='Enter') searchStore()" />
          <button class="btn btn-primary" onclick="searchStore()">Suchen</button>
        </div>
        <div id="storeResults" class="list-stack"></div>
      </section>

      <!-- TAB: MEINE .JAR MODS -->
      <section id="tab-files" class="tab">
        <div class="section-head">
          <div>
            <div class="section-title">Installierte Dateien (<span id="filesVer">1.21.11</span>)</div>
            <div style="font-size:12px;color:var(--muted);">Aktiviere, deaktiviere oder importiere eigene .jar-Mods direkt von deinem PC.</div>
          </div>
          <div style="display:flex;gap:8px;">
            <button class="btn btn-primary" onclick="importJars()">+ Eigene .jar hinzufügen</button>
            <button class="btn btn-ghost" onclick="apiPost('/api/open_folder', {kind:'mods'})">Ordner öffnen</button>
          </div>
        </div>
        <div id="filesList" class="list-stack"></div>
      </section>

      <!-- TAB: SERVER -->
      <section id="tab-servers" class="tab">
        <div class="section-head">
          <div class="section-title">Server & Live-Status</div>
          <button class="btn btn-ghost" onclick="loadServers(true)">↻ Aktualisieren</button>
        </div>
        <div id="serversList" class="list-stack"></div>
        <div class="glass-card" style="display:flex;gap:10px;align-items:center;">
          <input type="text" id="customServerIp" style="flex:1;" placeholder="Eigene Server-IP eingeben (z. B. play.server.de)..." />
          <button class="btn btn-primary" onclick="launchGame(document.getElementById('customServerIp').value.trim())">Direkt joinen ▶</button>
        </div>
      </section>

      <!-- TAB: EINSTELLUNGEN -->
      <section id="tab-settings" class="tab">
        <div class="section-title">Performance & Einstellungen</div>
        <div class="glass-card" style="display:flex;flex-direction:column;gap:16px;">
          <div>
            <div style="display:flex;justify-content:space-between;margin-bottom:8px;">
              <span style="font-weight:800;">RAM-Zuweisung (Optimal: 4–6 GB)</span>
              <span id="ramVal" style="color:var(--cyan);font-weight:900;">4 GB</span>
            </div>
            <input type="range" id="ramSlider" min="2" max="12" step="1" style="width:100%;accent-color:#00f0ff;" oninput="document.getElementById('ramVal').textContent=this.value+' GB'" onchange="updateSetting('ram', parseInt(this.value))" />
          </div>
          <div>
            <div style="font-weight:800;margin-bottom:6px;">Spielername im Singleplayer-Testmodus</div>
            <div style="display:flex;gap:10px;">
              <input type="text" id="offlineNameInput" style="flex:1;" placeholder="GameFusion_YT" />
              <button class="btn btn-primary" onclick="updateSetting('offline_name', document.getElementById('offlineNameInput').value.trim())">Speichern</button>
            </div>
          </div>
          <div style="font-size:12px;color:var(--muted);line-height:1.6;" id="pathsInfo"></div>
        </div>
      </section>

      <!-- TAB: KONSOLE -->
      <section id="tab-console" class="tab">
        <div class="section-head">
          <div class="section-title">Live-Konsole & Crash-Diagnose</div>
          <span style="font-size:12px;color:var(--muted);">Zeigt Start-Logs und eventuelle Mod-Fehler direkt an.</span>
        </div>
        <div id="consoleBox" class="console-box"></div>
      </section>
    </main>
  </div>

  <div id="toast" class="toast"></div>

<script>
let state = null;
let currentCategory = 'all';
let toastTimer = null;

function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 3400);
}

async function apiGet(url) {
  const r = await fetch(url);
  return await r.json();
}

async function apiPost(url, body = {}) {
  const r = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  return await r.json();
}

function switchTab(id) {
  document.querySelectorAll('.tab').forEach(el => el.classList.remove('active'));
  document.querySelectorAll('.nav-btn').forEach(el => el.classList.remove('active'));
  document.getElementById('tab-' + id).classList.add('active');
  document.querySelector(`.nav-btn[data-tab="${id}"]`).classList.add('active');
  if (id === 'servers') loadServers(false);
  if (id === 'store' && !document.getElementById('storeResults').innerHTML) searchStore();
}

function setCategory(cat, btn) {
  currentCategory = cat;
  document.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
  btn.classList.add('active');
  renderModHub();
}

async function refreshState() {
  try {
    state = await apiGet('/api/state');
    renderAll();
  } catch (e) {}
}

function renderAll() {
  if (!state) return;
  const s = state.settings;
  const acc = state.account;

  document.getElementById('playerName').textContent = acc.display_name;
  document.getElementById('playerMode').textContent = acc.logged_in && !s.offline ? 'Microsoft Online' : 'Testmodus (Offline)';
  const skinUrl = `https://mc-heads.net/avatar/${encodeURIComponent(acc.display_name)}/64`;
  const av = document.getElementById('skinAvatar');
  if (av.dataset.user !== acc.display_name) {
    av.dataset.user = acc.display_name;
    av.src = skinUrl;
  }

  const loginBtn = document.getElementById('loginBtn');
  if (acc.logged_in) {
    loginBtn.textContent = 'Ausloggen (' + acc.name + ')';
    loginBtn.className = 'btn btn-ghost';
  } else {
    loginBtn.textContent = acc.login_active ? 'Warte auf Browser...' : 'Microsoft Login';
    loginBtn.className = 'btn btn-primary';
  }

  // Version dropdown
  const vSel = document.getElementById('versionSelect');
  if (vSel.options.length !== state.versions.length) {
    vSel.innerHTML = state.versions.map(v => `<option value="${v}">${v}</option>`).join('');
  }
  vSel.value = s.version;

  document.getElementById('fabricToggle').checked = !!s.fabric;
  document.getElementById('jvmToggle').checked = !!s.fast_jvm;
  document.getElementById('offlineToggle').checked = !!s.offline;

  document.getElementById('navModBadge').textContent = state.active_mods_count;
  document.getElementById('folderVerLabel').textContent = s.version;
  document.getElementById('hubVer').textContent = s.version;
  document.getElementById('storeVer').textContent = s.version;
  document.getElementById('filesVer').textContent = s.version;

  document.getElementById('statusText').textContent = state.status;
  const pct = Math.round((state.progress || 0) * 100);
  document.getElementById('statusPct').textContent = pct + '%';
  document.getElementById('progFill').style.width = pct + '%';

  const playBtn = document.getElementById('playBtn');
  playBtn.disabled = !!state.is_launching;
  playBtn.textContent = state.is_launching ? 'MINECRAFT WIRD GESTARTET...' : `MINECRAFT ${s.version} STARTEN`;

  // Settings
  const ramSlider = document.getElementById('ramSlider');
  if (document.activeElement !== ramSlider) {
    ramSlider.value = s.ram;
    document.getElementById('ramVal').textContent = s.ram + ' GB';
  }
  const offIn = document.getElementById('offlineNameInput');
  if (document.activeElement !== offIn && !offIn.value) offIn.value = s.offline_name || 'GameFusion_YT';
  document.getElementById('pathsInfo').innerHTML = `<strong>Profil-Ordner:</strong> ${state.paths.profile}<br><strong>Minecraft-Basis:</strong> ${state.paths.mc}`;

  renderModHub();
  renderFiles();
  renderConsole();
}

function renderModHub() {
  if (!state) return;
  const grid = document.getElementById('modGrid');
  const items = state.catalog.filter(m => currentCategory === 'all' || m.cat === currentCategory);
  grid.innerHTML = items.map(m => `
    <div class="mod-card ${m.enabled ? 'enabled' : ''}">
      <div class="mod-top">
        <div class="mod-name">${m.name}</div>
        <span class="mod-tag">${m.tag}</span>
      </div>
      <div class="mod-desc">${m.desc}</div>
      <div class="mod-foot">
        <span class="mod-state">${m.busy ? 'Lädt...' : (m.enabled ? '● Aktiv' : (m.installed ? '○ Aus' : 'Nicht geladen'))}</span>
        <label class="switch">
          <input type="checkbox" ${m.enabled ? 'checked' : ''} ${m.busy ? 'disabled' : ''} onchange="toggleCatalogMod('${m.slug}', this.checked)">
          <span class="slider"></span>
        </label>
      </div>
    </div>
  `).join('');
}

function renderFiles() {
  if (!state) return;
  const box = document.getElementById('filesList');
  if (!state.files.length) {
    box.innerHTML = `<div class="glass-card" style="text-align:center;color:var(--muted);padding:34px;">Noch keine Mods für ${state.settings.version} im Ordner. Aktiviere Mods im <strong>Mod-Hub</strong> oder füge eigene .jar-Dateien hinzu!</div>`;
    return;
  }
  box.innerHTML = state.files.map(f => `
    <div class="list-row">
      <div class="row-left">
        <div>
          <div class="row-title" style="color:${f.enabled ? '#fff' : '#64748b'}">${f.display}</div>
          <div class="row-sub">${f.size} • ${f.enabled ? 'Aktiv' : 'Deaktiviert'}</div>
        </div>
      </div>
      <div style="display:flex;align-items:center;gap:12px;">
        <label class="switch">
          <input type="checkbox" ${f.enabled ? 'checked' : ''} onchange="toggleFile('${f.filename.replace(/'/g, "\\'")}')">
          <span class="slider"></span>
        </label>
        <button class="btn btn-danger" onclick="deleteFile('${f.filename.replace(/'/g, "\\'")}')">Löschen</button>
      </div>
    </div>
  `).join('');
}

function renderConsole() {
  if (!state) return;
  const box = document.getElementById('consoleBox');
  const text = state.logs.join('\n');
  if (box.textContent !== text) {
    box.textContent = text;
    box.scrollTop = box.scrollHeight;
  }
}

async function updateSetting(key, value) {
  state = await apiPost('/api/settings', { [key]: value });
  renderAll();
  showToast('Einstellung gespeichert.');
}

async function toggleCatalogMod(slug, enabled) {
  showToast(enabled ? `Aktiviere ${slug}...` : `Deaktiviere ${slug}...`);
  const res = await apiPost('/api/mods/toggle', { slug, enabled });
  showToast(res.message || 'Fertig!');
  await refreshState();
}

async function applyPreset(name) {
  showToast(`Wende Preset '${name.toUpperCase()}' an...`);
  const res = await apiPost('/api/mods/preset', { preset: name });
  showToast(res.message || 'Preset aktiv!');
  await refreshState();
}

async function toggleFile(filename) {
  await apiPost('/api/mods/toggle_file', { filename });
  await refreshState();
}

async function deleteFile(filename) {
  await apiPost('/api/mods/delete_file', { filename });
  showToast('Mod gelöscht.');
  await refreshState();
}

async function importJars() {
  const res = await apiPost('/api/mods/import');
  if (res.message) showToast(res.message);
  await refreshState();
}

async function searchStore() {
  const q = document.getElementById('storeSearchInput').value;
  const box = document.getElementById('storeResults');
  box.innerHTML = `<div class="glass-card" style="color:var(--muted);">Suche auf Modrinth...</div>`;
  try {
    const res = await apiPost('/api/store/search', { query: q });
    if (!res.hits || !res.hits.length) {
      box.innerHTML = `<div class="glass-card" style="color:var(--muted);">Keine Fabric-Mods für ${res.version} gefunden.</div>`;
      return;
    }
    box.innerHTML = res.hits.map(h => `
      <div class="list-row">
        <div class="row-left">
          <img class="mod-icon" src="${h.icon || 'https://cdn.modrinth.com/assets/icon.png'}" onerror="this.style.display='none'" />
          <div style="min-width:0;">
            <div class="row-title">${h.title}</div>
            <div class="row-sub">${h.desc}</div>
          </div>
        </div>
        <button class="btn btn-primary" onclick="installFromStore('${h.id}', '${h.title.replace(/'/g, "\\'")}', this)">Installieren</button>
      </div>
    `).join('');
  } catch (e) {
    box.innerHTML = `<div class="glass-card" style="color:#fca5a5;">Fehler bei der Modrinth-Suche.</div>`;
  }
}

async function installFromStore(id, title, btn) {
  btn.disabled = true;
  btn.textContent = 'Lädt...';
  const res = await apiPost('/api/store/install', { project_id: id, title });
  showToast(res.message || 'Fertig!');
  btn.textContent = res.ok ? 'Installiert ✓' : 'Fehler';
  if (!res.ok) btn.disabled = false;
  await refreshState();
}

async function loadServers(force) {
  const box = document.getElementById('serversList');
  if (!box.innerHTML || force) {
    box.innerHTML = `<div class="glass-card" style="color:var(--muted);">Pinge SMP-Server...</div>`;
  }
  const res = await apiGet('/api/servers');
  box.innerHTML = (res.servers || []).map(srv => `
    <div class="list-row">
      <div class="row-left">
        <div class="srv-dot ${srv.online ? 'online' : ''}"></div>
        <div>
          <div class="row-title">${srv.name} <span class="mod-tag" style="margin-left:6px;">${srv.badge}</span></div>
          <div class="row-sub">${srv.ip} • ${srv.desc} • ${srv.online ? `<strong style="color:#4ade80">${srv.players}/${srv.max} online</strong>` : 'Offline / Ping blockiert'}</div>
        </div>
      </div>
      <button class="btn btn-primary" onclick="launchGame('${srv.ip}')">Joinen ▶</button>
    </div>
  `).join('');
}

async function handleLoginClick() {
  if (state && state.account.logged_in) {
    const res = await apiPost('/api/logout');
    showToast(res.message);
    await refreshState();
  } else {
    const res = await apiPost('/api/login');
    showToast(res.message);
    await refreshState();
  }
}

async function launchGame(serverIp) {
  if (serverIp) switchTab('home');
  const res = await apiPost('/api/launch', { server_ip: serverIp });
  showToast(res.message);
  await refreshState();
}

refreshState();
setInterval(refreshState, 1200);
</script>
</body>
</html>
"""


# ==========================================
# LOKALER API-SERVER + WEBVIEW START
# ==========================================
def start_local_server(backend: ClientBackend):
    class AppHandler(BaseHTTPRequestHandler):
        def _send_json(self, obj, status=200):
            data = json.dumps(obj).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json(self):
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8"))

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/":
                body = HTML_UI.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif path == "/api/state":
                self._send_json(backend.get_state())
            elif path == "/api/servers":
                self._send_json(backend.get_server_statuses())
            else:
                self._send_json({"error": "not found"}, 404)

        def do_POST(self):
            path = urlparse(self.path).path
            body = self._read_json()
            try:
                if path == "/api/settings":
                    self._send_json(backend.save_settings(body))
                elif path == "/api/mods/toggle":
                    self._send_json(backend.toggle_catalog_mod(body.get("slug", ""), bool(body.get("enabled"))))
                elif path == "/api/mods/preset":
                    self._send_json(backend.apply_preset(body.get("preset", "")))
                elif path == "/api/mods/toggle_file":
                    self._send_json(backend.toggle_file(body.get("filename", "")))
                elif path == "/api/mods/delete_file":
                    self._send_json(backend.delete_file(body.get("filename", "")))
                elif path == "/api/mods/import":
                    self._send_json(backend.import_jar_files())
                elif path == "/api/store/search":
                    self._send_json(backend.search_modrinth(body.get("query", "")))
                elif path == "/api/store/install":
                    self._send_json(backend.install_modrinth_id(body.get("project_id", ""), body.get("title", "Mod")))
                elif path == "/api/launch":
                    self._send_json(backend.start_launch(body.get("server_ip")))
                elif path == "/api/login":
                    self._send_json(backend.start_microsoft_login())
                elif path == "/api/logout":
                    self._send_json(backend.logout())
                elif path == "/api/open_folder":
                    self._send_json(backend.open_folder(body.get("kind", "mods")))
                elif path == "/api/open_url":
                    webbrowser.open(body.get("url", "https://gamefusionyt.pages.dev"))
                    self._send_json({"ok": True})
                elif path == "/api/window/minimize":
                    if backend.window:
                        backend.window.minimize()
                    self._send_json({"ok": True})
                elif path == "/api/window/close":
                    if backend.window:
                        backend.window.destroy()
                    self._send_json({"ok": True})
                else:
                    self._send_json({"error": "not found"}, 404)
            except Exception as exc:
                self._send_json({"ok": False, "message": str(exc)}, 500)

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), AppHandler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, port


if __name__ == "__main__":
    backend = ClientBackend()
    http_server, port = start_local_server(backend)

    window = webview.create_window(
        title=f"{APP_NAME} v{APP_VERSION}",
        url=f"http://127.0.0.1:{port}/",
        width=1160,
        height=720,
        min_size=(1020, 640),
        frameless=True,
        easy_drag=False,
        background_color="#05070e",
    )
    backend.window = window
    webview.start(gui="edgechromium")
    http_server.shutdown()
