import base64
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests
import webview

# ==========================================
# KONFIGURATION
# ==========================================
APP_NAME = "GameFusion Client"
APP_VERSION = "4.0.0"

# GEHEIMES ADMIN-PASSWORT (für den Testmodus — nur für dich!)
# Zugang im Client: 5x auf das Logo oben links klicken oder Strg+Shift+A
ADMIN_PASSWORD = "GameFusion123"

# Microsoft Azure Client-ID (für echten Online-Login)
AZURE_CLIENT_ID = "HIER_DEINE_AZURE_CLIENT_ID_EINTRAGEN"
REDIRECT_URL = "http://127.0.0.1:8080/callback"

# Optionaler CurseForge API Key (kostenlos auf console.curseforge.com)
# Bleibt es leer, nutzt der Client automatisch den öffentlichen Proxy api.curse.tools
CURSEFORGE_API_KEY = ""

MODRINTH_API = "https://api.modrinth.com/v2"
MOJANG_MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
HTTP_HEADERS = {"User-Agent": f"GameFusionClient/{APP_VERSION} (gamefusionyt.pages.dev)"}

FALLBACK_VERSIONS = [
    {"id": "1.21.11", "type": "release"},
    {"id": "1.21.4", "type": "release"},
    {"id": "1.21.1", "type": "release"},
    {"id": "1.20.4", "type": "release"},
    {"id": "1.20.1", "type": "release"},
    {"id": "1.19.4", "type": "release"},
    {"id": "1.18.2", "type": "release"},
    {"id": "1.16.5", "type": "release"},
    {"id": "1.12.2", "type": "release"},
    {"id": "1.8.9", "type": "release"},
]

# Einzelne Mods im Mod-Hub
MOD_CATALOG = [
    {"slug": "fabric-api", "name": "Fabric API", "cat": "fps", "tag": "CORE", "desc": "Basis-Bibliothek für fast alle Fabric-Mods."},
    {"slug": "sodium", "name": "Sodium", "cat": "fps", "tag": "FPS+", "desc": "Massiver FPS-Boost & ultraschnelle Render-Engine."},
    {"slug": "lithium", "name": "Lithium", "cat": "fps", "tag": "SPEED", "desc": "Optimiert Physik, Tickrate & Welt-Ladezeiten."},
    {"slug": "ferrite-core", "name": "FerriteCore", "cat": "fps", "tag": "RAM", "desc": "Reduziert den RAM-Verbrauch beim Start drastisch."},
    {"slug": "immediatelyfast", "name": "ImmediatelyFast", "cat": "fps", "tag": "HUD", "desc": "Macht Menüs, Entities, Kisten & HUD blitzschnell."},
    {"slug": "entityculling", "name": "Entity Culling", "cat": "fps", "tag": "FPS+", "desc": "Rendert nur sichtbare Mobs & Blöcke."},
    {"slug": "litematica", "name": "Litematica", "cat": "build", "tag": "BUILD", "desc": "Schematics & Hologramm-Bauvorlagen (inkl. MaLiLib)."},
    {"slug": "tweakeroo", "name": "Tweakeroo", "cat": "build", "tag": "BUILD", "desc": "Flexible Block Placement, Hand Restock & Tweaks."},
    {"slug": "axiom", "name": "Axiom", "cat": "build", "tag": "BUILD", "desc": "3D World-Editor & Creative-Building Tool."},
    {"slug": "item-scroller", "name": "Item Scroller", "cat": "build", "tag": "INV", "desc": "Blitzschnelles Inventar-, Kisten- & Trading-System."},
    {"slug": "iris", "name": "Iris Shaders", "cat": "pvp", "tag": "SHADER", "desc": "Voller Shader-Support kompatibel mit Sodium."},
    {"slug": "zoomify", "name": "Zoomify", "cat": "pvp", "tag": "ZOOM", "desc": "Butterweicher Zoom mit Scroll-Stufen."},
    {"slug": "simple-voice-chat", "name": "Simple Voice Chat", "cat": "smp", "tag": "VOICE", "desc": "Proximity Voice Chat für VoidSMP & SMP-Server."},
    {"slug": "appleskin", "name": "AppleSkin", "cat": "pvp", "tag": "HUD", "desc": "Zeigt Sättigung & Hunger-Werte direkt an der Hotbar."},
    {"slug": "modmenu", "name": "Mod Menu", "cat": "fps", "tag": "UI", "desc": "Mod-Einstellungsmenü direkt in Minecraft."},
    {"slug": "no-chat-reports", "name": "No Chat Reports", "cat": "smp", "tag": "SAFE", "desc": "Schützt deinen Multiplayer-Chat."},
    {"slug": "flashback", "name": "Flashback", "cat": "smp", "tag": "VIDEO", "desc": "Cinematic Replay-Mod für YouTube & Shorts."},
    {"slug": "freecam", "name": "Freecam", "cat": "build", "tag": "CAM", "desc": "Freie Kamera für Base-Tours & Builds."},
    {"slug": "entitytexturefeatures", "name": "Entity Texture Features", "cat": "smp", "tag": "3D PACK", "desc": "Voller Support für Custom-3D-Resourcepacks."},
    {"slug": "bobby", "name": "Bobby", "cat": "smp", "tag": "VIEW", "desc": "Erhöht deine Render-Distance auf SMP-Servern."},
]

# 5 fertige Mod-Pakete im Mod-Hub
MOD_PACKS = [
    {
        "id": "pvp",
        "name": "PvP-Pack",
        "badge": "PVP SYSTEM",
        "accent": "#ef4444",
        "desc": "Maximale FPS, Zoom, Sättigungs-HUD & minimale Latenz für Mace-, Crystal- & Schwert-PvP.",
        "slugs": ["fabric-api", "sodium", "lithium", "ferrite-core", "immediatelyfast", "entityculling", "zoomify", "appleskin", "modmenu", "no-chat-reports"],
    },
    {
        "id": "smp",
        "name": "SMP-Pack",
        "badge": "SURVIVAL SMP",
        "accent": "#22c55e",
        "desc": "Voice Chat, größere Sichtweite (Bobby), Zoom, Replay & Performance für alle SMP-Server.",
        "slugs": ["fabric-api", "sodium", "lithium", "ferrite-core", "immediatelyfast", "simple-voice-chat", "bobby", "zoomify", "appleskin", "modmenu"],
    },
    {
        "id": "fps",
        "name": "FPS- & Speed-Pack",
        "badge": "TURBO BOOST",
        "accent": "#00f0ff",
        "desc": "Reiner Geschwindigkeits- & FPS-Boost — schnellste Ladezeiten & maximale Framerate.",
        "slugs": ["fabric-api", "sodium", "lithium", "ferrite-core", "immediatelyfast", "entityculling", "modmenu"],
    },
    {
        "id": "building",
        "name": "Building-Pack",
        "badge": "SCHEMATICS",
        "accent": "#f59e0b",
        "desc": "Litematica, Tweakeroo, Axiom, Item Scroller & Freecam für fette Builds & Redstone.",
        "slugs": ["fabric-api", "sodium", "lithium", "ferrite-core", "litematica", "tweakeroo", "axiom", "item-scroller", "freecam", "modmenu"],
    },
    {
        "id": "voidsmp",
        "name": "VoidSMP-Pack",
        "badge": "SPECIAL EDITION",
        "accent": "#a855f7",
        "desc": "Perfekt abgestimmt für VoidSMP: PvP-FPS, Voice Chat, 3D-Resourcepack-Support, Shader & Replay.",
        "slugs": ["fabric-api", "sodium", "lithium", "ferrite-core", "immediatelyfast", "entityculling", "iris", "simple-voice-chat", "zoomify", "appleskin", "entitytexturefeatures", "bobby", "modmenu"],
    },
]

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
COSMETICS_DIR = APP_DIR / "cosmetics"
MUSIC_DIR = APP_DIR / "music"
ACCOUNT_FILE = APP_DIR / "account.json"
CONFIG_FILE = APP_DIR / "config_v4.json"
VERSIONS_CACHE_FILE = APP_DIR / "mojang_versions.json"

for d in (MC_DIR, MC_DIR / "versions", APP_DIR, PROFILES_DIR, COSMETICS_DIR, MUSIC_DIR):
    d.mkdir(parents=True, exist_ok=True)


class ClientBackend:
    def __init__(self):
        self.window = None
        self.config = self._load_config()
        self.account_data = None
        self.admin_unlocked = False
        self.is_launching = False
        self.is_fullscreen = False
        self.status_text = "Bereit zum Starten."
        self.progress = 0.0
        self.max_progress = 100
        self.logs = [f"[{APP_NAME} v{APP_VERSION}] System initialisiert."]
        self.download_lock = threading.Lock()
        self.busy_slugs = set()
        self.server_cache = {"ts": 0, "data": []}
        self.versions_cache = {"ts": 0, "data": FALLBACK_VERSIONS}
        self.login_active = False

        threading.Thread(target=self._restore_saved_account, daemon=True).start()
        threading.Thread(target=self._fetch_mojang_versions, daemon=True).start()

    # ==========================================
    # CONFIG & PROFILE MANAGEMENT
    # ==========================================
    def _default_config(self):
        return {
            "active_profile_id": "voidsmp-main",
            "profiles": [
                {
                    "id": "voidsmp-main",
                    "name": "VoidSMP Main",
                    "version": "1.21.11",
                    "loader": "fabric",
                    "ram": 4,
                    "fast_jvm": True,
                    "color": "#00f0ff",
                },
                {
                    "id": "building-1201",
                    "name": "Building 1.20.1",
                    "version": "1.20.1",
                    "loader": "fabric",
                    "ram": 6,
                    "fast_jvm": True,
                    "color": "#a855f7",
                },
            ],
            "music": {
                "enabled": False,
                "volume": 35,
                "track": "cyber",
                "custom_file": None,
            },
            "cosmetics": {
                "cape_enabled": False,
                "cape_name": None,
                "totem_enabled": False,
                "totem_name": None,
            },
            "admin": {
                "offline_test": False,
                "offline_name": "GameFusion_YT",
            },
        }

    def _load_config(self):
        cfg = self._default_config()
        if CONFIG_FILE.exists():
            try:
                saved = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
                for k in ("active_profile_id", "profiles"):
                    if k in saved and saved[k]:
                        cfg[k] = saved[k]
                for section in ("music", "cosmetics", "admin"):
                    if isinstance(saved.get(section), dict):
                        cfg[section].update(saved[section])
            except Exception:
                pass
        # Testmodus beim frischen App-Start immer nur aktiv, wenn Admin entsperrt wird
        cfg["admin"]["offline_test"] = False
        return cfg

    def _save_config(self):
        try:
            CONFIG_FILE.write_text(json.dumps(self.config, indent=2), encoding="utf-8")
        except Exception:
            pass

    def get_active_profile(self):
        pid = self.config.get("active_profile_id")
        for p in self.config["profiles"]:
            if p["id"] == pid:
                return p
        return self.config["profiles"][0]

    def get_profile_dir(self, profile=None):
        prof = profile or self.get_active_profile()
        safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", prof["id"])
        p = PROFILES_DIR / safe_id
        for sub in ("mods", "resourcepacks", "schematics", "screenshots"):
            (p / sub).mkdir(parents=True, exist_ok=True)
        return p

    def get_mods_dir(self, profile=None):
        return self.get_profile_dir(profile) / "mods"

    def _meta_path(self, profile=None):
        return self.get_profile_dir(profile) / "mods_meta.json"

    def _load_meta(self, profile=None):
        mp = self._meta_path(profile)
        if mp.exists():
            try:
                return json.loads(mp.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {}

    def _save_meta(self, meta, profile=None):
        self._meta_path(profile).write_text(json.dumps(meta, indent=2), encoding="utf-8")

    def select_profile(self, profile_id):
        for p in self.config["profiles"]:
            if p["id"] == profile_id:
                self.config["active_profile_id"] = profile_id
                self._save_config()
                self._sync_cosmetics_pack()
                self.log(f"Profil gewechselt: {p['name']} ({p['version']} / {p['loader'].upper()})")
                return {"ok": True, "message": f"Profil '{p['name']}' aktiv!"}
        return {"ok": False, "message": "Profil nicht gefunden."}

    def save_profile(self, data):
        name = (data.get("name") or "").strip()[:36]
        if not name:
            return {"ok": False, "message": "Bitte gib einen Profilnamen ein."}
        version = (data.get("version") or "1.21.11").strip()
        loader = (data.get("loader") or "fabric").lower()
        if loader not in ("fabric", "vanilla", "forge", "neoforge", "quilt"):
            loader = "fabric"
        ram = max(2, min(16, int(data.get("ram", 4))))
        fast_jvm = bool(data.get("fast_jvm", True))
        color = data.get("color") or "#00f0ff"
        pid = (data.get("id") or "").strip()

        if pid:
            for p in self.config["profiles"]:
                if p["id"] == pid:
                    p.update({
                        "name": name,
                        "version": version,
                        "loader": loader,
                        "ram": ram,
                        "fast_jvm": fast_jvm,
                        "color": color,
                    })
                    self._save_config()
                    self.log(f"Profil aktualisiert: {name} ({version} • {loader})")
                    return {"ok": True, "message": f"Profil '{name}' gespeichert!", "id": pid}

        new_id = f"prof-{uuid.uuid4().hex[:8]}"
        new_prof = {
            "id": new_id,
            "name": name,
            "version": version,
            "loader": loader,
            "ram": ram,
            "fast_jvm": fast_jvm,
            "color": color,
        }
        self.config["profiles"].append(new_prof)
        self.config["active_profile_id"] = new_id
        self._save_config()
        self.get_profile_dir(new_prof)
        self._sync_cosmetics_pack(new_prof)
        self.log(f"Neues Profil erstellt: {name} ({version} • {loader})")
        return {"ok": True, "message": f"Profil '{name}' erstellt & aktiviert!", "id": new_id}

    def delete_profile(self, profile_id):
        if len(self.config["profiles"]) <= 1:
            return {"ok": False, "message": "Mindestens ein Profil muss bestehen bleiben."}
        before = len(self.config["profiles"])
        self.config["profiles"] = [p for p in self.config["profiles"] if p["id"] != profile_id]
        if len(self.config["profiles"]) == before:
            return {"ok": False, "message": "Profil nicht gefunden."}
        if self.config["active_profile_id"] == profile_id:
            self.config["active_profile_id"] = self.config["profiles"][0]["id"]
        self._save_config()
        self.log(f"Profil gelöscht: {profile_id}")
        return {"ok": True, "message": "Profil gelöscht."}

    # ==========================================
    # ALLE MINECRAFT-VERSIONEN (INKL. SNAPSHOTS)
    # ==========================================
    def _fetch_mojang_versions(self):
        if VERSIONS_CACHE_FILE.exists():
            try:
                cached = json.loads(VERSIONS_CACHE_FILE.read_text(encoding="utf-8"))
                if cached:
                    self.versions_cache["data"] = cached
            except Exception:
                pass
        try:
            r = requests.get(MOJANG_MANIFEST_URL, headers=HTTP_HEADERS, timeout=12)
            if r.ok:
                raw = r.json().get("versions", [])
                clean = [
                    {
                        "id": v["id"],
                        "type": v.get("type", "release"),
                        "date": (v.get("releaseTime") or "")[:10],
                    }
                    for v in raw
                ]
                if clean:
                    self.versions_cache = {"ts": time.time(), "data": clean}
                    VERSIONS_CACHE_FILE.write_text(json.dumps(clean), encoding="utf-8")
        except Exception:
            pass

    def get_all_versions(self):
        if time.time() - self.versions_cache["ts"] > 1800:
            threading.Thread(target=self._fetch_mojang_versions, daemon=True).start()
        return {"ok": True, "versions": self.versions_cache["data"]}

    # ==========================================
    # LOGGING & STATE
    # ==========================================
    def log(self, msg):
        ts = time.strftime("%H:%M:%S")
        self.logs.append(f"[{ts}] {msg}")
        if len(self.logs) > 160:
            self.logs = self.logs[-160:]

    def set_status(self, text, progress=None):
        self.status_text = str(text)
        if progress is not None:
            self.progress = max(0.0, min(1.0, float(progress)))

    def _catalog_status(self, profile):
        mods_dir = self.get_mods_dir(profile)
        meta = self._load_meta(profile)
        all_files = [p.name for p in mods_dir.iterdir() if p.is_file()]
        all_lower = {f.lower(): f for f in all_files}

        result = []
        for item in MOD_CATALOG:
            slug = item["slug"]
            entry = meta.get(slug, {})
            tracked = entry.get("files", [])
            enabled = False
            installed = False

            for fname in tracked:
                if (mods_dir / fname).exists():
                    installed = True
                    enabled = True
                    break
                if (mods_dir / f"{fname}.disabled").exists():
                    installed = True
                    break

            if not installed:
                key = slug.replace("-", "")
                for low in all_lower:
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

    def _list_mod_files(self, profile):
        mods_dir = self.get_mods_dir(profile)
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
        prof = self.get_active_profile()
        files = self._list_mod_files(prof)
        active_count = sum(1 for f in files if f["enabled"])
        offline_active = self.admin_unlocked and bool(self.config["admin"].get("offline_test"))
        display_user = (
            self.account_data["name"]
            if self.account_data and not offline_active
            else (self.config["admin"].get("offline_name") or "GameFusion_YT")
        )
        cape_exists = (COSMETICS_DIR / "cape.png").exists()
        totem_exists = (COSMETICS_DIR / "totem.png").exists()

        return {
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "active_profile": prof,
            "profiles": self.config["profiles"],
            "music": self.config["music"],
            "cosmetics": {
                **self.config["cosmetics"],
                "has_cape": cape_exists,
                "has_totem": totem_exists,
            },
            "admin": {
                "unlocked": self.admin_unlocked,
                "offline_test": offline_active,
                "offline_name": self.config["admin"].get("offline_name", "GameFusion_YT"),
            },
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
            "is_fullscreen": self.is_fullscreen,
            "active_mods_count": active_count,
            "catalog": self._catalog_status(prof),
            "packs": MOD_PACKS,
            "files": files,
            "logs": self.logs[-90:],
        }

    # ==========================================
    # MODRINTH & CURSEFORGE MOD-MENÜ
    # ==========================================
    def _effective_loader(self, profile):
        ldr = profile.get("loader", "fabric").lower()
        return "fabric" if ldr == "vanilla" else ldr

    def _download_modrinth_project(self, project_id, mc_ver, loader, mods_dir, visited=None, is_root=True):
        if visited is None:
            visited = set()
        if project_id in visited:
            return [], []
        visited.add(project_id)

        params = {"loaders": json.dumps([loader]), "game_versions": json.dumps([mc_ver])}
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
                rf, df = self._download_modrinth_project(
                    dep["project_id"], mc_ver, loader, mods_dir, visited=visited, is_root=False
                )
                dep_files.extend(rf)
                dep_files.extend(df)

        return root_files, dep_files

    def toggle_catalog_mod(self, slug, target_enabled):
        prof = self.get_active_profile()
        ver = prof["version"]
        loader = self._effective_loader(prof)
        mods_dir = self.get_mods_dir(prof)
        meta = self._load_meta(prof)
        entry = meta.get(slug, {"files": [], "deps": []})

        if slug in self.busy_slugs:
            return {"ok": False, "message": "Wird gerade geladen..."}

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
                self.log(f"Mod deaktiviert: {slug}")
                return {"ok": True, "message": f"{slug} deaktiviert."}

            reactivated = False
            for fname in entry.get("files", []):
                p_en = mods_dir / fname
                p_dis = mods_dir / f"{fname}.disabled"
                if p_dis.exists() and not p_en.exists():
                    p_dis.rename(p_en)
                    reactivated = True
                elif p_en.exists():
                    reactivated = True

            for df in entry.get("deps", []):
                d_en = mods_dir / df
                d_dis = mods_dir / f"{df}.disabled"
                if d_dis.exists() and not d_en.exists():
                    d_dis.rename(d_en)

            if reactivated:
                self.log(f"Mod aktiviert: {slug}")
                return {"ok": True, "message": f"{slug} aktiviert!"}

            self.set_status(f"Lade {slug} für {loader.capitalize()} {ver}...")
            rf, df = self._download_modrinth_project(slug, ver, loader, mods_dir)
            if not rf:
                msg = f"{slug} ist nicht für {loader.capitalize()} {ver} verfügbar."
                self.log(msg)
                return {"ok": False, "message": msg}

            meta[slug] = {"files": sorted(set(rf)), "deps": sorted(set(df))}
            self._save_meta(meta, prof)
            msg = f"{slug} aktiviert ({ver})!"
            self.log(msg)
            self.set_status(msg, 1.0)
            return {"ok": True, "message": msg}
        except Exception as exc:
            msg = f"Fehler bei {slug}: {exc}"
            self.log(msg)
            return {"ok": False, "message": msg}
        finally:
            self.busy_slugs.discard(slug)

    def apply_mod_pack(self, pack_id):
        prof = self.get_active_profile()
        ver = prof["version"]
        mods_dir = self.get_mods_dir(prof)

        if pack_id == "clear":
            for p in list(mods_dir.iterdir()):
                if p.is_file() and p.name.endswith(".jar"):
                    p.rename(mods_dir / f"{p.name}.disabled")
            self.log(f"Alle Mods im Profil '{prof['name']}' deaktiviert.")
            return {"ok": True, "message": "Alle Mods deaktiviert."}

        pack = next((pk for pk in MOD_PACKS if pk["id"] == pack_id), None)
        if not pack:
            return {"ok": False, "message": "Mod-Paket nicht gefunden."}

        slugs = pack["slugs"]
        self.set_status(f"Installiere {pack['name']} für {ver}...", 0.1)
        ok_count = 0
        missing = []

        def _work(s):
            return s, self.toggle_catalog_mod(s, True)

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for i, (s, res) in enumerate(pool.map(_work, slugs), start=1):
                if res.get("ok"):
                    ok_count += 1
                else:
                    missing.append(s)
                self.set_status(f"{pack['name']}: {i}/{len(slugs)} Mods...", i / len(slugs))

        msg = f"{pack['name']} installiert ({ok_count}/{len(slugs)} Mods für {ver})!"
        if missing:
            msg += f" Nicht für {ver}: {', '.join(missing[:3])}"
        self.set_status(msg, 1.0)
        self.log(msg)
        return {"ok": True, "message": msg}

    def _cf_base_and_headers(self):
        if CURSEFORGE_API_KEY.strip():
            return "https://api.curseforge.com/v1", {**HTTP_HEADERS, "x-api-key": CURSEFORGE_API_KEY.strip()}
        return "https://api.curse.tools/v1/cf", HTTP_HEADERS

    def search_store(self, query, source="modrinth"):
        prof = self.get_active_profile()
        ver = prof["version"]
        loader = self._effective_loader(prof)

        if source == "curseforge":
            cf_loader_map = {"forge": 1, "fabric": 4, "quilt": 5, "neoforge": 6}
            base_url, headers = self._cf_base_and_headers()
            params = {
                "gameId": 432,
                "classId": 6,
                "searchFilter": query.strip(),
                "gameVersion": ver,
                "modLoaderType": cf_loader_map.get(loader, 4),
                "sortField": 2,
                "sortOrder": "desc",
                "pageSize": 18,
            }
            try:
                r = requests.get(f"{base_url}/mods/search", params=params, headers=headers, timeout=14)
                r.raise_for_status()
                items = r.json().get("data", [])
                hits = []
                for m in items:
                    logo = (m.get("logo") or {}).get("thumbnailUrl") or (m.get("logo") or {}).get("url") or ""
                    hits.append({
                        "id": str(m["id"]),
                        "title": m.get("name", "Unbekannt"),
                        "desc": m.get("summary", ""),
                        "icon": logo,
                        "source": "curseforge",
                        "web_url": (m.get("links") or {}).get("websiteUrl", "https://www.curseforge.com/minecraft/mc-mods"),
                    })
                return {"ok": True, "source": "curseforge", "version": ver, "loader": loader, "hits": hits}
            except Exception as exc:
                return {
                    "ok": False,
                    "source": "curseforge",
                    "version": ver,
                    "loader": loader,
                    "hits": [],
                    "message": f"CurseForge-Server gerade nicht erreichbar ({exc}). Nutze Modrinth oder trage einen kostenlosen CurseForge API Key in main.py ein.",
                }

        # Standard: Modrinth
        facets = [["project_type:mod"], [f"categories:{loader}"], [f"versions:{ver}"]]
        params = {
            "query": query.strip(),
            "facets": json.dumps(facets),
            "limit": 18,
            "index": "relevance" if query.strip() else "downloads",
        }
        r = requests.get(f"{MODRINTH_API}/search", params=params, headers=HTTP_HEADERS, timeout=14)
        r.raise_for_status()
        hits = [
            {
                "id": h["project_id"],
                "title": h["title"],
                "desc": h.get("description", ""),
                "icon": h.get("icon_url", ""),
                "source": "modrinth",
                "web_url": f"https://modrinth.com/mod/{h.get('slug', h['project_id'])}",
            }
            for h in r.json().get("hits", [])
        ]
        return {"ok": True, "source": "modrinth", "version": ver, "loader": loader, "hits": hits}

    def install_store_mod(self, project_id, title, source="modrinth", web_url=""):
        prof = self.get_active_profile()
        ver = prof["version"]
        loader = self._effective_loader(prof)
        mods_dir = self.get_mods_dir(prof)

        if source == "curseforge":
            cf_loader_map = {"forge": 1, "fabric": 4, "quilt": 5, "neoforge": 6}
            base_url, headers = self._cf_base_and_headers()
            try:
                params = {"gameVersion": ver, "modLoaderType": cf_loader_map.get(loader, 4), "pageSize": 5}
                r = requests.get(f"{base_url}/mods/{project_id}/files", params=params, headers=headers, timeout=15)
                r.raise_for_status()
                files = r.json().get("data", [])
                if not files:
                    return {"ok": False, "message": f"{title} hat keine Datei für {loader.capitalize()} {ver}."}
                f_obj = files[0]
                dl_url = f_obj.get("downloadUrl")
                filename = f_obj.get("fileName") or f"cf-{project_id}.jar"
                if not dl_url:
                    if web_url:
                        webbrowser.open(web_url)
                    return {"ok": False, "message": f"Autor blockiert Direkt-Download — CurseForge-Seite im Browser geöffnet!"}

                self.set_status(f"Lade {title} von CurseForge...", 0.4)
                with self.download_lock:
                    dl = requests.get(dl_url, headers=HTTP_HEADERS, timeout=45)
                    dl.raise_for_status()
                    dest = mods_dir / filename
                    tmp = mods_dir / f".{filename}.{uuid.uuid4().hex[:6]}.tmp"
                    tmp.write_bytes(dl.content)
                    os.replace(tmp, dest)
                msg = f"{title} (CurseForge) installiert!"
                self.log(msg)
                self.set_status(msg, 1.0)
                return {"ok": True, "message": msg}
            except Exception as exc:
                return {"ok": False, "message": f"CurseForge Download-Fehler: {exc}"}

        # Modrinth Install
        try:
            self.set_status(f"Lade {title} von Modrinth...", 0.35)
            rf, df = self._download_modrinth_project(project_id, ver, loader, mods_dir)
            if not rf:
                return {"ok": False, "message": f"{title} ist nicht für {loader.capitalize()} {ver} verfügbar."}
            meta = self._load_meta(prof)
            meta[project_id] = {"files": sorted(set(rf)), "deps": sorted(set(df))}
            self._save_meta(meta, prof)
            msg = f"{title} installiert (+{len(df)} Abhängigkeit(en))!"
            self.log(msg)
            self.set_status(msg, 1.0)
            return {"ok": True, "message": msg}
        except Exception as exc:
            return {"ok": False, "message": f"Download-Fehler: {exc}"}

    def toggle_file(self, filename):
        p = self.get_mods_dir() / filename
        if not p.exists():
            return {"ok": False, "message": "Datei nicht gefunden."}
        if p.name.endswith(".jar"):
            p.rename(p.with_name(p.name + ".disabled"))
        elif p.name.endswith(".jar.disabled"):
            p.rename(p.with_name(p.name[:-len(".disabled")]))
        return {"ok": True}

    def delete_file(self, filename):
        p = self.get_mods_dir() / filename
        if p.exists():
            p.unlink()
            self.log(f"Mod gelöscht: {filename}")
        return {"ok": True}

    def import_jar_files(self):
        if not self.window:
            return {"ok": False, "message": "Fenster nicht bereit."}
        try:
            dialog_type = getattr(getattr(webview, "FileDialog", webview), "OPEN", getattr(webview, "OPEN_DIALOG", 10))
            paths = self.window.create_file_dialog(dialog_type, allow_multiple=True, file_types=("Minecraft Mods (*.jar)",))
            if not paths:
                return {"ok": True, "added": 0, "message": "Abgebrochen."}
            mods_dir = self.get_mods_dir()
            added = 0
            for src in paths:
                sp = Path(src)
                if sp.exists() and sp.suffix.lower() == ".jar":
                    shutil.copy2(sp, mods_dir / sp.name)
                    added += 1
            self.log(f"{added} Mod(s) importiert.")
            return {"ok": True, "added": added, "message": f"{added} Mod(s) hinzugefügt!"}
        except Exception as exc:
            return {"ok": False, "message": f"Import-Fehler: {exc}"}

    # ==========================================
    # COSMETICS: CAPES & TOTEM-CREATOR (GRATIS)
    # ==========================================
    def _decode_data_url(self, data_url):
        if "," in data_url:
            data_url = data_url.split(",", 1)[1]
        return base64.b64decode(data_url)

    def save_cosmetic(self, kind, data_url, name=""):
        if kind not in ("cape", "totem"):
            return {"ok": False, "message": "Ungültiger Typ."}
        try:
            raw = self._decode_data_url(data_url)
            target = COSMETICS_DIR / f"{kind}.png"
            target.write_bytes(raw)
            self.config["cosmetics"][f"{kind}_enabled"] = True
            self.config["cosmetics"][f"{kind}_name"] = name or f"Eigenes {kind.capitalize()}"
            self._save_config()
            self._sync_cosmetics_pack()
            label = "Cape" if kind == "cape" else "Totem"
            self.log(f"Cosmetic gespeichert & aktiviert: {label}")
            return {"ok": True, "message": f"Dein {label} wurde gespeichert & im Profil aktiviert!"}
        except Exception as exc:
            return {"ok": False, "message": f"Speicherfehler: {exc}"}

    def toggle_cosmetic(self, kind, enabled):
        if kind not in ("cape", "totem"):
            return {"ok": False, "message": "Ungültiger Typ."}
        self.config["cosmetics"][f"{kind}_enabled"] = bool(enabled)
        self._save_config()
        self._sync_cosmetics_pack()
        label = "Cape" if kind == "cape" else "Totem"
        return {"ok": True, "message": f"{label} {'aktiviert' if enabled else 'deaktiviert'}."}

    def _sync_cosmetics_pack(self, profile=None):
        prof = profile or self.get_active_profile()
        pdir = self.get_profile_dir(prof)
        pack_dir = pdir / "resourcepacks" / "GameFusion-Cosmetics"

        cape_on = bool(self.config["cosmetics"].get("cape_enabled")) and (COSMETICS_DIR / "cape.png").exists()
        totem_on = bool(self.config["cosmetics"].get("totem_enabled")) and (COSMETICS_DIR / "totem.png").exists()

        if not cape_on and not totem_on:
            if pack_dir.exists():
                shutil.rmtree(pack_dir, ignore_errors=True)
            return

        if pack_dir.exists():
            shutil.rmtree(pack_dir, ignore_errors=True)
        pack_dir.mkdir(parents=True, exist_ok=True)

        mcmeta = {
            "pack": {
                "pack_format": 34,
                "supported_formats": [15, 99],
                "min_format": 15,
                "max_format": 99,
                "description": "GameFusion Client Cosmetics (Custom Cape & Totem)",
            }
        }
        (pack_dir / "pack.mcmeta").write_text(json.dumps(mcmeta, indent=2), encoding="utf-8")

        if totem_on:
            item_dir = pack_dir / "assets" / "minecraft" / "textures" / "item"
            item_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(COSMETICS_DIR / "totem.png", item_dir / "totem_of_undying.png")
            shutil.copy2(COSMETICS_DIR / "totem.png", pack_dir / "pack.png")

        if cape_on:
            # Kopiert das Cape als Custom-Elytra (1.20 & 1.21.4+ Pfade) + Cape-Asset
            for rel in (
                "assets/minecraft/textures/entity/elytra.png",
                "assets/minecraft/textures/entity/equipment/wings/elytra.png",
                "assets/gamefusion/textures/cape.png",
            ):
                dest = pack_dir / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(COSMETICS_DIR / "cape.png", dest)
            if not (pack_dir / "pack.png").exists():
                shutil.copy2(COSMETICS_DIR / "cape.png", pack_dir / "pack.png")

        # Aktiviert GameFusion-Cosmetics automatisch in options.txt
        self._enable_resourcepack_in_options(pdir, "file/GameFusion-Cosmetics")

    def _enable_resourcepack_in_options(self, profile_dir, pack_entry):
        opt = profile_dir / "options.txt"
        try:
            if not opt.exists():
                opt.write_text(f'resourcePacks:["vanilla","{pack_entry}"]\n', encoding="utf-8")
                return
            lines = opt.read_text(encoding="utf-8", errors="replace").splitlines()
            found = False
            new_lines = []
            for line in lines:
                if line.startswith("resourcePacks:"):
                    found = True
                    raw_list = line.split(":", 1)[1].strip()
                    try:
                        arr = json.loads(raw_list)
                        if pack_entry not in arr:
                            arr.append(pack_entry)
                        new_lines.append("resourcePacks:" + json.dumps(arr))
                    except Exception:
                        new_lines.append(line)
                else:
                    new_lines.append(line)
            if not found:
                new_lines.append(f'resourcePacks:["vanilla","{pack_entry}"]')
            opt.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
        except Exception:
            pass

    # ==========================================
    # MUSIK & ADMIN-MODUS
    # ==========================================
    def update_music(self, data):
        for k in ("enabled", "volume", "track"):
            if k in data:
                self.config["music"][k] = data[k]
        self.config["music"]["volume"] = max(0, min(100, int(self.config["music"].get("volume", 35))))
        self._save_config()
        return {"ok": True, "music": self.config["music"]}

    def upload_custom_music(self, data_url, filename):
        try:
            raw = self._decode_data_url(data_url)
            ext = Path(filename).suffix.lower()
            if ext not in (".mp3", ".wav", ".ogg"):
                ext = ".mp3"
            for old in MUSIC_DIR.glob("custom.*"):
                old.unlink(missing_ok=True)
            dest = MUSIC_DIR / f"custom{ext}"
            dest.write_bytes(raw)
            self.config["music"]["custom_file"] = dest.name
            self.config["music"]["track"] = "custom"
            self.config["music"]["enabled"] = True
            self._save_config()
            return {"ok": True, "message": f"Eigener Track '{filename}' geladen!", "music": self.config["music"]}
        except Exception as exc:
            return {"ok": False, "message": f"Upload-Fehler: {exc}"}

    def unlock_admin(self, password):
        if (password or "").strip() == ADMIN_PASSWORD:
            self.admin_unlocked = True
            self.log("Admin-Modus entsperrt (Testmodus verfügbar).")
            return {"ok": True, "message": "Admin-Modus entsperrt!"}
        return {"ok": False, "message": "Falsches Admin-Passwort."}

    def lock_admin(self):
        self.admin_unlocked = False
        self.config["admin"]["offline_test"] = False
        self._save_config()
        self.log("Admin-Modus gesperrt.")
        return {"ok": True, "message": "Admin-Modus gesperrt."}

    def update_admin_settings(self, data):
        if not self.admin_unlocked:
            return {"ok": False, "message": "Admin-Modus ist nicht entsperrt."}
        if "offline_test" in data:
            self.config["admin"]["offline_test"] = bool(data["offline_test"])
        if "offline_name" in data:
            self.config["admin"]["offline_name"] = (data["offline_name"] or "GameFusion_YT").strip()[:16] or "GameFusion_YT"
        self._save_config()
        return {"ok": True, "message": "Admin-Einstellungen gespeichert."}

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
    # MICROSOFT LOGIN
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
            self.log(f"Microsoft-Account geladen: {data['name']}")
        except Exception:
            pass

    def logout(self):
        self.account_data = None
        if ACCOUNT_FILE.exists():
            ACCOUNT_FILE.unlink(missing_ok=True)
        return {"ok": True, "message": "Ausgeloggt."}

    def start_microsoft_login(self):
        if AZURE_CLIENT_ID.startswith("HIER_"):
            return {"ok": False, "message": "Microsoft Azure Client-ID ist noch nicht in main.py eingetragen."}
        if self.login_active:
            return {"ok": False, "message": "Login läuft bereits im Browser."}
        self.login_active = True
        threading.Thread(target=self._microsoft_login_worker, daemon=True).start()
        return {"ok": True, "message": "Browser wird geöffnet..."}

    def _microsoft_login_worker(self):
        server = None
        try:
            import minecraft_launcher_lib as mclib
            login_url, state, code_verifier = mclib.microsoft_account.get_secure_login_data(AZURE_CLIENT_ID, REDIRECT_URL)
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
                            b"<h1 style='color:#00f0ff;'>GameFusion Client Login OK!</h1>"
                            b"<p>Du kannst diesen Tab schliessen.</p></body></html>"
                        )
                def log_message(self, format, *args):
                    pass

            server = ReusableHTTPServer(("127.0.0.1", 8080), CallbackHandler)
            server.timeout = 2
            webbrowser.open(login_url)
            deadline = time.time() + 180
            while received["url"] is None and time.time() < deadline:
                server.handle_request()
            if not received["url"]:
                raise TimeoutError("Login-Zeit abgelaufen.")

            auth_code = mclib.microsoft_account.parse_auth_code_url(received["url"], state)
            login_data = mclib.microsoft_account.complete_login(AZURE_CLIENT_ID, None, REDIRECT_URL, auth_code, code_verifier)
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
    # FAST-LAUNCH ENGINE (ALLE LOADER & VERSIONEN)
    # ==========================================
    def start_launch(self, server_ip=None):
        if self.is_launching:
            return {"ok": False, "message": "Minecraft wird bereits gestartet..."}
        offline_active = self.admin_unlocked and bool(self.config["admin"].get("offline_test"))
        if not self.account_data and not offline_active:
            return {"ok": False, "message": "Bitte melde dich links mit Microsoft an!"}
        self.is_launching = True
        self.progress = 0.05
        threading.Thread(target=self._launch_worker, args=(server_ip, offline_active), daemon=True).start()
        return {"ok": True, "message": "Spiel wird gestartet..."}

    def _install_or_find_version(self, mclib, mc_ver, loader, mc_dir_str, callback):
        try:
            installed_ids = [v["id"] for v in mclib.utils.get_installed_versions(mc_dir_str)]
        except Exception:
            installed_ids = []

        vanilla_json = MC_DIR / "versions" / mc_ver / f"{mc_ver}.json"

        if loader == "vanilla":
            if mc_ver in installed_ids and vanilla_json.exists():
                self.set_status(f"Fast-Cache: Minecraft {mc_ver}", 0.8)
                return mc_ver
            self.set_status(f"Installiere Minecraft {mc_ver}...", 0.15)
            mclib.install.install_minecraft_version(mc_ver, mc_dir_str, callback=callback)
            return mc_ver

        # Lokaler Fast-Cache Check für Mod-Loader
        patterns = {
            "fabric": lambda vid: vid.startswith("fabric-loader-") and vid.endswith(f"-{mc_ver}"),
            "quilt": lambda vid: vid.startswith("quilt-loader-") and vid.endswith(f"-{mc_ver}"),
            "forge": lambda vid: "forge" in vid.lower() and "neoforge" not in vid.lower() and vid.startswith(f"{mc_ver}-"),
            "neoforge": lambda vid: "neoforge" in vid.lower() and mc_ver in vid,
        }
        matcher = patterns.get(loader)
        if matcher and vanilla_json.exists():
            matches = [vid for vid in installed_ids if matcher(vid)]
            if matches:
                chosen = sorted(matches)[-1]
                self.set_status(f"Fast-Cache: {chosen}", 0.8)
                return chosen

        # Neu installieren
        before = set(installed_ids)
        self.set_status(f"Installiere {loader.capitalize()} für {mc_ver} (einmalig)...", 0.15)
        self.log(f"Installiere {loader} für {mc_ver}...")

        if hasattr(mclib, "mod_loader"):
            try:
                ml = mclib.mod_loader.get_mod_loader(loader)
                ml.install(mc_ver, mc_dir_str, callback=callback)
            except Exception:
                if loader == "fabric":
                    mclib.fabric.install_fabric(mc_ver, mc_dir_str, callback=callback)
                elif loader == "quilt":
                    mclib.quilt.install_quilt(mc_ver, mc_dir_str, callback=callback)
                elif loader == "forge":
                    fv = mclib.forge.find_forge_version(mc_ver)
                    if not fv:
                        raise RuntimeError(f"Kein Forge für Minecraft {mc_ver} gefunden.")
                    mclib.forge.install_forge_version(fv, mc_dir_str, callback=callback)
                else:
                    raise
        else:
            if loader == "fabric":
                mclib.fabric.install_fabric(mc_ver, mc_dir_str, callback=callback)
            elif loader == "quilt":
                mclib.quilt.install_quilt(mc_ver, mc_dir_str, callback=callback)
            elif loader == "forge":
                fv = mclib.forge.find_forge_version(mc_ver)
                if not fv:
                    raise RuntimeError(f"Kein Forge für Minecraft {mc_ver} gefunden.")
                mclib.forge.install_forge_version(fv, mc_dir_str, callback=callback)
            else:
                raise RuntimeError(f"Loader '{loader}' wird von dieser minecraft-launcher-lib Version nicht unterstützt.")

        after = [v["id"] for v in mclib.utils.get_installed_versions(mc_dir_str)]
        added = [vid for vid in after if vid not in before and vid != mc_ver]
        if added:
            return sorted(added)[-1]
        if matcher:
            matches = [vid for vid in after if matcher(vid)]
            if matches:
                return sorted(matches)[-1]
        raise RuntimeError(f"{loader.capitalize()} konnte für {mc_ver} nicht gefunden werden.")

    def _launch_worker(self, server_ip, offline_active):
        try:
            import minecraft_launcher_lib as mclib

            prof = self.get_active_profile()
            mc_ver = prof["version"]
            loader = prof.get("loader", "fabric").lower()
            ram_gb = int(prof.get("ram", 4))
            profile_dir = self.get_profile_dir(prof)
            mc_dir_str = str(MC_DIR)

            # Cosmetics Resourcepack vor dem Start aktuell halten
            self._sync_cosmetics_pack(prof)

            callback = {
                "setStatus": lambda text: self.set_status(text),
                "setProgress": lambda val: self.set_status(self.status_text, val / max(1, self.max_progress)),
                "setMax": lambda val: setattr(self, "max_progress", max(1, val)),
            }

            target_version = self._install_or_find_version(mclib, mc_ver, loader, mc_dir_str, callback)

            if self.account_data and not offline_active:
                username = self.account_data["name"]
                user_uuid = self.account_data["id"]
                token = self.account_data["access_token"]
            else:
                username = (self.config["admin"].get("offline_name") or "GameFusion_YT").strip()
                user_uuid = str(uuid.uuid3(uuid.NAMESPACE_DNS, username))
                token = "0"

            jvm_args = [f"-Xmx{ram_gb}G", f"-Xms{min(ram_gb, 2)}G"]
            if prof.get("fast_jvm", True):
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
            if server_ip and not offline_active:
                options["quickPlayMultiplayer"] = server_ip

            command = mclib.command.get_minecraft_command(target_version, mc_dir_str, options)
            if "--gameDir" in command:
                idx = command.index("--gameDir")
                if idx + 1 < len(command):
                    command[idx + 1] = str(profile_dir)

            self.set_status(f"Starte {prof['name']} ({target_version})...", 1.0)
            self.log(f"Starte: {target_version} | RAM: {ram_gb}G | Profil: {prof['name']}")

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
            threading.Thread(target=self._watch_game_process, args=(proc, prof["name"]), daemon=True).start()
            self.set_status(f"{prof['name']} läuft!", 1.0)
        except Exception as exc:
            self.log(f"STARTFEHLER: {exc}")
            self.set_status(f"Startfehler: {exc}", 0.0)
        finally:
            self.is_launching = False

    def _watch_game_process(self, proc, prof_name):
        try:
            for line in iter(proc.stdout.readline, ""):
                cleaned = line.strip()
                if cleaned:
                    self.log(cleaned)
            code = proc.wait()
            if code != 0:
                self.log(f"Minecraft beendet mit Code {code} — Details hier in der Konsole prüfen.")
                self.set_status(f"Crash (Code {code}) — schau in die Konsole!", 0.0)
            else:
                self.log(f"{prof_name} sauber beendet.")
                self.set_status("Bereit zum Starten.", 0.0)
        except Exception:
            pass

    def open_folder(self, kind):
        p = self.get_profile_dir()
        target = p / kind if kind in ("mods", "resourcepacks", "schematics", "screenshots") else p
        target.mkdir(parents=True, exist_ok=True)
        os.startfile(target)
        return {"ok": True}


# ==========================================
# GAMEFUSION v4.0 CYBER UI
# ==========================================
HTML_UI = r"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>GameFusion Client</title>
<style>
  :root {
    --bg: #04060c;
    --panel: rgba(13, 19, 36, 0.76);
    --border: rgba(148, 163, 184, 0.14);
    --cyan: #00f0ff;
    --blue: #2563eb;
    --purple: #8b5cf6;
    --green: #22c55e;
    --red: #ef4444;
    --text: #f1f5f9;
    --muted: #94a3b8;
    --ease: cubic-bezier(0.22, 1, 0.36, 1);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; user-select: none; }
  body {
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    background: var(--bg); color: var(--text);
    height: 100vh; overflow: hidden; display: flex; flex-direction: column;
  }

  /* Smooth Aurora Background */
  .bg-fx {
    position: fixed; inset: 0; z-index: 0; pointer-events: none; overflow: hidden;
    background:
      radial-gradient(circle at 12% 16%, rgba(0, 240, 255, 0.16), transparent 42%),
      radial-gradient(circle at 86% 18%, rgba(139, 92, 246, 0.22), transparent 44%),
      radial-gradient(circle at 50% 94%, rgba(37, 99, 235, 0.18), transparent 46%),
      #04060c;
  }
  .bg-grid {
    position: fixed; inset: 0; z-index: 0; pointer-events: none;
    background-image:
      linear-gradient(rgba(56, 189, 248, 0.035) 1px, transparent 1px),
      linear-gradient(90deg, rgba(56, 189, 248, 0.035) 1px, transparent 1px);
    background-size: 38px 38px;
    mask-image: radial-gradient(ellipse at center, black 42%, transparent 90%);
  }
  .orb {
    position: absolute; border-radius: 50%; filter: blur(90px); opacity: 0.34;
    will-change: transform; animation: floatOrb 16s ease-in-out infinite alternate;
  }
  .orb1 { width: 340px; height: 340px; background: #00f0ff; top: -120px; left: 15%; }
  .orb2 { width: 380px; height: 380px; background: #8b5cf6; bottom: -140px; right: 8%; animation-delay: -7s; }
  @keyframes floatOrb {
    0% { transform: translate3d(0, 0, 0) scale(1); }
    100% { transform: translate3d(44px, 32px, 0) scale(1.12); }
  }

  /* Topbar mit Fullscreen-Button */
  .topbar {
    position: relative; z-index: 20; height: 44px;
    background: rgba(7, 11, 22, 0.88); backdrop-filter: blur(18px);
    border-bottom: 1px solid var(--border);
    display: flex; align-items: center; justify-content: space-between; padding: 0 14px 0 18px;
  }
  .brand-mini {
    display: flex; align-items: center; gap: 10px; font-weight: 900;
    letter-spacing: 1.5px; font-size: 13px; cursor: pointer;
  }
  .brand-dot {
    width: 10px; height: 10px; border-radius: 50%;
    background: linear-gradient(135deg, var(--cyan), var(--purple));
    box-shadow: 0 0 14px var(--cyan);
  }
  .ver-pill {
    font-size: 10px; font-weight: 800; padding: 2px 9px; border-radius: 999px;
    background: rgba(0, 240, 255, 0.12); color: var(--cyan); border: 1px solid rgba(0, 240, 255, 0.3);
  }
  .admin-pill {
    display: none; font-size: 10px; font-weight: 800; padding: 2px 9px; border-radius: 999px;
    background: rgba(239, 68, 68, 0.2); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.45);
  }
  .admin-pill.show { display: inline-block; }
  .win-btns { display: flex; gap: 6px; }
  .win-btn {
    width: 32px; height: 27px; border: none; border-radius: 8px;
    background: rgba(255,255,255,0.05); color: var(--muted); cursor: pointer;
    font-size: 13px; font-weight: 700; transition: all 0.2s var(--ease);
  }
  .win-btn:hover { background: rgba(255,255,255,0.14); color: #fff; transform: scale(1.06); }
  .win-btn.close:hover { background: var(--red); color: #fff; }

  /* Shell & Sidebar */
  .shell { position: relative; z-index: 5; flex: 1; display: flex; overflow: hidden; }
  .sidebar {
    width: 256px; background: rgba(8, 13, 27, 0.8); backdrop-filter: blur(22px);
    border-right: 1px solid var(--border); padding: 16px 14px;
    display: flex; flex-direction: column; gap: 12px; flex-shrink: 0;
  }

  /* Geilere Profil-Karte in der Sidebar */
  .profile-card {
    background: linear-gradient(145deg, rgba(19, 32, 66, 0.9), rgba(13, 18, 38, 0.92));
    border: 1px solid rgba(0, 240, 255, 0.28); border-radius: 18px; padding: 14px;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(255,255,255,0.08);
    display: flex; flex-direction: column; gap: 11px;
  }
  .profile-row { display: flex; align-items: center; gap: 12px; }
  .avatar-wrap { position: relative; flex-shrink: 0; }
  .avatar {
    width: 46px; height: 46px; border-radius: 13px;
    border: 2px solid var(--cyan); box-shadow: 0 0 18px rgba(0, 240, 255, 0.35);
    background: #0f172a; object-fit: cover; display: block;
  }
  .online-dot {
    position: absolute; bottom: -2px; right: -2px; width: 12px; height: 12px;
    border-radius: 50%; background: var(--green); border: 2px solid #0c1428;
    box-shadow: 0 0 10px var(--green);
  }
  .p-name { font-weight: 900; font-size: 14px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 146px; }
  .p-sub { font-size: 11px; color: var(--cyan); font-weight: 700; }
  .active-prof-chip {
    background: rgba(0, 240, 255, 0.08); border: 1px solid rgba(0, 240, 255, 0.24);
    border-radius: 10px; padding: 7px 10px; display: flex; align-items: center; justify-content: space-between;
    font-size: 11.5px; cursor: pointer; transition: all 0.2s var(--ease);
  }
  .active-prof-chip:hover { background: rgba(0, 240, 255, 0.16); transform: translateY(-1px); }

  .nav { display: flex; flex-direction: column; gap: 5px; overflow-y: auto; }
  .nav-btn {
    display: flex; align-items: center; justify-content: space-between;
    padding: 10px 14px; border-radius: 12px; border: 1px solid transparent;
    background: transparent; color: #cbd5e1; font-weight: 700; font-size: 13px;
    cursor: pointer; transition: all 0.22s var(--ease); text-align: left;
  }
  .nav-btn:hover { background: rgba(255,255,255,0.06); color: #fff; transform: translateX(4px); }
  .nav-btn.active {
    background: linear-gradient(90deg, rgba(0, 240, 255, 0.18), rgba(139, 92, 246, 0.24));
    border-color: rgba(0, 240, 255, 0.48); color: #fff;
    box-shadow: 0 0 22px rgba(0, 240, 255, 0.14);
  }
  .badge {
    font-size: 11px; font-weight: 800; padding: 2px 8px; border-radius: 999px;
    background: rgba(0, 240, 255, 0.18); color: var(--cyan);
  }

  .side-footer {
    margin-top: auto; background: rgba(15, 23, 42, 0.65); border: 1px solid var(--border);
    border-radius: 14px; padding: 10px; display: flex; flex-direction: column; gap: 7px;
  }
  .side-link {
    width: 100%; padding: 8px 10px; border-radius: 9px; border: 1px solid var(--border);
    background: rgba(255,255,255,0.04); color: var(--muted); font-size: 12px; font-weight: 700;
    cursor: pointer; transition: all 0.2s var(--ease);
  }
  .side-link:hover { border-color: var(--cyan); color: #fff; background: rgba(0, 240, 255, 0.1); }

  /* Main Area */
  .main { flex: 1; overflow-y: auto; padding: 24px 28px; display: flex; flex-direction: column; }
  .main::-webkit-scrollbar { width: 7px; }
  .main::-webkit-scrollbar-thumb { background: rgba(148,163,184,0.25); border-radius: 99px; }
  .tab { display: none; flex-direction: column; gap: 18px; min-height: 100%; }
  .tab.active { display: flex; animation: tabEnter 0.3s var(--ease); }
  @keyframes tabEnter {
    from { opacity: 0; transform: translate3d(0, 10px, 0) scale(0.992); }
    to { opacity: 1; transform: translate3d(0, 0, 0) scale(1); }
  }

  /* Buttons */
  .btn {
    border: none; border-radius: 11px; padding: 9px 15px; font-weight: 700; font-size: 12.5px;
    cursor: pointer; transition: all 0.22s var(--ease); display: inline-flex; align-items: center; justify-content: center; gap: 7px;
  }
  .btn-primary {
    background: linear-gradient(135deg, #0284c7, #7c3aed); color: #fff;
    box-shadow: 0 4px 18px rgba(56, 189, 248, 0.24);
  }
  .btn-primary:hover { filter: brightness(1.16); transform: translateY(-2px); box-shadow: 0 8px 24px rgba(124, 58, 237, 0.35); }
  .btn-ghost { background: rgba(255,255,255,0.06); color: #e2e8f0; border: 1px solid var(--border); }
  .btn-ghost:hover { border-color: rgba(0, 240, 255, 0.5); background: rgba(0, 240, 255, 0.12); color: #fff; transform: translateY(-1px); }
  .btn-danger { background: rgba(239, 68, 68, 0.16); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.36); }
  .btn-danger:hover { background: var(--red); color: #fff; }
  .btn:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }

  /* FIXED TOGGLE SWITCH (100% zentriert, ragt nie mehr raus!) */
  .switch {
    position: relative; display: inline-block; width: 46px; height: 26px; flex-shrink: 0;
  }
  .switch input { opacity: 0; width: 0; height: 0; position: absolute; }
  .slider {
    position: absolute; inset: 0; cursor: pointer; border-radius: 999px;
    background: #1e293b; border: 1px solid rgba(255,255,255,0.14);
    transition: background 0.26s var(--ease), box-shadow 0.26s var(--ease), border-color 0.26s ease;
  }
  .slider:before {
    content: ""; position: absolute; width: 18px; height: 18px; left: 3px; top: 3px;
    border-radius: 50%; background: #cbd5e1;
    transition: transform 0.3s cubic-bezier(0.34, 1.56, 0.64, 1), background 0.24s ease;
  }
  .switch input:checked + .slider {
    background: linear-gradient(90deg, var(--cyan), var(--purple));
    border-color: transparent; box-shadow: 0 0 14px rgba(0, 240, 255, 0.42);
  }
  .switch input:checked + .slider:before {
    transform: translateX(20px); background: #ffffff;
  }

  /* HOME: Ultra-Clean (nur Performance Client + Spiel starten) */
  .home-wrap { flex: 1; display: flex; flex-direction: column; justify-content: space-between; gap: 22px; }
  .hero {
    flex: 1; min-height: 290px; position: relative; overflow: hidden; border-radius: 26px; padding: 38px 36px;
    background: linear-gradient(130deg, rgba(10, 24, 56, 0.94) 0%, rgba(28, 16, 66, 0.9) 55%, rgba(6, 38, 58, 0.94) 100%);
    border: 1px solid rgba(0, 240, 255, 0.38);
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.5), inset 0 1px 0 rgba(255,255,255,0.14);
    display: flex; flex-direction: column; justify-content: center;
  }
  .hero-tag {
    align-self: flex-start; font-size: 11px; font-weight: 800; letter-spacing: 1.6px;
    color: var(--cyan); background: rgba(0, 240, 255, 0.12); border: 1px solid rgba(0, 240, 255, 0.34);
    padding: 5px 12px; border-radius: 999px; margin-bottom: 14px;
  }
  .hero h1 {
    font-size: 38px; font-weight: 900; letter-spacing: -0.6px; margin-bottom: 10px; line-height: 1.1;
    background: linear-gradient(90deg, #ffffff, #7dd3fc, #c4b5fd);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
  }
  .hero p { color: #cbd5e1; font-size: 14.5px; max-width: 580px; line-height: 1.55; margin-bottom: 22px; }
  .hero-meta { display: flex; flex-wrap: wrap; gap: 10px; }
  .meta-chip {
    padding: 7px 14px; border-radius: 12px; font-size: 12.5px; font-weight: 800;
    background: rgba(4, 9, 22, 0.62); border: 1px solid rgba(148,163,184,0.22); color: #e2e8f0;
  }

  .launch-dock {
    background: rgba(9, 15, 32, 0.92); backdrop-filter: blur(22px);
    border: 1px solid rgba(0, 240, 255, 0.28); border-radius: 22px; padding: 20px 24px;
    display: flex; flex-direction: column; gap: 14px;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.45);
  }
  .status-row { display: flex; justify-content: space-between; align-items: center; font-size: 13px; color: #cbd5e1; }
  .prog-track { height: 9px; border-radius: 99px; background: rgba(255,255,255,0.08); overflow: hidden; }
  .prog-fill {
    height: 100%; width: 0%; border-radius: 99px;
    background: linear-gradient(90deg, var(--cyan), var(--blue), var(--purple));
    box-shadow: 0 0 18px var(--cyan); transition: width 0.35s var(--ease);
  }
  .play-btn {
    width: 100%; height: 64px; border: none; border-radius: 16px;
    background: linear-gradient(90deg, #00c6ff 0%, #2563eb 50%, #8b5cf6 100%);
    background-size: 200% auto; color: #fff; font-size: 21px; font-weight: 900; letter-spacing: 2px;
    cursor: pointer; box-shadow: 0 0 36px rgba(0, 198, 255, 0.38);
    transition: all 0.28s var(--ease);
  }
  .play-btn:hover { background-position: right center; transform: translateY(-2px); box-shadow: 0 0 48px rgba(139, 92, 246, 0.56); }
  .play-btn:disabled { opacity: 0.6; cursor: not-allowed; transform: none; }

  /* Cards, Grids, Inputs */
  .glass-card {
    background: var(--panel); backdrop-filter: blur(18px);
    border: 1px solid var(--border); border-radius: 18px; padding: 18px 20px;
  }
  .section-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; }
  .section-title { font-size: 23px; font-weight: 900; }
  input[type="text"], input[type="password"], select {
    background: rgba(12, 19, 36, 0.95); color: #fff; border: 1px solid rgba(148,163,184,0.25);
    border-radius: 11px; padding: 10px 13px; font-size: 13px; font-weight: 600; outline: none;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
  }
  input:focus, select:focus { border-color: var(--cyan); box-shadow: 0 0 0 3px rgba(0,240,255,0.16); }

  /* Mod-Pakete Grid */
  .pack-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 12px; }
  .pack-card {
    background: linear-gradient(155deg, rgba(16, 25, 48, 0.92), rgba(10, 15, 30, 0.94));
    border: 1px solid var(--border); border-radius: 17px; padding: 16px;
    display: flex; flex-direction: column; gap: 9px; transition: all 0.25s var(--ease);
    position: relative; overflow: hidden;
  }
  .pack-card:hover { transform: translateY(-4px); border-color: var(--pack-accent, var(--cyan)); box-shadow: 0 14px 30px rgba(0,0,0,0.4); }
  .pack-badge {
    align-self: flex-start; font-size: 10px; font-weight: 900; letter-spacing: 0.9px;
    padding: 3px 8px; border-radius: 7px; background: rgba(255,255,255,0.08); color: var(--pack-accent, var(--cyan));
  }
  .pack-name { font-size: 16px; font-weight: 900; }
  .pack-desc { font-size: 12px; color: var(--muted); line-height: 1.45; flex: 1; }

  /* Mod-Hub Cards */
  .cat-pills { display: flex; gap: 8px; flex-wrap: wrap; }
  .pill {
    padding: 7px 14px; border-radius: 999px; border: 1px solid var(--border);
    background: rgba(255,255,255,0.04); color: var(--muted); font-weight: 700; font-size: 12px;
    cursor: pointer; transition: all 0.2s var(--ease);
  }
  .pill:hover { color: #fff; border-color: rgba(0,240,255,0.45); }
  .pill.active {
    background: linear-gradient(135deg, rgba(0,240,255,0.2), rgba(139,92,246,0.28));
    color: #fff; border-color: var(--cyan);
  }
  .mod-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(235px, 1fr)); gap: 12px; }
  .mod-card {
    background: rgba(13, 20, 38, 0.86); border: 1px solid var(--border);
    border-radius: 16px; padding: 15px; display: flex; flex-direction: column; gap: 10px;
    transition: all 0.24s var(--ease);
  }
  .mod-card:hover { transform: translateY(-3px); border-color: rgba(56, 189, 248, 0.45); }
  .mod-card.enabled {
    background: linear-gradient(155deg, rgba(13, 35, 62, 0.94), rgba(26, 20, 60, 0.92));
    border-color: rgba(0, 240, 255, 0.65); box-shadow: 0 0 24px rgba(0, 240, 255, 0.14);
  }
  .mod-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .mod-name { font-size: 14.5px; font-weight: 800; }
  .mod-tag { font-size: 10px; font-weight: 800; padding: 2px 7px; border-radius: 6px; background: rgba(139,92,246,0.24); color: #ddd6fe; }
  .mod-card.enabled .mod-tag { background: rgba(0,240,255,0.2); color: var(--cyan); }
  .mod-desc { font-size: 12px; color: var(--muted); line-height: 1.4; flex: 1; }
  .mod-foot { display: flex; align-items: center; justify-content: space-between; margin-top: 2px; }
  .mod-state { font-size: 11px; font-weight: 700; color: var(--muted); }
  .mod-card.enabled .mod-state { color: var(--green); }

  /* Platform Switcher im Mod-Menü */
  .source-switch {
    display: inline-flex; background: rgba(10, 16, 32, 0.9); border: 1px solid var(--border);
    border-radius: 12px; padding: 4px; gap: 4px;
  }
  .src-btn {
    padding: 7px 16px; border: none; border-radius: 9px; background: transparent;
    color: var(--muted); font-weight: 800; font-size: 12.5px; cursor: pointer; transition: all 0.2s var(--ease);
  }
  .src-btn.active { background: linear-gradient(135deg, #0284c7, #7c3aed); color: #fff; box-shadow: 0 4px 14px rgba(0,240,255,0.22); }

  /* Listen */
  .list-stack { display: flex; flex-direction: column; gap: 9px; }
  .list-row {
    background: rgba(13, 20, 38, 0.86); border: 1px solid var(--border);
    border-radius: 14px; padding: 13px 16px; display: flex; align-items: center; justify-content: space-between; gap: 14px;
    transition: border-color 0.2s ease, transform 0.2s var(--ease);
  }
  .list-row:hover { border-color: rgba(56,189,248,0.36); }
  .row-left { display: flex; align-items: center; gap: 12px; min-width: 0; flex: 1; }
  .mod-icon { width: 40px; height: 40px; border-radius: 10px; background: #1e293b; object-fit: cover; flex-shrink: 0; }
  .row-title { font-weight: 800; font-size: 14px; }
  .row-sub { font-size: 12px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 520px; }

  /* Profile Grid & Version Picker */
  .prof-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 14px; }
  .prof-card {
    background: rgba(13, 20, 38, 0.88); border: 1px solid var(--border); border-radius: 18px;
    padding: 16px; display: flex; flex-direction: column; gap: 12px; transition: all 0.24s var(--ease);
  }
  .prof-card.active {
    border-color: var(--cyan); box-shadow: 0 0 26px rgba(0, 240, 255, 0.16);
    background: linear-gradient(150deg, rgba(14, 32, 60, 0.94), rgba(22, 18, 52, 0.92));
  }
  .version-browser {
    max-height: 190px; overflow-y: auto; border: 1px solid var(--border); border-radius: 12px;
    background: rgba(6, 10, 22, 0.9); padding: 6px; display: grid; grid-template-columns: repeat(auto-fill, minmax(125px, 1fr)); gap: 6px;
  }
  .ver-item {
    padding: 8px 10px; border-radius: 9px; border: 1px solid transparent; background: rgba(255,255,255,0.04);
    color: #cbd5e1; font-size: 12px; font-weight: 700; cursor: pointer; text-align: left;
    display: flex; flex-direction: column; gap: 2px; transition: all 0.16s var(--ease);
  }
  .ver-item:hover { background: rgba(0,240,255,0.12); color: #fff; }
  .ver-item.selected { background: linear-gradient(135deg, rgba(0,240,255,0.24), rgba(139,92,246,0.28)); border-color: var(--cyan); color: #fff; }
  .ver-type { font-size: 9.5px; color: var(--muted); text-transform: uppercase; }

  /* Cosmetics: Capes & Totem Pixel Editor */
  .cosmetic-grid { display: grid; grid-template-columns: 1fr 1.25fr; gap: 16px; }
  .cape-preview-box {
    height: 230px; border-radius: 16px; background: radial-gradient(circle, rgba(0,240,255,0.12), rgba(5,8,18,0.95));
    border: 1px dashed rgba(0,240,255,0.35); display: flex; align-items: center; justify-content: center; flex-direction: column; gap: 10px;
  }
  .cape-preview-box img { max-height: 170px; max-width: 90%; image-rendering: pixelated; border-radius: 8px; box-shadow: 0 12px 30px rgba(0,0,0,0.6); }

  .totem-workspace { display: flex; gap: 18px; flex-wrap: wrap; align-items: flex-start; }
  #totemCanvas {
    width: 272px; height: 272px; border-radius: 14px; cursor: crosshair;
    background-image:
      linear-gradient(45deg, #111827 25%, transparent 25%),
      linear-gradient(-45deg, #111827 25%, transparent 25%),
      linear-gradient(45deg, transparent 75%, #111827 75%),
      linear-gradient(-45deg, transparent 75%, #111827 75%);
    background-size: 16px 16px; background-position: 0 0, 0 8px, 8px -8px, -8px 0;
    background-color: #090e1a;
    border: 2px solid rgba(0, 240, 255, 0.45); image-rendering: pixelated;
    box-shadow: 0 10px 30px rgba(0,0,0,0.45);
  }
  .totem-tools { flex: 1; min-width: 210px; display: flex; flex-direction: column; gap: 10px; }
  .palette { display: flex; flex-wrap: wrap; gap: 6px; }
  .swatch {
    width: 24px; height: 24px; border-radius: 7px; border: 2px solid rgba(255,255,255,0.2);
    cursor: pointer; transition: transform 0.15s ease;
  }
  .swatch:hover { transform: scale(1.16); }

  /* Server & Console */
  .srv-dot { width: 10px; height: 10px; border-radius: 50%; background: #475569; flex-shrink: 0; }
  .srv-dot.online { background: var(--green); box-shadow: 0 0 12px var(--green); }
  .console-box {
    background: #03050a; border: 1px solid rgba(56,189,248,0.25); border-radius: 14px;
    padding: 14px; font-family: 'Cascadia Code', Consolas, monospace; font-size: 12px;
    color: #93c5fd; height: 430px; overflow-y: auto; user-select: text; line-height: 1.5;
  }

  /* Modal (Admin & Profile Editor) */
  .modal-backdrop {
    position: fixed; inset: 0; z-index: 80; background: rgba(2, 5, 12, 0.78); backdrop-filter: blur(10px);
    display: none; align-items: center; justify-content: center; padding: 20px;
  }
  .modal-backdrop.open { display: flex; animation: fadeBg 0.2s ease; }
  @keyframes fadeBg { from { opacity: 0; } to { opacity: 1; } }
  .modal {
    width: 100%; max-width: 580px; background: #0b1224; border: 1px solid rgba(0,240,255,0.38);
    border-radius: 20px; padding: 22px 24px; display: flex; flex-direction: column; gap: 14px;
    box-shadow: 0 24px 60px rgba(0,0,0,0.65); animation: tabEnter 0.25s var(--ease);
  }

  .toast {
    position: fixed; bottom: 22px; right: 24px; z-index: 99;
    background: rgba(12, 20, 40, 0.96); border: 1px solid var(--cyan);
    color: #fff; padding: 12px 18px; border-radius: 13px; font-size: 13px; font-weight: 700;
    box-shadow: 0 10px 30px rgba(0,0,0,0.5), 0 0 20px rgba(0,240,255,0.22);
    opacity: 0; transform: translateY(14px); pointer-events: none; transition: all 0.28s var(--ease);
  }
  .toast.show { opacity: 1; transform: translateY(0); }
</style>
</head>
<body>
  <div class="bg-fx"><div class="orb orb1"></div><div class="orb orb2"></div></div>
  <div class="bg-grid"></div>

  <!-- Topbar -->
  <div class="topbar pywebview-drag-region">
    <div class="brand-mini" onclick="secretLogoClick()" title="GameFusion Client">
      <div class="brand-dot"></div>
      <span>GAMEFUSION CLIENT</span>
      <span class="ver-pill">v4.0 CYBER</span>
      <span id="adminTopBadge" class="admin-pill">ADMIN</span>
    </div>
    <div class="win-btns">
      <button class="win-btn" title="Minimieren" onclick="apiPost('/api/window/minimize')">—</button>
      <button class="win-btn" title="Vollbild (F11)" onclick="apiPost('/api/window/fullscreen')">⛶</button>
      <button class="win-btn close" title="Schließen" onclick="apiPost('/api/window/close')">✕</button>
    </div>
  </div>

  <div class="shell">
    <!-- Sidebar -->
    <aside class="sidebar">
      <div class="profile-card">
        <div class="profile-row">
          <div class="avatar-wrap">
            <img id="skinAvatar" class="avatar" src="https://mc-heads.net/avatar/Steve/64" alt="Skin" />
            <span class="online-dot"></span>
          </div>
          <div>
            <div class="p-name" id="playerName">Nicht angemeldet</div>
            <div class="p-sub" id="playerMode">Microsoft Account</div>
          </div>
        </div>
        <div class="active-prof-chip" onclick="switchTab('profiles')">
          <span id="sideProfName" style="font-weight:800;color:#fff;">VoidSMP Main</span>
          <span id="sideProfMeta" style="color:var(--cyan);font-weight:800;">1.21.11</span>
        </div>
        <button id="loginBtn" class="btn btn-primary" style="width:100%;" onclick="handleLoginClick()">Microsoft Login</button>
      </div>

      <nav class="nav">
        <button class="nav-btn active" data-tab="home" onclick="switchTab('home')"><span>▶ Spielen</span></button>
        <button class="nav-btn" data-tab="profiles" onclick="switchTab('profiles')"><span>🗂 Profile</span></button>
        <button class="nav-btn" data-tab="hub" onclick="switchTab('hub')"><span>🧩 Mod-Hub</span><span class="badge" id="navModBadge">0</span></button>
        <button class="nav-btn" data-tab="store" onclick="switchTab('store')"><span>⚡ Mod-Menü</span></button>
        <button class="nav-btn" data-tab="files" onclick="switchTab('files')"><span>📁 Meine Mods</span></button>
        <button class="nav-btn" data-tab="cosmetics" onclick="switchTab('cosmetics')"><span>✨ Cosmetics</span></button>
        <button class="nav-btn" data-tab="servers" onclick="switchTab('servers')"><span>🌐 Server</span></button>
        <button class="nav-btn" data-tab="settings" onclick="switchTab('settings')"><span>🎵 Einstellungen</span></button>
        <button class="nav-btn" data-tab="console" onclick="switchTab('console')"><span>🖥 Konsole</span></button>
      </nav>

      <div class="side-footer">
        <button class="side-link" onclick="apiPost('/api/open_url', {url:'https://gamefusionyt.pages.dev'})">🌐 gamefusionyt.pages.dev</button>
      </div>
    </aside>

    <!-- Main Content -->
    <main class="main">
      <!-- TAB: SPIELEN (NUR Performance Client + Spiel starten!) -->
      <section id="tab-home" class="tab active">
        <div class="home-wrap">
          <div class="hero">
            <div class="hero-tag">FAST-LAUNCH ENGINE • MAXIMALER FPS-BOOST</div>
            <h1>GAMEFUSION PERFORMANCE CLIENT</h1>
            <p>Dein eigener High-Speed Minecraft Client mit eigenen Profilen, Mod-Paketen, kostenlosen Capes & eigenem Totem-Creator.</p>
            <div class="hero-meta">
              <span class="meta-chip" id="homeProfChip">Profil: VoidSMP Main</span>
              <span class="meta-chip" id="homeVerChip">Version: 1.21.11 • FABRIC</span>
              <span class="meta-chip" id="homeModsChip">0 aktive Mods</span>
            </div>
          </div>

          <div class="launch-dock">
            <div class="status-row">
              <span id="statusText">Bereit zum Starten.</span>
              <span id="statusPct" style="color:var(--cyan);font-weight:900;">0%</span>
            </div>
            <div class="prog-track"><div class="prog-fill" id="progFill"></div></div>
            <button id="playBtn" class="play-btn" onclick="launchGame(null)">SPIEL STARTEN</button>
          </div>
        </div>
      </section>

      <!-- TAB: PROFILE (Eigene Profile, alle MC-Versionen inkl. Snapshots, Loader, RAM) -->
      <section id="tab-profiles" class="tab">
        <div class="section-head">
          <div>
            <div class="section-title">Profile</div>
            <div style="font-size:12.5px;color:var(--muted);">Erstelle Profile mit jeder Minecraft-Version (inkl. Snapshots), Loader & RAM.</div>
          </div>
          <button class="btn btn-primary" onclick="openProfileModal(null)">+ Neues Profil erstellen</button>
        </div>

        <div id="profilesGrid" class="prof-grid"></div>

        <div class="glass-card" style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;">
          <span style="font-size:13px;font-weight:800;">Aktive Profil-Ordner öffnen:</span>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button class="btn btn-ghost" onclick="apiPost('/api/open_folder', {kind:'mods'})">🧩 Mods</button>
            <button class="btn btn-ghost" onclick="apiPost('/api/open_folder', {kind:'resourcepacks'})">🎨 Resourcepacks</button>
            <button class="btn btn-ghost" onclick="apiPost('/api/open_folder', {kind:'schematics'})">📐 Schematics</button>
            <button class="btn btn-ghost" onclick="apiPost('/api/open_folder', {kind:'screenshots'})">📸 Screenshots</button>
          </div>
        </div>
      </section>

      <!-- TAB: MOD-HUB (5 Mod-Pakete + Einzel-Mods) -->
      <section id="tab-hub" class="tab">
        <div class="section-head">
          <div>
            <div class="section-title">Mod-Hub — Pakete & Mods</div>
            <div style="font-size:12.5px;color:var(--muted);">Aktives Profil: <strong id="hubProfInfo" style="color:var(--cyan);">VoidSMP Main</strong></div>
          </div>
          <button class="btn btn-danger" onclick="applyPack('clear')">Alle Mods aus</button>
        </div>

        <div>
          <div style="font-size:13px;font-weight:800;color:var(--cyan);margin-bottom:10px;letter-spacing:0.8px;">MOD-PAKETE (1-KLICK INSTALLER)</div>
          <div id="packsGrid" class="pack-grid"></div>
        </div>

        <div class="cat-pills" style="margin-top:6px;">
          <button class="pill active" onclick="setCategory('all', this)">Alle Mods</button>
          <button class="pill" onclick="setCategory('fps', this)">⚡ FPS & Speed</button>
          <button class="pill" onclick="setCategory('build', this)">🏗 Building (Litematica & Co.)</button>
          <button class="pill" onclick="setCategory('pvp', this)">⚔ PvP</button>
          <button class="pill" onclick="setCategory('smp', this)">🌐 SMP & VoidSMP</button>
        </div>

        <div id="modGrid" class="mod-grid"></div>
      </section>

      <!-- TAB: MOD-MENÜ (Live Auto-Suche + Modrinth / CurseForge Switch) -->
      <section id="tab-store" class="tab">
        <div class="section-head">
          <div>
            <div class="section-title">Mod-Menü</div>
            <div style="font-size:12.5px;color:var(--muted);">Tippe einfach los — die Suche startet automatisch für <strong id="storeMeta" style="color:var(--cyan);">Fabric 1.21.11</strong>.</div>
          </div>
          <div class="source-switch">
            <button id="srcModrinth" class="src-btn active" onclick="setStoreSource('modrinth')">Modrinth</button>
            <button id="srcCurseforge" class="src-btn" onclick="setStoreSource('curseforge')">CurseForge</button>
          </div>
        </div>

        <input type="text" id="storeSearchInput" placeholder="Mod-Namen eingeben (sucht automatisch live)..." oninput="onStoreInput()" />
        <div id="storeResults" class="list-stack"></div>
      </section>

      <!-- TAB: MEINE MODS -->
      <section id="tab-files" class="tab">
        <div class="section-head">
          <div>
            <div class="section-title">Meine Mods</div>
            <div style="font-size:12.5px;color:var(--muted);">Alle installierten Mods im aktiven Profil (<span id="filesProf">VoidSMP Main</span>).</div>
          </div>
          <div style="display:flex;gap:8px;">
            <button class="btn btn-primary" onclick="importJars()">+ Eigene Mod hinzufügen</button>
            <button class="btn btn-ghost" onclick="apiPost('/api/open_folder', {kind:'mods'})">Ordner öffnen</button>
          </div>
        </div>
        <div id="filesList" class="list-stack"></div>
      </section>

      <!-- TAB: COSMETICS (Kostenlose Capes + Eigener Totem-Creator) -->
      <section id="tab-cosmetics" class="tab">
        <div class="section-head">
          <div>
            <div class="section-title">Cosmetics (100% Kostenlos)</div>
            <div style="font-size:12.5px;color:var(--muted);">Lade eigene Capes hoch oder male dein eigenes Totem — wird automatisch als Pack im Profil aktiviert!</div>
          </div>
        </div>

        <div class="cosmetic-grid">
          <!-- Eigene Capes -->
          <div class="glass-card" style="display:flex;flex-direction:column;gap:14px;">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <div>
                <div style="font-size:17px;font-weight:900;">🧥 Eigene Capes</div>
                <div style="font-size:12px;color:var(--muted);">PNG hochladen (64×32 oder HD)</div>
              </div>
              <label class="switch">
                <input type="checkbox" id="capeToggle" onchange="toggleCosmetic('cape', this.checked)">
                <span class="slider"></span>
              </label>
            </div>

            <div class="cape-preview-box" id="capePreviewBox">
              <span style="font-size:12.5px;color:var(--muted);">Noch kein Cape hochgeladen</span>
            </div>

            <input type="file" id="capeFileInput" accept="image/png" style="display:none;" onchange="uploadCapeFile(event)" />
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button class="btn btn-primary" style="flex:1;" onclick="document.getElementById('capeFileInput').click()">⬆ Eigenes Cape hochladen</button>
              <button class="btn btn-ghost" onclick="generateNeonCape()">⚡ GameFusion Cape</button>
            </div>
          </div>

          <!-- Eigener Totem-Creator -->
          <div class="glass-card" style="display:flex;flex-direction:column;gap:14px;">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <div>
                <div style="font-size:17px;font-weight:900;">🗿 Eigener Totem-Creator</div>
                <div style="font-size:12px;color:var(--muted);">Male dein eigenes 16×16 Totem oder lade ein Bild hoch</div>
              </div>
              <label class="switch">
                <input type="checkbox" id="totemToggle" onchange="toggleCosmetic('totem', this.checked)">
                <span class="slider"></span>
              </label>
            </div>

            <div class="totem-workspace">
              <canvas id="totemCanvas" width="16" height="16"></canvas>
              <div class="totem-tools">
                <div style="display:flex;align-items:center;gap:8px;">
                  <input type="color" id="totemColor" value="#00f0ff" style="width:42px;height:36px;border:none;border-radius:8px;background:transparent;cursor:pointer;" />
                  <button class="btn btn-ghost" id="toolDrawBtn" onclick="setTotemTool('draw')">✏ Pinsel</button>
                  <button class="btn btn-ghost" id="toolEraseBtn" onclick="setTotemTool('erase')">🧽 Radierer</button>
                </div>
                <div class="palette" id="totemPalette"></div>
                <label style="display:flex;align-items:center;justify-content:space-between;font-size:12.5px;font-weight:700;padding:4px 0;">
                  <span>Spiegel-Modus (Symmetrie)</span>
                  <label class="switch"><input type="checkbox" id="totemMirror" checked><span class="slider"></span></label>
                </label>
                <div style="display:flex;gap:6px;flex-wrap:wrap;">
                  <button class="btn btn-ghost" onclick="loadTotemTemplate()">Vorlage</button>
                  <button class="btn btn-ghost" onclick="clearTotemCanvas()">Leeren</button>
                  <button class="btn btn-ghost" onclick="document.getElementById('totemFileInput').click()">PNG laden</button>
                  <input type="file" id="totemFileInput" accept="image/png" style="display:none;" onchange="uploadTotemImage(event)" />
                </div>
                <button class="btn btn-primary" style="width:100%;margin-top:4px;" onclick="saveTotemFromCanvas()">💾 Totem speichern & aktivieren</button>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- TAB: SERVER -->
      <section id="tab-servers" class="tab">
        <div class="section-head">
          <div class="section-title">Server & Quick-Join</div>
          <button class="btn btn-ghost" onclick="loadServers(true)">↻ Aktualisieren</button>
        </div>
        <div id="serversList" class="list-stack"></div>
        <div class="glass-card" style="display:flex;gap:10px;align-items:center;">
          <input type="text" id="customServerIp" style="flex:1;" placeholder="Eigene Server-IP eingeben..." />
          <button class="btn btn-primary" onclick="launchGame(document.getElementById('customServerIp').value.trim())">Direkt joinen ▶</button>
        </div>
      </section>

      <!-- TAB: EINSTELLUNGEN (NUR MUSIK + versteckter Admin-Bereich wenn entsperrt!) -->
      <section id="tab-settings" class="tab">
        <div class="section-title">Einstellungen — Musik</div>

        <div class="glass-card" style="display:flex;flex-direction:column;gap:18px;max-width:680px;">
          <div style="display:flex;align-items:center;justify-content:space-between;">
            <div>
              <div style="font-size:16px;font-weight:900;">🎵 Client-Hintergrundmusik</div>
              <div style="font-size:12.5px;color:var(--muted);">Entspannte Musik während du im GameFusion Client bist.</div>
            </div>
            <label class="switch">
              <input type="checkbox" id="musicToggle" onchange="onMusicToggle(this.checked)">
              <span class="slider"></span>
            </label>
          </div>

          <div>
            <div style="display:flex;justify-content:space-between;margin-bottom:8px;">
              <span style="font-weight:800;font-size:13.5px;">Lautstärke</span>
              <span id="musicVolVal" style="color:var(--cyan);font-weight:900;">35%</span>
            </div>
            <input type="range" id="musicVolSlider" min="0" max="100" value="35" style="width:100%;accent-color:#00f0ff;" oninput="onMusicVolInput(this.value)" onchange="saveMusicSettings()" />
          </div>

          <div>
            <div style="font-weight:800;font-size:13.5px;margin-bottom:8px;">Musik-Track wählen</div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button class="pill active" id="track-cyber" onclick="selectMusicTrack('cyber')">⚡ Cyber Pulse</button>
              <button class="pill" id="track-chill" onclick="selectMusicTrack('chill')">🌙 Midnight Lo-Fi</button>
              <button class="pill" id="track-epic" onclick="selectMusicTrack('epic')">🔥 VoidSMP Synth</button>
              <button class="pill" id="track-custom" onclick="document.getElementById('musicFileInput').click()">⬆ Eigene MP3/WAV</button>
              <input type="file" id="musicFileInput" accept="audio/*" style="display:none;" onchange="uploadCustomMusic(event)" />
            </div>
          </div>
        </div>

        <!-- Versteckter Admin-Bereich (erscheint NUR wenn Admin-Modus entsperrt wurde!) -->
        <div id="adminPanel" class="glass-card" style="display:none;max-width:680px;border-color:rgba(239,68,68,0.5);">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;">
            <div>
              <div style="font-size:16px;font-weight:900;color:#fca5a5;">🔐 Admin-Modus (Nur für dich)</div>
              <div style="font-size:12px;color:var(--muted);">Testmodus ohne Microsoft-Login aktivieren.</div>
            </div>
            <button class="btn btn-danger" onclick="lockAdmin()">Admin sperren</button>
          </div>

          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:14px;">
            <span style="font-weight:800;font-size:13.5px;">Singleplayer-Testmodus (ohne Login)</span>
            <label class="switch">
              <input type="checkbox" id="adminOfflineToggle" onchange="saveAdminSettings()">
              <span class="slider"></span>
            </label>
          </div>

          <div style="display:flex;gap:10px;">
            <input type="text" id="adminOfflineName" style="flex:1;" placeholder="Test-Spielername (z. B. GameFusion_YT)" />
            <button class="btn btn-primary" onclick="saveAdminSettings()">Speichern</button>
          </div>
        </div>
      </section>

      <!-- TAB: KONSOLE -->
      <section id="tab-console" class="tab">
        <div class="section-head">
          <div class="section-title">Live-Konsole</div>
          <span style="font-size:12px;color:var(--muted);">Zeigt Start-Protokolle & eventuelle Mod-Fehler live an.</span>
        </div>
        <div id="consoleBox" class="console-box"></div>
      </section>
    </main>
  </div>

  <!-- MODAL: Profil erstellen / bearbeiten -->
  <div id="profileModal" class="modal-backdrop">
    <div class="modal">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <h2 id="profModalTitle" style="font-size:20px;font-weight:900;">Neues Profil erstellen</h2>
        <button class="win-btn" onclick="closeProfileModal()">✕</button>
      </div>
      <input type="hidden" id="editProfId" />

      <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;">
        <div>
          <div style="font-size:11px;font-weight:800;color:var(--muted);margin-bottom:5px;">PROFILNAME</div>
          <input type="text" id="editProfName" style="width:100%;" placeholder="z. B. VoidSMP 1.21.11" />
        </div>
        <div>
          <div style="font-size:11px;font-weight:800;color:var(--muted);margin-bottom:5px;">MOD-LOADER</div>
          <select id="editProfLoader" style="width:100%;">
            <option value="fabric">Fabric (Empfohlen)</option>
            <option value="vanilla">Vanilla (Ohne Mods)</option>
            <option value="forge">Forge</option>
            <option value="neoforge">NeoForge</option>
            <option value="quilt">Quilt</option>
          </select>
        </div>
      </div>

      <div>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;flex-wrap:wrap;gap:6px;">
          <span style="font-size:11px;font-weight:800;color:var(--muted);">MINECRAFT-VERSION (ALLE VERSIONEN & SNAPSHOTS)</span>
          <span id="selectedVerBadge" style="font-size:12px;font-weight:900;color:var(--cyan);">1.21.11</span>
        </div>
        <div style="display:flex;gap:8px;margin-bottom:8px;flex-wrap:wrap;">
          <input type="text" id="verSearchInput" style="flex:1;min-width:160px;padding:7px 10px;" placeholder="Version suchen (z. B. 1.21.11, 25w, 1.8.9)..." oninput="renderVersionBrowser()" />
          <button class="pill active" id="vf-release" onclick="setVerFilter('release', this)">Releases</button>
          <button class="pill" id="vf-snapshot" onclick="setVerFilter('snapshot', this)">Snapshots</button>
          <button class="pill" id="vf-old" onclick="setVerFilter('old', this)">Beta/Alpha</button>
          <button class="pill" id="vf-all" onclick="setVerFilter('all', this)">Alle</button>
        </div>
        <div id="versionBrowser" class="version-browser"></div>
      </div>

      <div>
        <div style="display:flex;justify-content:space-between;margin-bottom:6px;">
          <span style="font-size:12px;font-weight:800;">RAM-Zuweisung</span>
          <span id="editRamVal" style="color:var(--cyan);font-weight:900;">4 GB</span>
        </div>
        <input type="range" id="editProfRam" min="2" max="16" value="4" style="width:100%;accent-color:#00f0ff;" oninput="document.getElementById('editRamVal').textContent=this.value+' GB'" />
      </div>

      <label style="display:flex;align-items:center;justify-content:space-between;font-size:13px;font-weight:700;">
        <span>Fast-Load JVM Flags (Turbo G1GC)</span>
        <label class="switch"><input type="checkbox" id="editProfJvm" checked><span class="slider"></span></label>
      </label>

      <div style="display:flex;justify-content:flex-end;gap:10px;margin-top:4px;">
        <button class="btn btn-ghost" onclick="closeProfileModal()">Abbrechen</button>
        <button class="btn btn-primary" onclick="saveProfileModal()">Profil speichern</button>
      </div>
    </div>
  </div>

  <!-- MODAL: Geheimer Admin-Login -->
  <div id="adminModal" class="modal-backdrop">
    <div class="modal" style="max-width:400px;">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <h2 style="font-size:18px;font-weight:900;">🔐 Admin-Zugang</h2>
        <button class="win-btn" onclick="closeAdminModal()">✕</button>
      </div>
      <div style="font-size:12.5px;color:var(--muted);">Nur für den Client-Owner (schaltet den Testmodus in den Einstellungen frei).</div>
      <input type="password" id="adminPassInput" placeholder="Admin-Passwort eingeben..." onkeydown="if(event.key==='Enter') submitAdminUnlock()" />
      <div style="display:flex;justify-content:flex-end;gap:8px;">
        <button class="btn btn-ghost" onclick="closeAdminModal()">Abbrechen</button>
        <button class="btn btn-primary" onclick="submitAdminUnlock()">Entsperren</button>
      </div>
    </div>
  </div>

  <div id="toast" class="toast"></div>
  <audio id="customAudioEl" loop></audio>

<script>
let state = null;
let allVersions = [];
let selectedModalVersion = '1.21.11';
let verFilter = 'release';
let currentCategory = 'all';
let storeSource = 'modrinth';
let storeTimer = null;
let toastTimer = null;
let logoClicks = 0;
let logoClickTimer = null;

// Diff-Signaturen, damit DOM & Animationen beim Polling nie flackern!
let sigPacks = '', sigCatalog = '', sigFiles = '', sigProfiles = '', sigConsole = '';

function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 3400);
}

async function apiGet(url) { return await (await fetch(url)).json(); }
async function apiPost(url, body = {}) {
  return await (await fetch(url, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  })).json();
}

function switchTab(id) {
  document.querySelectorAll('.tab').forEach(el => el.classList.remove('active'));
  document.querySelectorAll('.nav-btn').forEach(el => el.classList.remove('active'));
  document.getElementById('tab-' + id).classList.add('active');
  document.querySelector(`.nav-btn[data-tab="${id}"]`).classList.add('active');
  if (id === 'servers') loadServers(false);
  if (id === 'store' && !document.getElementById('storeResults').innerHTML) searchStore();
}

// F11 Fullscreen & Strg+Shift+A Admin Shortcut
document.addEventListener('keydown', (e) => {
  if (e.key === 'F11') { e.preventDefault(); apiPost('/api/window/fullscreen'); }
  if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === 'a') { e.preventDefault(); openAdminModal(); }
});

function secretLogoClick() {
  logoClicks++;
  clearTimeout(logoClickTimer);
  logoClickTimer = setTimeout(() => logoClicks = 0, 1500);
  if (logoClicks >= 5) {
    logoClicks = 0;
    openAdminModal();
  }
}

function openAdminModal() {
  if (state && state.admin.unlocked) { switchTab('settings'); showToast('Admin-Modus ist bereits aktiv.'); return; }
  document.getElementById('adminPassInput').value = '';
  document.getElementById('adminModal').classList.add('open');
  setTimeout(() => document.getElementById('adminPassInput').focus(), 60);
}
function closeAdminModal() { document.getElementById('adminModal').classList.remove('open'); }

async function submitAdminUnlock() {
  const pw = document.getElementById('adminPassInput').value;
  const res = await apiPost('/api/admin/unlock', { password: pw });
  showToast(res.message);
  if (res.ok) { closeAdminModal(); await refreshState(); switchTab('settings'); }
}

async function lockAdmin() {
  const res = await apiPost('/api/admin/lock');
  showToast(res.message);
  await refreshState();
}

async function saveAdminSettings() {
  const res = await apiPost('/api/admin/settings', {
    offline_test: document.getElementById('adminOfflineToggle').checked,
    offline_name: document.getElementById('adminOfflineName').value.trim(),
  });
  showToast(res.message);
  await refreshState();
}

// ==========================================
// STATE SYNC (SMOOTH, OHNE FLACKERN)
// ==========================================
async function refreshState() {
  try {
    state = await apiGet('/api/state');
    renderAll();
  } catch (e) {}
}

function renderAll() {
  if (!state) return;
  const prof = state.active_profile;
  const acc = state.account;

  document.getElementById('adminTopBadge').classList.toggle('show', !!state.admin.unlocked);
  document.getElementById('adminPanel').style.display = state.admin.unlocked ? 'block' : 'none';
  if (state.admin.unlocked) {
    document.getElementById('adminOfflineToggle').checked = !!state.admin.offline_test;
    const ain = document.getElementById('adminOfflineName');
    if (document.activeElement !== ain && !ain.value) ain.value = state.admin.offline_name || 'GameFusion_YT';
  }

  document.getElementById('playerName').textContent = (acc.logged_in || state.admin.offline_test) ? acc.display_name : 'Nicht angemeldet';
  document.getElementById('playerMode').textContent = state.admin.offline_test ? 'Admin-Testmodus' : (acc.logged_in ? 'Microsoft Online' : 'Bitte anmelden');

  const skinUser = (acc.logged_in || state.admin.offline_test) ? acc.display_name : 'Steve';
  const av = document.getElementById('skinAvatar');
  if (av.dataset.user !== skinUser) { av.dataset.user = skinUser; av.src = `https://mc-heads.net/avatar/${encodeURIComponent(skinUser)}/64`; }

  document.getElementById('sideProfName').textContent = prof.name;
  document.getElementById('sideProfMeta').textContent = `${prof.version} • ${prof.loader.toUpperCase()}`;

  const loginBtn = document.getElementById('loginBtn');
  if (acc.logged_in) {
    loginBtn.textContent = 'Ausloggen (' + acc.name + ')';
    loginBtn.className = 'btn btn-ghost';
  } else {
    loginBtn.textContent = acc.login_active ? 'Warte auf Browser...' : 'Microsoft Login';
    loginBtn.className = 'btn btn-primary';
  }

  // Home
  document.getElementById('homeProfChip').textContent = `Profil: ${prof.name}`;
  document.getElementById('homeVerChip').textContent = `Version: ${prof.version} • ${prof.loader.toUpperCase()} • ${prof.ram} GB RAM`;
  document.getElementById('homeModsChip').textContent = `${state.active_mods_count} aktive Mods`;
  document.getElementById('navModBadge').textContent = state.active_mods_count;

  document.getElementById('hubProfInfo').textContent = `${prof.name} (${prof.version} • ${prof.loader.toUpperCase()})`;
  document.getElementById('storeMeta').textContent = `${prof.loader === 'vanilla' ? 'Fabric' : prof.loader.toUpperCase()} ${prof.version}`;
  document.getElementById('filesProf').textContent = `${prof.name} (${prof.version})`;

  document.getElementById('statusText').textContent = state.status;
  const pct = Math.round((state.progress || 0) * 100);
  document.getElementById('statusPct').textContent = pct + '%';
  document.getElementById('progFill').style.width = pct + '%';

  const playBtn = document.getElementById('playBtn');
  playBtn.disabled = !!state.is_launching;
  playBtn.textContent = state.is_launching ? 'SPIEL WIRD GESTARTET...' : 'SPIEL STARTEN';

  // Cosmetics Toggles & Preview
  document.getElementById('capeToggle').checked = !!state.cosmetics.cape_enabled;
  document.getElementById('totemToggle').checked = !!state.cosmetics.totem_enabled;
  updateCapePreview();

  // Music UI Sync
  document.getElementById('musicToggle').checked = !!state.music.enabled;
  const volS = document.getElementById('musicVolSlider');
  if (document.activeElement !== volS) {
    volS.value = state.music.volume;
    document.getElementById('musicVolVal').textContent = state.music.volume + '%';
  }
  ['cyber', 'chill', 'epic', 'custom'].forEach(t => {
    const el = document.getElementById('track-' + t);
    if (el) el.classList.toggle('active', state.music.track === t);
  });

  renderProfiles();
  renderPacks();
  renderModHub();
  renderFiles();
  renderConsole();
}

// ==========================================
// PROFILE & ALLE MINECRAFT-VERSIONEN
// ==========================================
function renderProfiles() {
  const sig = JSON.stringify({ p: state.profiles, a: state.active_profile.id });
  if (sig === sigProfiles) return;
  sigProfiles = sig;

  const grid = document.getElementById('profilesGrid');
  grid.innerHTML = state.profiles.map(p => {
    const isAct = p.id === state.active_profile.id;
    return `
      <div class="prof-card ${isAct ? 'active' : ''}">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <div style="font-size:16px;font-weight:900;">${p.name}</div>
          <span class="mod-tag">${p.loader.toUpperCase()}</span>
        </div>
        <div style="font-size:12.5px;color:var(--muted);">
          Version: <strong style="color:#fff;">${p.version}</strong> • RAM: <strong style="color:var(--cyan);">${p.ram} GB</strong>
        </div>
        <div style="display:flex;gap:8px;margin-top:4px;">
          <button class="btn ${isAct ? 'btn-ghost' : 'btn-primary'}" style="flex:1;" onclick="selectProfile('${p.id}')">${isAct ? '✓ Aktiv' : 'Auswählen'}</button>
          <button class="btn btn-ghost" onclick="openProfileModal('${p.id}')">Bearbeiten</button>
          ${state.profiles.length > 1 ? `<button class="btn btn-danger" onclick="deleteProfile('${p.id}')">✕</button>` : ''}
        </div>
      </div>
    `;
  }).join('');
}

async function selectProfile(id) {
  const res = await apiPost('/api/profiles/select', { id });
  showToast(res.message);
  sigCatalog = ''; sigFiles = '';
  await refreshState();
}

async function deleteProfile(id) {
  const res = await apiPost('/api/profiles/delete', { id });
  showToast(res.message);
  await refreshState();
}

async function loadAllVersions() {
  if (allVersions.length > 20) return;
  const res = await apiGet('/api/versions');
  if (res.versions && res.versions.length) allVersions = res.versions;
}

async function openProfileModal(editId) {
  await loadAllVersions();
  const prof = editId ? state.profiles.find(p => p.id === editId) : null;
  document.getElementById('profModalTitle').textContent = prof ? 'Profil bearbeiten' : 'Neues Profil erstellen';
  document.getElementById('editProfId').value = prof ? prof.id : '';
  document.getElementById('editProfName').value = prof ? prof.name : '';
  document.getElementById('editProfLoader').value = prof ? prof.loader : 'fabric';
  document.getElementById('editProfRam').value = prof ? prof.ram : 4;
  document.getElementById('editRamVal').textContent = (prof ? prof.ram : 4) + ' GB';
  document.getElementById('editProfJvm').checked = prof ? !!prof.fast_jvm : true;
  selectedModalVersion = prof ? prof.version : '1.21.11';
  document.getElementById('selectedVerBadge').textContent = selectedModalVersion;
  document.getElementById('verSearchInput').value = '';
  renderVersionBrowser();
  document.getElementById('profileModal').classList.add('open');
}

function closeProfileModal() { document.getElementById('profileModal').classList.remove('open'); }

function setVerFilter(f, btn) {
  verFilter = f;
  ['vf-release', 'vf-snapshot', 'vf-old', 'vf-all'].forEach(id => document.getElementById(id).classList.remove('active'));
  btn.classList.add('active');
  renderVersionBrowser();
}

function renderVersionBrowser() {
  const q = document.getElementById('verSearchInput').value.trim().toLowerCase();
  const filtered = allVersions.filter(v => {
    if (q && !v.id.toLowerCase().includes(q)) return false;
    if (verFilter === 'release') return v.type === 'release';
    if (verFilter === 'snapshot') return v.type === 'snapshot';
    if (verFilter === 'old') return v.type === 'old_beta' || v.type === 'old_alpha';
    return true;
  }).slice(0, 120);

  const box = document.getElementById('versionBrowser');
  box.innerHTML = filtered.map(v => `
    <button class="ver-item ${v.id === selectedModalVersion ? 'selected' : ''}" onclick="pickModalVersion('${v.id}')">
      <span>${v.id}</span>
      <span class="ver-type">${v.type}</span>
    </button>
  `).join('') || `<div style="padding:12px;color:var(--muted);font-size:12px;">Keine Version gefunden.</div>`;
}

function pickModalVersion(vid) {
  selectedModalVersion = vid;
  document.getElementById('selectedVerBadge').textContent = vid;
  renderVersionBrowser();
}

async function saveProfileModal() {
  const res = await apiPost('/api/profiles/save', {
    id: document.getElementById('editProfId').value,
    name: document.getElementById('editProfName').value,
    version: selectedModalVersion,
    loader: document.getElementById('editProfLoader').value,
    ram: parseInt(document.getElementById('editProfRam').value),
    fast_jvm: document.getElementById('editProfJvm').checked,
  });
  showToast(res.message);
  if (res.ok) { closeProfileModal(); sigProfiles = ''; sigCatalog = ''; sigFiles = ''; await refreshState(); }
}

// ==========================================
// MOD-HUB: 5 MOD-PAKETE + EINZEL-MODS
// ==========================================
function renderPacks() {
  const sig = JSON.stringify(state.packs);
  if (sig === sigPacks) return;
  sigPacks = sig;
  document.getElementById('packsGrid').innerHTML = state.packs.map(pk => `
    <div class="pack-card" style="--pack-accent:${pk.accent};">
      <span class="pack-badge">${pk.badge}</span>
      <div class="pack-name">${pk.name}</div>
      <div class="pack-desc">${pk.desc}</div>
      <button class="btn btn-primary" style="width:100%;margin-top:4px;" onclick="applyPack('${pk.id}')">Paket aktivieren</button>
    </div>
  `).join('');
}

function setCategory(cat, btn) {
  currentCategory = cat;
  document.querySelectorAll('#tab-hub .pill').forEach(p => p.classList.remove('active'));
  btn.classList.add('active');
  sigCatalog = '';
  renderModHub();
}

function renderModHub() {
  const items = state.catalog.filter(m => currentCategory === 'all' || m.cat === currentCategory);
  const sig = JSON.stringify(items);
  if (sig === sigCatalog) return;
  sigCatalog = sig;

  document.getElementById('modGrid').innerHTML = items.map(m => `
    <div class="mod-card ${m.enabled ? 'enabled' : ''}">
      <div class="mod-top">
        <div class="mod-name">${m.name}</div>
        <span class="mod-tag">${m.tag}</span>
      </div>
      <div class="mod-desc">${m.desc}</div>
      <div class="mod-foot">
        <span class="mod-state">${m.busy ? 'Lädt...' : (m.enabled ? '● Aktiv' : (m.installed ? '○ Aus' : 'Auswählbar'))}</span>
        <label class="switch">
          <input type="checkbox" ${m.enabled ? 'checked' : ''} ${m.busy ? 'disabled' : ''} onchange="toggleCatalogMod('${m.slug}', this.checked)">
          <span class="slider"></span>
        </label>
      </div>
    </div>
  `).join('');
}

async function toggleCatalogMod(slug, enabled) {
  showToast(enabled ? `Lade ${slug}...` : `Deaktiviere ${slug}...`);
  const res = await apiPost('/api/mods/toggle', { slug, enabled });
  showToast(res.message || 'Fertig!');
  sigCatalog = ''; sigFiles = '';
  await refreshState();
}

async function applyPack(packId) {
  showToast('Mod-Paket wird eingerichtet...');
  const res = await apiPost('/api/mods/pack', { pack_id: packId });
  showToast(res.message || 'Fertig!');
  sigCatalog = ''; sigFiles = '';
  await refreshState();
}

// ==========================================
// MOD-MENÜ (AUTO-SUCHE + MODRINTH / CURSEFORGE)
// ==========================================
function setStoreSource(src) {
  storeSource = src;
  document.getElementById('srcModrinth').classList.toggle('active', src === 'modrinth');
  document.getElementById('srcCurseforge').classList.toggle('active', src === 'curseforge');
  searchStore();
}

function onStoreInput() {
  clearTimeout(storeTimer);
  storeTimer = setTimeout(() => searchStore(), 320);
}

async function searchStore() {
  const q = document.getElementById('storeSearchInput').value;
  const box = document.getElementById('storeResults');
  box.innerHTML = `<div class="glass-card" style="color:var(--muted);">Suche auf ${storeSource === 'curseforge' ? 'CurseForge' : 'Modrinth'}...</div>`;
  try {
    const res = await apiPost('/api/store/search', { query: q, source: storeSource });
    if (!res.ok && res.message) {
      box.innerHTML = `<div class="glass-card" style="color:#fca5a5;">${res.message}</div>`;
      return;
    }
    if (!res.hits || !res.hits.length) {
      box.innerHTML = `<div class="glass-card" style="color:var(--muted);">Keine Mods für ${res.loader.toUpperCase()} ${res.version} gefunden.</div>`;
      return;
    }
    box.innerHTML = res.hits.map(h => `
      <div class="list-row">
        <div class="row-left">
          <img class="mod-icon" src="${h.icon || ''}" onerror="this.style.display='none'" />
          <div style="min-width:0;">
            <div class="row-title">${h.title}</div>
            <div class="row-sub">${h.desc}</div>
          </div>
        </div>
        <button class="btn btn-primary" onclick="installFromStore('${h.id}', '${h.title.replace(/'/g, "\\'")}', '${h.source}', '${(h.web_url || '').replace(/'/g, "\\'")}', this)">Installieren</button>
      </div>
    `).join('');
  } catch (e) {
    box.innerHTML = `<div class="glass-card" style="color:#fca5a5;">Suchfehler — bitte erneut versuchen.</div>`;
  }
}

async function installFromStore(id, title, source, webUrl, btn) {
  btn.disabled = true; btn.textContent = 'Lädt...';
  const res = await apiPost('/api/store/install', { project_id: id, title, source, web_url: webUrl });
  showToast(res.message || 'Fertig!');
  btn.textContent = res.ok ? 'Installiert ✓' : 'Nochmal';
  if (!res.ok) btn.disabled = false;
  sigFiles = ''; sigCatalog = '';
  await refreshState();
}

// ==========================================
// MEINE MODS
// ==========================================
function renderFiles() {
  const sig = JSON.stringify(state.files);
  if (sig === sigFiles) return;
  sigFiles = sig;
  const box = document.getElementById('filesList');
  if (!state.files.length) {
    box.innerHTML = `<div class="glass-card" style="text-align:center;color:var(--muted);padding:32px;">Noch keine Mods in diesem Profil. Wähle ein Paket im <strong>Mod-Hub</strong> oder suche im <strong>Mod-Menü</strong>!</div>`;
    return;
  }
  box.innerHTML = state.files.map(f => `
    <div class="list-row">
      <div class="row-left">
        <div>
          <div class="row-title" style="color:${f.enabled ? '#fff' : '#64748b'}">${f.display}</div>
          <div class="row-sub">${f.size} • ${f.enabled ? 'Aktiv' : 'Aus'}</div>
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

async function toggleFile(filename) { await apiPost('/api/mods/toggle_file', { filename }); sigFiles = ''; sigCatalog = ''; await refreshState(); }
async function deleteFile(filename) { await apiPost('/api/mods/delete_file', { filename }); showToast('Mod gelöscht.'); sigFiles = ''; sigCatalog = ''; await refreshState(); }
async function importJars() { const res = await apiPost('/api/mods/import'); if (res.message) showToast(res.message); sigFiles = ''; await refreshState(); }

// ==========================================
// COSMETICS: CAPES & 16x16 TOTEM-CREATOR
// ==========================================
let lastCapeTs = 0;
function updateCapePreview() {
  const box = document.getElementById('capePreviewBox');
  if (state.cosmetics.has_cape) {
    if (!box.querySelector('img')) {
      box.innerHTML = `<img id="capePreviewImg" src="/api/cosmetics/image?kind=cape&t=${Date.now()}" alt="Cape" /><span style="font-size:11.5px;color:var(--cyan);font-weight:700;">${state.cosmetics.cape_name || 'Eigenes Cape'}</span>`;
    }
  }
}

function uploadCapeFile(ev) {
  const file = ev.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = async () => {
    const res = await apiPost('/api/cosmetics/save', { kind: 'cape', data_url: reader.result, name: file.name });
    showToast(res.message);
    document.getElementById('capePreviewBox').innerHTML = `<img src="${reader.result}" alt="Cape" /><span style="font-size:11.5px;color:var(--cyan);font-weight:700;">${file.name}</span>`;
    await refreshState();
  };
  reader.readAsDataURL(file);
}

async function generateNeonCape() {
  const c = document.createElement('canvas'); c.width = 64; c.height = 32;
  const ctx = c.getContext('2d');
  const g = ctx.createLinearGradient(0, 0, 64, 32);
  g.addColorStop(0, '#0284c7'); g.addColorStop(0.5, '#1e1b4b'); g.addColorStop(1, '#8b5cf6');
  ctx.fillStyle = g; ctx.fillRect(0, 0, 64, 32);
  ctx.fillStyle = '#00f0ff';
  // Neon GF Emblem
  ctx.fillRect(3, 5, 6, 2); ctx.fillRect(3, 5, 2, 10); ctx.fillRect(3, 13, 6, 2); ctx.fillRect(7, 10, 2, 5);
  const url = c.toDataURL('image/png');
  const res = await apiPost('/api/cosmetics/save', { kind: 'cape', data_url: url, name: 'GameFusion Neon Cape' });
  showToast(res.message);
  document.getElementById('capePreviewBox').innerHTML = `<img src="${url}" alt="Cape" /><span style="font-size:11.5px;color:var(--cyan);font-weight:700;">GameFusion Neon Cape</span>`;
  await refreshState();
}

async function toggleCosmetic(kind, enabled) {
  const res = await apiPost('/api/cosmetics/toggle', { kind, enabled });
  showToast(res.message);
  await refreshState();
}

// 16x16 Totem Pixel Editor
const tCanvas = document.getElementById('totemCanvas');
const tCtx = tCanvas.getContext('2d');
let totemTool = 'draw', isPainting = false;

const PALETTE = ['#00f0ff', '#2563eb', '#8b5cf6', '#facc15', '#f59e0b', '#22c55e', '#ef4444', '#ffffff', '#94a3b8', '#0f172a'];
document.getElementById('totemPalette').innerHTML = PALETTE.map(c =>
  `<div class="swatch" style="background:${c};" onclick="document.getElementById('totemColor').value='${c}';setTotemTool('draw')"></div>`
).join('');

function setTotemTool(tool) {
  totemTool = tool;
  document.getElementById('toolDrawBtn').style.borderColor = tool === 'draw' ? 'var(--cyan)' : '';
  document.getElementById('toolEraseBtn').style.borderColor = tool === 'erase' ? 'var(--cyan)' : '';
}

function paintPixel(ev) {
  const rect = tCanvas.getBoundingClientRect();
  const x = Math.floor(((ev.clientX - rect.left) / rect.width) * 16);
  const y = Math.floor(((ev.clientY - rect.top) / rect.height) * 16);
  if (x < 0 || x > 15 || y < 0 || y > 15) return;
  const mirror = document.getElementById('totemMirror').checked;
  const col = document.getElementById('totemColor').value;

  const apply = (px, py) => {
    if (totemTool === 'erase') tCtx.clearRect(px, py, 1, 1);
    else { tCtx.fillStyle = col; tCtx.fillRect(px, py, 1, 1); }
  };
  apply(x, y);
  if (mirror) apply(15 - x, y);
}

tCanvas.addEventListener('mousedown', (e) => { isPainting = true; paintPixel(e); });
window.addEventListener('mouseup', () => { isPainting = false; });
tCanvas.addEventListener('mousemove', (e) => { if (isPainting) paintPixel(e); });

function clearTotemCanvas() { tCtx.clearRect(0, 0, 16, 16); }

function loadTotemTemplate() {
  clearTotemCanvas();
  // Klassische GameFusion Cyber-Totem Silhouette (16x16)
  const pixels = [
    [6,2,'#00f0ff'],[7,2,'#00f0ff'],[8,2,'#00f0ff'],[9,2,'#00f0ff'],
    [5,3,'#38bdf8'],[6,3,'#0ea5e9'],[7,3,'#0ea5e9'],[8,3,'#0ea5e9'],[9,3,'#0ea5e9'],[10,3,'#38bdf8'],
    [5,4,'#0284c7'],[6,4,'#22c55e'],[7,4,'#0ea5e9'],[8,4,'#0ea5e9'],[9,4,'#22c55e'],[10,4,'#0284c7'],
    [5,5,'#0284c7'],[6,5,'#0ea5e9'],[7,5,'#00f0ff'],[8,5,'#00f0ff'],[9,5,'#0ea5e9'],[10,5,'#0284c7'],
    [2,6,'#8b5cf6'],[3,6,'#7c3aed'],[4,6,'#38bdf8'],[5,6,'#0284c7'],[6,6,'#0ea5e9'],[7,6,'#0ea5e9'],[8,6,'#0ea5e9'],[9,6,'#0ea5e9'],[10,6,'#0284c7'],[11,6,'#38bdf8'],[12,6,'#7c3aed'],[13,6,'#8b5cf6'],
    [3,7,'#6d28d9'],[4,7,'#38bdf8'],[5,7,'#0284c7'],[6,7,'#00f0ff'],[7,7,'#0ea5e9'],[8,7,'#0ea5e9'],[9,7,'#00f0ff'],[10,7,'#0284c7'],[11,7,'#38bdf8'],[12,7,'#6d28d9'],
    [5,8,'#0284c7'],[6,8,'#0ea5e9'],[7,8,'#00f0ff'],[8,8,'#00f0ff'],[9,8,'#0ea5e9'],[10,8,'#0284c7'],
    [5,9,'#1d4ed8'],[6,9,'#0284c7'],[7,9,'#0ea5e9'],[8,9,'#0ea5e9'],[9,9,'#0284c7'],[10,9,'#1d4ed8'],
    [6,10,'#1d4ed8'],[7,10,'#0284c7'],[8,10,'#0284c7'],[9,10,'#1d4ed8'],
    [6,11,'#1e3a8a'],[7,11,'#1d4ed8'],[8,11,'#1d4ed8'],[9,11,'#1e3a8a'],
    [6,12,'#8b5cf6'],[7,12,'#38bdf8'],[8,12,'#38bdf8'],[9,12,'#8b5cf6'],
    [7,13,'#00f0ff'],[8,13,'#00f0ff'],
  ];
  pixels.forEach(([x, y, c]) => { tCtx.fillStyle = c; tCtx.fillRect(x, y, 1, 1); });
}

function uploadTotemImage(ev) {
  const file = ev.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    const img = new Image();
    img.onload = () => {
      clearTotemCanvas();
      tCtx.imageSmoothingEnabled = false;
      tCtx.drawImage(img, 0, 0, 16, 16);
      showToast('Bild in den Totem-Editor geladen! Klicke auf Speichern.');
    };
    img.src = reader.result;
  };
  reader.readAsDataURL(file);
}

async function saveTotemFromCanvas() {
  const url = tCanvas.toDataURL('image/png');
  const res = await apiPost('/api/cosmetics/save', { kind: 'totem', data_url: url, name: 'Eigenes Totem' });
  showToast(res.message);
  await refreshState();
}

// ==========================================
// EINGEBAUTE CLIENT-MUSIK (WEB AUDIO + MP3)
// ==========================================
let audioCtx = null, synthTimer = null, masterGain = null, stepIdx = 0;
const TRACK_PATTERNS = {
  cyber: { bpm: 112, notes: [130.8, 164.8, 196.0, 246.9, 146.8, 196.0, 220.0, 261.6] },
  chill: { bpm: 78,  notes: [174.6, 220.0, 261.6, 329.6, 164.8, 196.0, 246.9, 293.7] },
  epic:  { bpm: 126, notes: [110.0, 130.8, 164.8, 220.0, 98.0,  146.8, 196.0, 246.9] },
};

function stopMusicEngine() {
  clearInterval(synthTimer); synthTimer = null;
  const el = document.getElementById('customAudioEl');
  el.pause();
}

function startMusicEngine() {
  stopMusicEngine();
  if (!state || !state.music.enabled) return;
  const vol = (state.music.volume || 35) / 100;

  if (state.music.track === 'custom' && state.music.custom_file) {
    const el = document.getElementById('customAudioEl');
    el.src = '/api/music/custom?t=' + Date.now();
    el.volume = vol;
    el.play().catch(() => {});
    return;
  }

  if (!audioCtx) {
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    masterGain = audioCtx.createGain();
    masterGain.connect(audioCtx.destination);
  }
  if (audioCtx.state === 'suspended') audioCtx.resume();
  masterGain.gain.setTargetAtTime(vol * 0.22, audioCtx.currentTime, 0.08);

  const pat = TRACK_PATTERNS[state.music.track] || TRACK_PATTERNS.cyber;
  const intervalMs = (60 / pat.bpm) * 500;
  synthTimer = setInterval(() => {
    if (!audioCtx || !state.music.enabled) return;
    const freq = pat.notes[stepIdx % pat.notes.length];
    stepIdx++;
    const osc = audioCtx.createOscillator();
    const g = audioCtx.createGain();
    osc.type = state.music.track === 'chill' ? 'sine' : 'triangle';
    osc.frequency.setValueAtTime(freq, audioCtx.currentTime);
    g.gain.setValueAtTime(0.001, audioCtx.currentTime);
    g.gain.exponentialRampToValueAtTime(0.35, audioCtx.currentTime + 0.05);
    g.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + (intervalMs / 1000) * 1.4);
    osc.connect(g); g.connect(masterGain);
    osc.start(); osc.stop(audioCtx.currentTime + (intervalMs / 1000) * 1.5);
  }, intervalMs);
}

async function onMusicToggle(enabled) {
  await apiPost('/api/music/settings', { enabled });
  await refreshState();
  if (enabled) startMusicEngine(); else stopMusicEngine();
}

function onMusicVolInput(val) {
  document.getElementById('musicVolVal').textContent = val + '%';
  const v = parseInt(val) / 100;
  if (masterGain && audioCtx) masterGain.gain.setTargetAtTime(v * 0.22, audioCtx.currentTime, 0.05);
  document.getElementById('customAudioEl').volume = v;
}

async function saveMusicSettings() {
  await apiPost('/api/music/settings', { volume: parseInt(document.getElementById('musicVolSlider').value) });
}

async function selectMusicTrack(track) {
  await apiPost('/api/music/settings', { track, enabled: true });
  await refreshState();
  startMusicEngine();
  showToast('Musik-Track gewechselt!');
}

function uploadCustomMusic(ev) {
  const file = ev.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = async () => {
    const res = await apiPost('/api/music/upload', { data_url: reader.result, filename: file.name });
    showToast(res.message);
    await refreshState();
    startMusicEngine();
  };
  reader.readAsDataURL(file);
}

// ==========================================
// SERVER, LOGIN, START & KONSOLE
// ==========================================
async function loadServers(force) {
  const box = document.getElementById('serversList');
  if (!box.innerHTML || force) box.innerHTML = `<div class="glass-card" style="color:var(--muted);">Pinge Server...</div>`;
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
    const res = await apiPost('/api/logout'); showToast(res.message); await refreshState();
  } else {
    const res = await apiPost('/api/login'); showToast(res.message); await refreshState();
  }
}

async function launchGame(serverIp) {
  if (serverIp) switchTab('home');
  const res = await apiPost('/api/launch', { server_ip: serverIp });
  showToast(res.message);
  await refreshState();
}

function renderConsole() {
  const text = state.logs.join('\n');
  if (text === sigConsole) return;
  sigConsole = text;
  const box = document.getElementById('consoleBox');
  box.textContent = text;
  box.scrollTop = box.scrollHeight;
}

// Init
loadTotemTemplate();
setTotemTool('draw');
refreshState().then(() => { if (state && state.music.enabled) startMusicEngine(); });
setInterval(refreshState, 1200);
</script>
</body>
</html>
"""


# ==========================================
# LOKALER SERVER + WEBVIEW START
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

        def _send_bytes(self, data, mime):
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json(self):
            length = int(self.headers.get("Content-Length", "0"))
            return json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            if path == "/":
                self._send_bytes(HTML_UI.encode("utf-8"), "text/html; charset=utf-8")
            elif path == "/api/state":
                self._send_json(backend.get_state())
            elif path == "/api/versions":
                self._send_json(backend.get_all_versions())
            elif path == "/api/servers":
                self._send_json(backend.get_server_statuses())
            elif path == "/api/cosmetics/image":
                qs = parse_qs(parsed.query)
                kind = (qs.get("kind") or ["cape"])[0]
                fp = COSMETICS_DIR / f"{kind}.png"
                if fp.exists():
                    self._send_bytes(fp.read_bytes(), "image/png")
                else:
                    self._send_json({"error": "not found"}, 404)
            elif path == "/api/music/custom":
                cf = backend.config["music"].get("custom_file")
                fp = MUSIC_DIR / cf if cf else None
                if fp and fp.exists():
                    mime = "audio/wav" if fp.suffix == ".wav" else ("audio/ogg" if fp.suffix == ".ogg" else "audio/mpeg")
                    self._send_bytes(fp.read_bytes(), mime)
                else:
                    self._send_json({"error": "not found"}, 404)
            else:
                self._send_json({"error": "not found"}, 404)

        def do_POST(self):
            path = urlparse(self.path).path
            body = self._read_json()
            try:
                if path == "/api/profiles/select":
                    self._send_json(backend.select_profile(body.get("id", "")))
                elif path == "/api/profiles/save":
                    self._send_json(backend.save_profile(body))
                elif path == "/api/profiles/delete":
                    self._send_json(backend.delete_profile(body.get("id", "")))
                elif path == "/api/mods/toggle":
                    self._send_json(backend.toggle_catalog_mod(body.get("slug", ""), bool(body.get("enabled"))))
                elif path == "/api/mods/pack":
                    self._send_json(backend.apply_mod_pack(body.get("pack_id", "")))
                elif path == "/api/mods/toggle_file":
                    self._send_json(backend.toggle_file(body.get("filename", "")))
                elif path == "/api/mods/delete_file":
                    self._send_json(backend.delete_file(body.get("filename", "")))
                elif path == "/api/mods/import":
                    self._send_json(backend.import_jar_files())
                elif path == "/api/store/search":
                    self._send_json(backend.search_store(body.get("query", ""), body.get("source", "modrinth")))
                elif path == "/api/store/install":
                    self._send_json(backend.install_store_mod(body.get("project_id", ""), body.get("title", "Mod"), body.get("source", "modrinth"), body.get("web_url", "")))
                elif path == "/api/cosmetics/save":
                    self._send_json(backend.save_cosmetic(body.get("kind", ""), body.get("data_url", ""), body.get("name", "")))
                elif path == "/api/cosmetics/toggle":
                    self._send_json(backend.toggle_cosmetic(body.get("kind", ""), bool(body.get("enabled"))))
                elif path == "/api/music/settings":
                    self._send_json(backend.update_music(body))
                elif path == "/api/music/upload":
                    self._send_json(backend.upload_custom_music(body.get("data_url", ""), body.get("filename", "track.mp3")))
                elif path == "/api/admin/unlock":
                    self._send_json(backend.unlock_admin(body.get("password", "")))
                elif path == "/api/admin/lock":
                    self._send_json(backend.lock_admin())
                elif path == "/api/admin/settings":
                    self._send_json(backend.update_admin_settings(body))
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
                elif path == "/api/window/fullscreen":
                    if backend.window:
                        backend.window.toggle_fullscreen()
                        backend.is_fullscreen = not backend.is_fullscreen
                    self._send_json({"ok": True, "fullscreen": backend.is_fullscreen})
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
        width=1200,
        height=740,
        min_size=(1040, 650),
        frameless=True,
        easy_drag=False,
        background_color="#04060c",
    )
    backend.window = window
    webview.start(gui="edgechromium")
    http_server.shutdown()
