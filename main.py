import base64
import concurrent.futures
import hashlib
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
APP_VERSION = "5.0.0"

# GEHEIMER ADMIN-ZUGANG (5x auf das Logo oben links klicken oder Strg+Shift+A)
# Optional: Wenn du deinen eigenen 64-Zeichen SHA-256-Hash bei ADMIN_PASSWORD_HASH einträgst,
# wird ausschließlich der Hash geprüft und ADMIN_PASSWORD ignoriert.
ADMIN_PASSWORD_HASH = ""
ADMIN_PASSWORD = "GameFusion2026"

# Microsoft Azure Client-ID (für Online-Login auf VoidSMP & Co.)
AZURE_CLIENT_ID = "HIER_DEINE_AZURE_CLIENT_ID_EINTRAGEN"
REDIRECT_URL = "http://127.0.0.1:8080/callback"

# Optionaler CurseForge API Key (kostenlos auf console.curseforge.com)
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
        "accent": "#06b6d4",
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


def _format_bytes(num_bytes):
    if num_bytes < 1024 * 1024:
        return f"{max(1, num_bytes // 1024)} KB"
    mb = num_bytes / (1024 * 1024)
    if mb < 1024:
        return f"{mb:.1f} MB"
    return f"{mb / 1024:.2f} GB"


def _format_playtime(seconds):
    mins = int(seconds // 60)
    if mins < 60:
        return f"{mins} Min."
    hours = mins / 60.0
    return f"{hours:.1f} Std."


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
        self.logs = [f"[{APP_NAME} v{APP_VERSION}] Eigenes GameFusion-System initialisiert."]
        self.download_lock = threading.Lock()
        self.busy_slugs = set()
        self.server_cache = {"ts": 0, "data": []}
        self.versions_cache = {"ts": 0, "data": FALLBACK_VERSIONS}
        self.size_cache = {}
        self.login_active = False

        threading.Thread(target=self._restore_saved_account, daemon=True).start()
        threading.Thread(target=self._fetch_mojang_versions, daemon=True).start()

    # ==========================================
    # CONFIG & SAUBERE PROFILE (UNENDLICH VIELE)
    # ==========================================
    def _default_config(self):
        return {
            "active_profile_id": "main-profile",
            "profiles": [
                {
                    "id": "main-profile",
                    "name": "Main",
                    "version": "1.21.11",
                    "loader": "fabric",
                    "ram": 4,
                    "fast_jvm": True,
                    "accent": "#ff3355",
                    "last_played": "Noch nie",
                    "playtime_sec": 0,
                },
                {
                    "id": "building-1201",
                    "name": "Building 1.20.1",
                    "version": "1.20.1",
                    "loader": "fabric",
                    "ram": 6,
                    "fast_jvm": True,
                    "accent": "#06b6d4",
                    "last_played": "Noch nie",
                    "playtime_sec": 0,
                },
            ],
            "ui": {
                "skin_animation": True,
            },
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
                if saved.get("profiles"):
                    cfg["profiles"] = saved["profiles"]
                    cfg["active_profile_id"] = saved.get("active_profile_id", cfg["profiles"][0]["id"])
                for section in ("ui", "music", "cosmetics", "admin"):
                    if isinstance(saved.get(section), dict):
                        cfg[section].update(saved[section])
            except Exception:
                pass
        for p in cfg["profiles"]:
            p.setdefault("accent", "#ff3355")
            p.setdefault("last_played", "Noch nie")
            p.setdefault("playtime_sec", 0)
            p.setdefault("fast_jvm", True)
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

    def get_profile_by_id(self, profile_id):
        if not profile_id:
            return self.get_active_profile()
        for p in self.config["profiles"]:
            if p["id"] == profile_id:
                return p
        return self.get_active_profile()

    def get_profile_dir(self, profile=None):
        prof = profile or self.get_active_profile()
        safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", prof["id"])
        p = PROFILES_DIR / safe_id
        for sub in ("mods", "saves", "resourcepacks", "schematics", "screenshots"):
            (p / sub).mkdir(parents=True, exist_ok=True)
        return p

    def get_mods_dir(self, profile=None):
        return self.get_profile_dir(profile) / "mods"

    def _get_profile_worlds(self, profile=None):
        saves_dir = self.get_profile_dir(profile) / "saves"
        worlds = []
        if not saves_dir.exists():
            return worlds
        for entry in saves_dir.iterdir():
            if entry.is_dir() and (entry / "level.dat").exists():
                try:
                    mtime = (entry / "level.dat").stat().st_mtime
                except Exception:
                    mtime = entry.stat().st_mtime
                worlds.append({
                    "folder": entry.name,
                    "updated": time.strftime("%d.%m.%Y %H:%M", time.localtime(mtime)),
                    "mtime": mtime,
                })
        worlds.sort(key=lambda w: w["mtime"], reverse=True)
        return [{"folder": w["folder"], "updated": w["updated"]} for w in worlds]

    def _get_profile_stats(self, profile):
        pid = profile["id"]
        now = time.time()
        cached = self.size_cache.get(pid)
        if cached and now - cached["ts"] < 15:
            return cached["data"]

        pdir = self.get_profile_dir(profile)
        total_bytes = 0
        try:
            for root, _dirs, files in os.walk(pdir):
                for fn in files:
                    try:
                        total_bytes += (Path(root) / fn).stat().st_size
                    except OSError:
                        pass
        except OSError:
            pass

        mods_dir = pdir / "mods"
        active_mods = sum(1 for x in mods_dir.iterdir() if x.is_file() and x.name.endswith(".jar")) if mods_dir.exists() else 0
        worlds = self._get_profile_worlds(profile)

        data = {
            "storage": _format_bytes(total_bytes),
            "active_mods": active_mods,
            "worlds_count": len(worlds),
        }
        self.size_cache[pid] = {"ts": now, "data": data}
        return data

    def _invalidate_size_cache(self, profile_id=None):
        if profile_id:
            self.size_cache.pop(profile_id, None)
        else:
            self.size_cache.clear()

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
                self._sync_cosmetics_pack(p)
                self.log(f"Profil geladen: {p['name']} ({p['version']} • {p['loader'].upper()})")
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
        accent = data.get("accent") or "#ff3355"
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
                        "accent": accent,
                    })
                    self._save_config()
                    self._invalidate_size_cache(pid)
                    self.log(f"Profil gespeichert: {name} ({version} • {loader})")
                    return {"ok": True, "message": f"Profil '{name}' gespeichert!", "id": pid}

        new_id = f"prof-{uuid.uuid4().hex[:8]}"
        new_prof = {
            "id": new_id,
            "name": name,
            "version": version,
            "loader": loader,
            "ram": ram,
            "fast_jvm": fast_jvm,
            "accent": accent,
            "last_played": "Noch nie",
            "playtime_sec": 0,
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
        self._invalidate_size_cache(profile_id)
        self.log(f"Profil entfernt: {profile_id}")
        return {"ok": True, "message": "Profil gelöscht."}

    def set_skin_animation(self, enabled):
        self.config["ui"]["skin_animation"] = bool(enabled)
        self._save_config()
        return {"ok": True, "skin_animation": self.config["ui"]["skin_animation"]}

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
                    {"id": v["id"], "type": v.get("type", "release"), "date": (v.get("releaseTime") or "")[:10]}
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
                out.append({
                    "filename": p.name,
                    "display": p.name.replace(".jar.disabled", "").replace(".jar", ""),
                    "enabled": enabled,
                    "size": _format_bytes(p.stat().st_size),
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

        enriched_profiles = []
        for p in self.config["profiles"]:
            st = self._get_profile_stats(p)
            enriched_profiles.append({
                **p,
                "storage": st["storage"],
                "active_mods": st["active_mods"],
                "worlds_count": st["worlds_count"],
                "playtime_label": _format_playtime(p.get("playtime_sec", 0)),
            })

        active_enriched = next((p for p in enriched_profiles if p["id"] == prof["id"]), enriched_profiles[0])

        return {
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "active_profile": active_enriched,
            "profiles": enriched_profiles,
            "worlds": self._get_profile_worlds(prof),
            "ui": self.config["ui"],
            "music": self.config["music"],
            "cosmetics": {
                **self.config["cosmetics"],
                "has_cape": (COSMETICS_DIR / "cape.png").exists(),
                "has_totem": (COSMETICS_DIR / "totem.png").exists(),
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
                self._invalidate_size_cache(prof["id"])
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
                self._invalidate_size_cache(prof["id"])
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
            self._invalidate_size_cache(prof["id"])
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
            self._invalidate_size_cache(prof["id"])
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

        self._invalidate_size_cache(prof["id"])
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
                    "message": f"CurseForge gerade nicht erreichbar ({exc}). Nutze Modrinth oder trage einen kostenlosen CurseForge API Key in main.py ein.",
                }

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
                    return {"ok": False, "message": "Direkt-Download vom Autor blockiert — CurseForge-Seite geöffnet!"}

                self.set_status(f"Lade {title} von CurseForge...", 0.4)
                with self.download_lock:
                    dl = requests.get(dl_url, headers=HTTP_HEADERS, timeout=45)
                    dl.raise_for_status()
                    dest = mods_dir / filename
                    tmp = mods_dir / f".{filename}.{uuid.uuid4().hex[:6]}.tmp"
                    tmp.write_bytes(dl.content)
                    os.replace(tmp, dest)
                self._invalidate_size_cache(prof["id"])
                msg = f"{title} (CurseForge) installiert!"
                self.log(msg)
                self.set_status(msg, 1.0)
                return {"ok": True, "message": msg}
            except Exception as exc:
                return {"ok": False, "message": f"CurseForge Download-Fehler: {exc}"}

        try:
            self.set_status(f"Lade {title} von Modrinth...", 0.35)
            rf, df = self._download_modrinth_project(project_id, ver, loader, mods_dir)
            if not rf:
                return {"ok": False, "message": f"{title} ist nicht für {loader.capitalize()} {ver} verfügbar."}
            meta = self._load_meta(prof)
            meta[project_id] = {"files": sorted(set(rf)), "deps": sorted(set(df))}
            self._save_meta(meta, prof)
            self._invalidate_size_cache(prof["id"])
            msg = f"{title} installiert (+{len(df)} Abhängigkeit(en))!"
            self.log(msg)
            self.set_status(msg, 1.0)
            return {"ok": True, "message": msg}
        except Exception as exc:
            return {"ok": False, "message": f"Download-Fehler: {exc}"}

    def toggle_file(self, filename):
        prof = self.get_active_profile()
        p = self.get_mods_dir(prof) / filename
        if not p.exists():
            return {"ok": False, "message": "Datei nicht gefunden."}
        if p.name.endswith(".jar"):
            p.rename(p.with_name(p.name + ".disabled"))
        elif p.name.endswith(".jar.disabled"):
            p.rename(p.with_name(p.name[:-len(".disabled")]))
        self._invalidate_size_cache(prof["id"])
        return {"ok": True}

    def delete_file(self, filename):
        prof = self.get_active_profile()
        p = self.get_mods_dir(prof) / filename
        if p.exists():
            p.unlink()
            self._invalidate_size_cache(prof["id"])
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
            prof = self.get_active_profile()
            mods_dir = self.get_mods_dir(prof)
            added = 0
            for src in paths:
                sp = Path(src)
                if sp.exists() and sp.suffix.lower() == ".jar":
                    shutil.copy2(sp, mods_dir / sp.name)
                    added += 1
            self._invalidate_size_cache(prof["id"])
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
            (COSMETICS_DIR / f"{kind}.png").write_bytes(raw)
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
    # MUSIK & VERSTECKTER ADMIN-MODUS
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
        pw = (password or "").strip()
        if ADMIN_PASSWORD_HASH.strip():
            entered_hash = hashlib.sha256(pw.encode("utf-8")).hexdigest()
            valid = entered_hash == ADMIN_PASSWORD_HASH.strip().lower()
        else:
            valid = pw == ADMIN_PASSWORD
        if valid:
            self.admin_unlocked = True
            self.log("Admin-Modus entsperrt.")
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
    # LIVE SERVER PING & MICROSOFT LOGIN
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
                            b"<html><body style='background:#07090f;color:#e2e8f0;font-family:Segoe UI,sans-serif;text-align:center;padding-top:90px;'>"
                            b"<h1 style='color:#ff3355;'>GameFusion Client Login OK!</h1>"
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
    # FAST-LAUNCH + DIREKTER SINGLEPLAYER-START
    # ==========================================
    def start_launch(self, mode="normal", server_ip=None, world_name=None, profile_id=None):
        if self.is_launching:
            return {"ok": False, "message": "Minecraft wird bereits gestartet..."}

        prof = self.get_profile_by_id(profile_id)
        if profile_id and prof["id"] != self.config.get("active_profile_id"):
            self.config["active_profile_id"] = prof["id"]
            self._save_config()

        offline_active = self.admin_unlocked and bool(self.config["admin"].get("offline_test"))
        if not self.account_data and not offline_active:
            return {"ok": False, "message": "Bitte melde dich links mit Microsoft an!"}

        # Bei Singleplayer automatisch die ausgewählte oder zuletzt gespielte Welt laden
        target_world = None
        if mode == "singleplayer":
            worlds = self._get_profile_worlds(prof)
            if world_name and world_name != "__menu__":
                if any(w["folder"] == world_name for w in worlds):
                    target_world = world_name
            elif not world_name and worlds:
                target_world = worlds[0]["folder"]

        self.is_launching = True
        self.progress = 0.06
        threading.Thread(
            target=self._launch_worker,
            args=(prof, mode, server_ip, target_world, offline_active),
            daemon=True,
        ).start()

        if mode == "singleplayer":
            msg = f"Starte Singleplayer-Welt '{target_world}'..." if target_world else f"Starte {prof['name']} im Singleplayer..."
            return {"ok": True, "message": msg}
        return {"ok": True, "message": f"Starte Profil '{prof['name']}'..."}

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
                raise RuntimeError(f"Loader '{loader}' wird nicht unterstützt.")

        after = [v["id"] for v in mclib.utils.get_installed_versions(mc_dir_str)]
        added = [vid for vid in after if vid not in before and vid != mc_ver]
        if added:
            return sorted(added)[-1]
        if matcher:
            matches = [vid for vid in after if matcher(vid)]
            if matches:
                return sorted(matches)[-1]
        raise RuntimeError(f"{loader.capitalize()} konnte für {mc_ver} nicht gefunden werden.")

    def _launch_worker(self, prof, mode, server_ip, target_world, offline_active):
        try:
            import minecraft_launcher_lib as mclib

            mc_ver = prof["version"]
            loader = prof.get("loader", "fabric").lower()
            ram_gb = int(prof.get("ram", 4))
            profile_dir = self.get_profile_dir(prof)
            mc_dir_str = str(MC_DIR)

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

            if mode == "singleplayer" and target_world:
                options["quickPlaySingleplayer"] = target_world
            elif server_ip and not offline_active:
                options["quickPlayMultiplayer"] = server_ip

            command = mclib.command.get_minecraft_command(target_version, mc_dir_str, options)
            if "--gameDir" in command:
                idx = command.index("--gameDir")
                if idx + 1 < len(command):
                    command[idx + 1] = str(profile_dir)

            prof["last_played"] = time.strftime("%d.%m.%Y %H:%M")
            self._save_config()

            status_lbl = f"Singleplayer ({target_world})" if target_world else prof["name"]
            self.set_status(f"Starte {status_lbl}...", 1.0)
            self.log(f"Starte {target_version} | Modus: {mode} | Profil: {prof['name']} | RAM: {ram_gb}G")

            creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            start_ts = time.time()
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
            threading.Thread(
                target=self._watch_game_process,
                args=(proc, prof["id"], prof["name"], start_ts),
                daemon=True,
            ).start()
            self.set_status(f"{status_lbl} läuft!", 1.0)
        except Exception as exc:
            self.log(f"STARTFEHLER: {exc}")
            self.set_status(f"Startfehler: {exc}", 0.0)
        finally:
            self.is_launching = False

    def _watch_game_process(self, proc, prof_id, prof_name, start_ts):
        try:
            for line in iter(proc.stdout.readline, ""):
                cleaned = line.strip()
                if cleaned:
                    self.log(cleaned)
            code = proc.wait()
            elapsed = max(0, int(time.time() - start_ts))
            for p in self.config["profiles"]:
                if p["id"] == prof_id:
                    p["playtime_sec"] = int(p.get("playtime_sec", 0)) + elapsed
                    break
            self._save_config()
            self._invalidate_size_cache(prof_id)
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
        target = p / kind if kind in ("mods", "saves", "resourcepacks", "schematics", "screenshots") else p
        target.mkdir(parents=True, exist_ok=True)
        os.startfile(target)
        return {"ok": True}


# ==========================================
# GAMEFUSION v5.0 — EIGENES ORIGINAL-DESIGN
# ==========================================
HTML_UI = r"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>GameFusion Client</title>
<style>
  :root {
    --bg: #07090f;
    --bg-elev: #0e121e;
    --card: rgba(16, 21, 34, 0.86);
    --card-hover: rgba(21, 28, 46, 0.94);
    --border: rgba(255, 255, 255, 0.08);
    --border-strong: rgba(255, 255, 255, 0.15);
    --crimson: #ff3355;
    --crimson-glow: rgba(255, 51, 85, 0.32);
    --cyan: #06d6f0;
    --cyan-glow: rgba(6, 214, 240, 0.28);
    --green: #22c55e;
    --amber: #f59e0b;
    --text: #f3f6fb;
    --muted: #8b98b2;
    --ease: cubic-bezier(0.16, 1, 0.3, 1);
  }

  * { box-sizing: border-box; margin: 0; padding: 0; user-select: none; }
  body {
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    background: var(--bg); color: var(--text);
    height: 100vh; overflow: hidden; display: flex; flex-direction: column;
  }

  /* Eigenständiger GameFusion Obsidian-Ambient-Hintergrund (kein fremdes Wireframe-Grid) */
  .bg-ambient {
    position: fixed; inset: 0; z-index: 0; pointer-events: none; overflow: hidden;
    background:
      radial-gradient(620px circle at 14% 12%, rgba(255, 51, 85, 0.12), transparent 65%),
      radial-gradient(680px circle at 88% 82%, rgba(6, 214, 240, 0.11), transparent 65%),
      linear-gradient(160deg, #07090f 0%, #0a0e18 55%, #070a12 100%);
  }
  .glow-blob {
    position: absolute; border-radius: 50%; filter: blur(110px); opacity: 0.24;
    will-change: transform; animation: driftSlow 20s ease-in-out infinite alternate;
  }
  .blob-a { width: 380px; height: 380px; background: var(--crimson); top: -150px; left: 10%; }
  .blob-b { width: 420px; height: 420px; background: var(--cyan); bottom: -170px; right: 8%; animation-delay: -9s; }
  @keyframes driftSlow {
    0% { transform: translate3d(0, 0, 0) scale(1); }
    100% { transform: translate3d(38px, 24px, 0) scale(1.08); }
  }

  /* Ruckelfreie Start-Animation (Splash Overlay) */
  #splashScreen {
    position: fixed; inset: 0; z-index: 200;
    background: radial-gradient(circle at center, #111626 0%, #07090f 75%);
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 16px;
    transition: opacity 0.45s var(--ease), transform 0.45s var(--ease), visibility 0.45s;
  }
  #splashScreen.done { opacity: 0; transform: scale(1.04); visibility: hidden; pointer-events: none; }
  .splash-emblem {
    width: 72px; height: 72px; border-radius: 22px;
    background: linear-gradient(135deg, var(--crimson), #b81d4e 55%, var(--cyan));
    display: flex; align-items: center; justify-content: center;
    font-size: 32px; font-weight: 900; color: #fff;
    box-shadow: 0 0 44px var(--crimson-glow);
    animation: splashPop 0.55s var(--ease);
  }
  .splash-title {
    font-size: 24px; font-weight: 900; letter-spacing: 3px;
    animation: splashPop 0.65s var(--ease);
  }
  .splash-bar {
    width: 180px; height: 4px; border-radius: 99px; background: rgba(255,255,255,0.1); overflow: hidden;
  }
  .splash-fill {
    height: 100%; width: 100%; border-radius: 99px;
    background: linear-gradient(90deg, var(--crimson), var(--cyan));
    transform-origin: left; animation: splashLoad 0.65s var(--ease) forwards;
  }
  @keyframes splashPop {
    from { opacity: 0; transform: translate3d(0, 12px, 0) scale(0.92); }
    to { opacity: 1; transform: translate3d(0, 0, 0) scale(1); }
  }
  @keyframes splashLoad {
    from { transform: scaleX(0); }
    to { transform: scaleX(1); }
  }

  /* Topbar */
  .topbar {
    position: relative; z-index: 20; height: 46px;
    background: rgba(10, 13, 22, 0.88); backdrop-filter: blur(18px);
    border-bottom: 1px solid var(--border);
    display: flex; align-items: center; justify-content: space-between; padding: 0 14px 0 18px;
  }
  .brand-mini {
    display: flex; align-items: center; gap: 10px; font-weight: 900;
    letter-spacing: 1.4px; font-size: 13px; cursor: pointer;
  }
  .brand-mark {
    width: 24px; height: 24px; border-radius: 8px;
    background: linear-gradient(135deg, var(--crimson), var(--cyan));
    display: flex; align-items: center; justify-content: center;
    font-size: 12px; font-weight: 900; color: #fff;
    box-shadow: 0 0 14px var(--crimson-glow);
  }
  .ver-pill {
    font-size: 10px; font-weight: 800; padding: 3px 9px; border-radius: 999px;
    background: rgba(255, 51, 85, 0.14); color: #ff8aa0; border: 1px solid rgba(255, 51, 85, 0.34);
  }
  .admin-pill {
    display: none; font-size: 10px; font-weight: 800; padding: 3px 9px; border-radius: 999px;
    background: rgba(245, 158, 11, 0.18); color: #fde68a; border: 1px solid rgba(245, 158, 11, 0.45);
  }
  .admin-pill.show { display: inline-block; }
  .win-btns { display: flex; gap: 6px; }
  .win-btn {
    width: 32px; height: 28px; border: 1px solid transparent; border-radius: 9px;
    background: rgba(255,255,255,0.05); color: var(--muted); cursor: pointer;
    font-size: 13px; font-weight: 700; transition: transform 0.2s var(--ease), background 0.2s ease-out, color 0.2s ease-out;
  }
  .win-btn:hover { background: rgba(255,255,255,0.12); color: #fff; transform: scale(1.06); }
  .win-btn.close:hover { background: var(--crimson); color: #fff; }

  /* App Shell */
  .shell { position: relative; z-index: 5; flex: 1; display: flex; overflow: hidden; }

  /* Sidebar */
  .sidebar {
    width: 258px; background: rgba(10, 14, 24, 0.84); backdrop-filter: blur(22px);
    border-right: 1px solid var(--border); padding: 16px 14px;
    display: flex; flex-direction: column; gap: 12px; flex-shrink: 0;
  }
  .account-card {
    background: linear-gradient(155deg, rgba(22, 28, 46, 0.92), rgba(13, 17, 29, 0.96));
    border: 1px solid var(--border-strong); border-radius: 20px; padding: 14px;
    display: flex; flex-direction: column; gap: 11px;
    box-shadow: 0 14px 30px rgba(0, 0, 0, 0.38);
  }
  .account-top { display: flex; align-items: center; gap: 11px; }
  .avatar-wrap { position: relative; flex-shrink: 0; }
  .avatar {
    width: 44px; height: 44px; border-radius: 13px;
    border: 2px solid var(--crimson); background: #0d111c; object-fit: cover; display: block;
    box-shadow: 0 0 16px var(--crimson-glow);
  }
  .status-dot {
    position: absolute; bottom: -2px; right: -2px; width: 12px; height: 12px;
    border-radius: 50%; background: var(--green); border: 2px solid #121726;
  }
  .p-name { font-weight: 900; font-size: 13.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 150px; }
  .p-sub { font-size: 11px; color: var(--cyan); font-weight: 700; }

  .active-prof-pill {
    background: rgba(255, 255, 255, 0.04); border: 1px solid var(--border);
    border-radius: 12px; padding: 8px 11px; display: flex; align-items: center; justify-content: space-between;
    font-size: 11.5px; cursor: pointer;
    transition: transform 0.22s var(--ease), border-color 0.22s ease-out, background 0.22s ease-out;
  }
  .active-prof-pill:hover { transform: scale(1.02); border-color: rgba(6, 214, 240, 0.45); background: rgba(6, 214, 240, 0.08); }

  .nav { display: flex; flex-direction: column; gap: 5px; overflow-y: auto; }
  .nav-btn {
    display: flex; align-items: center; justify-content: space-between;
    padding: 10px 14px; border-radius: 13px; border: 1px solid transparent;
    background: transparent; color: #b8c4da; font-weight: 700; font-size: 13px;
    cursor: pointer; text-align: left;
    transition: transform 0.22s var(--ease), background 0.2s ease-out, color 0.2s ease-out, border-color 0.2s ease-out;
  }
  .nav-btn:hover { background: rgba(255,255,255,0.06); color: #fff; transform: translateX(4px); }
  .nav-btn.active {
    background: linear-gradient(90deg, rgba(255, 51, 85, 0.18), rgba(6, 214, 240, 0.14));
    border-color: rgba(255, 51, 85, 0.42); color: #fff;
    box-shadow: 0 6px 20px rgba(255, 51, 85, 0.12);
  }
  .badge {
    font-size: 11px; font-weight: 800; padding: 2px 8px; border-radius: 999px;
    background: rgba(6, 214, 240, 0.16); color: var(--cyan);
  }

  .side-footer { margin-top: auto; }
  .side-link {
    width: 100%; padding: 9px 12px; border-radius: 12px; border: 1px solid var(--border);
    background: rgba(255,255,255,0.04); color: var(--muted); font-size: 12px; font-weight: 700;
    cursor: pointer; transition: transform 0.22s var(--ease), border-color 0.2s ease-out, color 0.2s ease-out;
  }
  .side-link:hover { transform: scale(1.02); border-color: var(--cyan); color: #fff; }

  /* Main Area & Smooth Panel Transitions */
  .main { flex: 1; overflow-y: auto; padding: 24px 28px; display: flex; flex-direction: column; }
  .main::-webkit-scrollbar { width: 7px; }
  .main::-webkit-scrollbar-thumb { background: rgba(148,163,184,0.22); border-radius: 99px; }

  .tab { display: none; flex-direction: column; gap: 18px; min-height: 100%; }
  .tab.active { display: flex; animation: panelIn 0.34s var(--ease); }
  @keyframes panelIn {
    from { opacity: 0; transform: translate3d(0, 12px, 0) scale(0.99); }
    to { opacity: 1; transform: translate3d(0, 0, 0) scale(1); }
  }

  /* Buttons mit Hover-Skalierung (ease-out) */
  .btn {
    border: none; border-radius: 12px; padding: 10px 16px; font-weight: 800; font-size: 12.5px;
    cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 7px;
    transition: transform 0.22s var(--ease), box-shadow 0.22s ease-out, filter 0.2s ease-out, background 0.2s ease-out, border-color 0.2s ease-out;
  }
  .btn:hover:not(:disabled) { transform: scale(1.025); }
  .btn:active:not(:disabled) { transform: scale(0.98); }
  .btn-primary {
    background: linear-gradient(135deg, var(--crimson), #c81d4e); color: #fff;
    box-shadow: 0 6px 20px var(--crimson-glow);
  }
  .btn-primary:hover:not(:disabled) { filter: brightness(1.12); box-shadow: 0 10px 28px rgba(255, 51, 85, 0.42); }
  .btn-cyan {
    background: linear-gradient(135deg, #0891b2, #0284c7); color: #fff;
    box-shadow: 0 6px 20px var(--cyan-glow);
  }
  .btn-cyan:hover:not(:disabled) { filter: brightness(1.12); box-shadow: 0 10px 28px rgba(6, 214, 240, 0.38); }
  .btn-ghost { background: rgba(255,255,255,0.055); color: #e2e8f0; border: 1px solid var(--border); }
  .btn-ghost:hover:not(:disabled) { border-color: rgba(6, 214, 240, 0.45); background: rgba(6, 214, 240, 0.1); color: #fff; }
  .btn-danger { background: rgba(239, 68, 68, 0.15); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.35); }
  .btn-danger:hover:not(:disabled) { background: #dc2626; color: #fff; }
  .btn:disabled { opacity: 0.5; cursor: not-allowed; }

  /* Perfekt zentrierter Toggle Switch */
  .switch { position: relative; display: inline-block; width: 46px; height: 26px; flex-shrink: 0; }
  .switch input { opacity: 0; width: 0; height: 0; position: absolute; }
  .slider {
    position: absolute; inset: 0; cursor: pointer; border-radius: 999px;
    background: #1b2236; border: 1px solid rgba(255,255,255,0.14);
    transition: background 0.25s ease-out, box-shadow 0.25s ease-out, border-color 0.25s ease-out;
  }
  .slider:before {
    content: ""; position: absolute; width: 18px; height: 18px; left: 3px; top: 3px;
    border-radius: 50%; background: #cbd5e1;
    transition: transform 0.28s var(--ease), background 0.2s ease-out;
  }
  .switch input:checked + .slider {
    background: linear-gradient(90deg, var(--crimson), var(--cyan));
    border-color: transparent; box-shadow: 0 0 14px var(--crimson-glow);
  }
  .switch input:checked + .slider:before { transform: translateX(20px); background: #fff; }

  /* ==========================================
     HOME: EIGENSTÄNDIGES 2-KARTEN-DESIGN
     ========================================== */
  .home-grid {
    flex: 1; display: grid; grid-template-columns: 1.35fr 0.92fr; gap: 18px; min-height: 0;
  }
  .gf-card {
    background: var(--card); backdrop-filter: blur(20px);
    border: 1px solid var(--border); border-radius: 24px; padding: 24px;
    box-shadow: 0 18px 46px rgba(0, 0, 0, 0.4), inset 0 1px 0 rgba(255,255,255,0.06);
  }
  .home-left { display: flex; flex-direction: column; justify-content: space-between; gap: 18px; }
  .hero-kicker {
    display: inline-flex; align-items: center; gap: 7px; align-self: flex-start;
    font-size: 11px; font-weight: 900; letter-spacing: 1.4px; color: #ff8aa0;
    background: rgba(255, 51, 85, 0.12); border: 1px solid rgba(255, 51, 85, 0.3);
    padding: 5px 12px; border-radius: 999px;
  }
  .hero-title {
    font-size: 32px; font-weight: 900; line-height: 1.12; letter-spacing: -0.5px; margin-top: 12px;
    background: linear-gradient(95deg, #ffffff 15%, #ffd0da 60%, #7ef0ff 100%);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
  }
  .hero-sub { color: var(--muted); font-size: 13.5px; line-height: 1.55; margin-top: 8px; }

  /* Kompakte Profil-Steuerung auf der Startseite */
  .quick-profile-box {
    background: rgba(8, 11, 20, 0.72); border: 1px solid var(--border); border-radius: 18px;
    padding: 15px 16px; display: flex; flex-direction: column; gap: 12px;
  }
  .qp-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
  .qp-stats { display: flex; flex-wrap: wrap; gap: 8px; }
  .stat-pill {
    padding: 5px 11px; border-radius: 10px; font-size: 11.5px; font-weight: 800;
    background: rgba(255,255,255,0.045); border: 1px solid var(--border); color: #d5dfef;
  }

  /* Launch Controls (Normal + Schneller Singleplayer-Einstieg) */
  .launch-zone { display: flex; flex-direction: column; gap: 12px; }
  .status-row { display: flex; justify-content: space-between; align-items: center; font-size: 12.5px; color: #cbd5e1; }
  .prog-track { height: 8px; border-radius: 99px; background: rgba(255,255,255,0.08); overflow: hidden; }
  .prog-fill {
    height: 100%; width: 0%; border-radius: 99px;
    background: linear-gradient(90deg, var(--crimson), var(--cyan));
    box-shadow: 0 0 16px var(--crimson-glow); transition: width 0.35s var(--ease);
  }
  .launch-actions { display: grid; grid-template-columns: 1.15fr 1fr; gap: 10px; }
  .btn-launch-main {
    height: 56px; border: none; border-radius: 15px; cursor: pointer;
    background: linear-gradient(100deg, #ff3355 0%, #d91b5c 52%, #0891b2 100%);
    background-size: 180% auto; color: #fff; font-size: 16.5px; font-weight: 900; letter-spacing: 1px;
    box-shadow: 0 10px 30px var(--crimson-glow);
    transition: transform 0.24s var(--ease), background-position 0.35s ease-out, box-shadow 0.24s ease-out;
  }
  .btn-launch-main:hover:not(:disabled) { transform: scale(1.02); background-position: right center; box-shadow: 0 14px 36px rgba(255, 51, 85, 0.46); }
  .btn-launch-main:active:not(:disabled) { transform: scale(0.985); }
  .btn-launch-main:disabled { opacity: 0.55; cursor: not-allowed; }

  .btn-launch-sp {
    height: 56px; border: 1px solid rgba(6, 214, 240, 0.45); border-radius: 15px; cursor: pointer;
    background: linear-gradient(135deg, rgba(6, 214, 240, 0.16), rgba(14, 116, 144, 0.28));
    color: #e6fcff; font-size: 14.5px; font-weight: 900; letter-spacing: 0.4px;
    display: flex; align-items: center; justify-content: center; gap: 8px;
    transition: transform 0.24s var(--ease), background 0.24s ease-out, border-color 0.24s ease-out, box-shadow 0.24s ease-out;
  }
  .btn-launch-sp:hover:not(:disabled) {
    transform: scale(1.02); border-color: var(--cyan);
    background: linear-gradient(135deg, rgba(6, 214, 240, 0.28), rgba(8, 145, 178, 0.42));
    box-shadow: 0 10px 28px var(--cyan-glow);
  }
  .btn-launch-sp:disabled { opacity: 0.55; cursor: not-allowed; }

  .world-quick-bar {
    display: flex; align-items: center; gap: 9px;
    background: rgba(8, 11, 20, 0.65); border: 1px solid var(--border); border-radius: 13px; padding: 8px 12px;
  }
  .world-quick-bar label { font-size: 11.5px; font-weight: 800; color: var(--muted); white-space: nowrap; }
  .world-quick-bar select { flex: 1; padding: 6px 10px; font-size: 12px; }

  /* Rechte Skin-Showcase-Karte (Eigenes GameFusion-Design) */
  .skin-card {
    display: flex; flex-direction: column; justify-content: space-between; align-items: center;
    position: relative; overflow: hidden;
    background:
      radial-gradient(280px circle at 50% 48%, rgba(255, 51, 85, 0.16), transparent 70%),
      radial-gradient(220px circle at 50% 78%, rgba(6, 214, 240, 0.14), transparent 72%),
      var(--card);
  }
  .skin-card-head {
    width: 100%; display: flex; align-items: center; justify-content: space-between; z-index: 2;
  }
  .skin-anim-toggle { display: flex; align-items: center; gap: 8px; font-size: 11.5px; font-weight: 800; color: var(--muted); }
  .nametag-badge {
    margin-top: 8px; padding: 6px 14px; border-radius: 11px;
    background: rgba(7, 10, 18, 0.85); border: 1px solid rgba(255, 51, 85, 0.35);
    font-size: 13.5px; font-weight: 900; letter-spacing: 0.6px; color: #fff;
    box-shadow: 0 8px 22px rgba(0, 0, 0, 0.4); z-index: 2;
  }
  .nametag-badge span { color: var(--crimson); margin-right: 4px; }

  .skin-stage {
    flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center;
    position: relative; width: 100%; perspective: 700px;
  }
  .skin-render {
    height: 215px; width: auto; image-rendering: pixelated;
    filter: drop-shadow(0 18px 26px rgba(0, 0, 0, 0.65));
    transition: transform 0.35s var(--ease);
    will-change: transform;
  }
  .skin-render.animated { animation: skinIdle 4.4s ease-in-out infinite; }
  @keyframes skinIdle {
    0%, 100% { transform: translate3d(0, 0, 0) rotateY(-8deg); }
    50% { transform: translate3d(0, -10px, 0) rotateY(8deg); }
  }
  .skin-pedestal {
    width: 132px; height: 18px; border-radius: 50%; margin-top: -6px;
    background: radial-gradient(ellipse at center, rgba(255, 51, 85, 0.38), rgba(6, 214, 240, 0.14) 55%, transparent 75%);
    filter: blur(4px);
  }
  .skin-card-foot {
    width: 100%; display: flex; justify-content: space-between; align-items: center; gap: 8px; z-index: 2;
    padding-top: 10px; border-top: 1px solid var(--border);
  }

  /* Allgemeine Karten, Grids & Inputs */
  .glass-card {
    background: var(--card); backdrop-filter: blur(18px);
    border: 1px solid var(--border); border-radius: 20px; padding: 18px 20px;
  }
  .section-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; }
  .section-title { font-size: 22px; font-weight: 900; }
  input[type="text"], input[type="password"], select {
    background: rgba(9, 13, 24, 0.94); color: #fff; border: 1px solid rgba(255,255,255,0.14);
    border-radius: 11px; padding: 9px 12px; font-size: 13px; font-weight: 600; outline: none;
    transition: border-color 0.2s ease-out, box-shadow 0.2s ease-out;
  }
  input:focus, select:focus { border-color: var(--cyan); box-shadow: 0 0 0 3px rgba(6,214,240,0.16); }

  /* Profilkarten (Hover-Skalierung + Doppelklick + Singleplayer-Button) */
  .prof-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 14px; }
  .prof-card {
    background: var(--card); border: 1px solid var(--border); border-radius: 20px;
    padding: 18px; display: flex; flex-direction: column; gap: 12px; cursor: pointer;
    transition: transform 0.24s var(--ease), border-color 0.22s ease-out, box-shadow 0.24s ease-out, background 0.22s ease-out;
  }
  .prof-card:hover { transform: scale(1.022); background: var(--card-hover); border-color: rgba(255,255,255,0.2); box-shadow: 0 16px 34px rgba(0,0,0,0.42); }
  .prof-card.active {
    border-color: var(--crimson);
    background: linear-gradient(15
