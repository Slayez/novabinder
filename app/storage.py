"""Профиль + статистика. Экспорт/импорт — zip (profile.json) или json."""
import json
import os
import shutil
import sys
import time
import zipfile
from pathlib import Path

from . import PROFILE_FORMAT
from .models import (Reply, dc_from_dict, default_targets, default_replies,
                     DEFAULT_SETTINGS, DEFAULT_COMMANDS, DEFAULT_REPLIES_VERSION,
                     new_id, reply_to_dict)

# Профили, созданные до появления полного набора стандартных ответов.
# Их можно безопасно обновить только если ответы не редактировались.
_LEGACY_DEFAULT_REPLIES = {
    ("Взялся за репорт", "Здравствуйте, взялся за Ваше обращение."),
    ("Уточните вопрос", "Опишите, пожалуйста, подробнее, что у Вас произошло."),
    ("Нужен ID", "Напишите, пожалуйста, ID игрока, о котором идёт речь."),
    ("Проблема решена", "Проблема решена. Если появятся вопросы, обращайтесь снова."),
    ("Обратитесь на форум", "Если у Вас имеется видео-доказательство, оформите жалобу на форуме."),
    ("Игрок наказан", "Нарушитель наказан. Спасибо за обращение!"),
    ("Нарушений нет", "Нарушений со стороны игрока я на данный момент не вижу."),
    ("Приятной игры", "Хорошего настроения на сервере {сервер}!"),
    ("Закрываю", "Если вопросов больше нет, закрываю обращение."),
    ("Нет ответа", "Вы не отвечаете, поэтому закрываю обращение."),
}


class ProfileError(Exception):
    pass


def _data_dir():
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).parent
    else:
        base = Path(__file__).resolve().parent.parent
    if (base / "portable.txt").exists():
        return base / "data"
    return Path(os.environ.get("APPDATA", str(Path.home()))) / "NovaBinder"


def _load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _atomic_write(path, data):
    path = Path(path)
    if path.exists():
        try:
            shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
        except OSError:
            pass
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


class Storage:
    def __init__(self):
        self.dir = _data_dir()
        self.dir.mkdir(parents=True, exist_ok=True)
        self.profile_path = self.dir / "profile.json"
        self.stats_path = self.dir / "stats.json"
        raw = self._load_profile_raw()
        self.settings = dict(DEFAULT_SETTINGS)
        self.settings.update(raw.get("settings") or {})
        self.replies = [dc_from_dict(Reply, d) for d in raw.get("replies", [])] or default_replies()
        for r in self.replies:
            if not r.id:
                r.id = new_id()
        self.targets = default_targets()
        self.templates = self.targets  # совместимость со старым кодом
        self.commands = raw.get("commands") or [dict(c) for c in DEFAULT_COMMANDS]
        try:
            self.stats = _load_json(self.stats_path)
        except (OSError, ValueError):
            self.stats = {"days": {}}
        if "days" not in self.stats:
            self.stats = {"days": {}}
        self._upgrade_legacy_defaults(raw)

    def _upgrade_legacy_defaults(self, raw):
        if int(raw.get("defaults_version", 1)) >= DEFAULT_REPLIES_VERSION:
            return
        if not raw.get("replies"):
            return
        old = {(r.name, r.text) for r in self.replies}
        if old != _LEGACY_DEFAULT_REPLIES or any(r.actions for r in self.replies):
            return
        self.replies = default_replies()
        try:
            self.save()
        except OSError:
            pass

    def _load_profile_raw(self):
        for p in (self.profile_path, self.profile_path.with_suffix(".json.bak")):
            try:
                data = _load_json(p)
                fmt = int(data.get("format", 1))
                if fmt > PROFILE_FORMAT:
                    raise ProfileError("Профиль из более новой версии (формат %d)." % fmt)
                data.pop("anchors", None)
                data.pop("templates", None)
                return data
            except ProfileError:
                raise
            except (OSError, ValueError):
                continue
        return {}

    def _profile_dict(self):
        return {
            "format": PROFILE_FORMAT,
            "defaults_version": DEFAULT_REPLIES_VERSION,
            "settings": self.settings,
            "replies": [reply_to_dict(r) for r in self.replies],
            "commands": self.commands,
        }

    def save(self):
        _atomic_write(self.profile_path, self._profile_dict())

    def save_stats(self):
        _atomic_write(self.stats_path, self.stats)

    def export_profile(self, path):
        if not path.lower().endswith(".zip"):
            path += ".zip"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("profile.json", json.dumps(self._profile_dict(), ensure_ascii=False, indent=1))
        return path

    def import_profile(self, path):
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                data = json.loads(z.read("profile.json").decode("utf-8"))
        else:
            data = _load_json(path)
        if not isinstance(data, dict) or not isinstance(data.get("replies"), list):
            raise ProfileError("Файл не похож на профиль Nova Binder.")
        fmt = int(data.get("format", 1))
        if fmt > PROFILE_FORMAT:
            raise ProfileError("Профиль из более новой версии (формат %d)." % fmt)
        self.settings = dict(DEFAULT_SETTINGS)
        self.settings.update(data.get("settings") or {})
        self.replies = [dc_from_dict(Reply, d) for d in data["replies"] if isinstance(d, dict)]
        for r in self.replies:
            if not r.id:
                r.id = new_id()
        self.commands = data.get("commands") or [dict(c) for c in DEFAULT_COMMANDS]
        self.save()

    def reset_profile(self):
        self.settings = dict(DEFAULT_SETTINGS)
        self.replies = default_replies()
        self.commands = [dict(c) for c in DEFAULT_COMMANDS]
        self.save()

    # ---- статистика ----
    def record_reply(self, reply_id):
        day = time.strftime("%Y-%m-%d")
        d = self.stats["days"].setdefault(day, {"total": 0, "by_reply": {}})
        d["total"] += 1
        d["by_reply"][reply_id] = d["by_reply"].get(reply_id, 0) + 1
        self.save_stats()

    def today_total(self):
        return self.stats["days"].get(time.strftime("%Y-%m-%d"), {}).get("total", 0)

    def all_total(self):
        return sum(d.get("total", 0) for d in self.stats["days"].values())

    def day_series(self, n):
        out = []
        for i in range(n - 1, -1, -1):
            key = time.strftime("%Y-%m-%d", time.localtime(time.time() - i * 86400))
            out.append((key, self.stats["days"].get(key, {}).get("total", 0)))
        return out

    def reply_counts(self):
        out = {}
        for d in self.stats["days"].values():
            for rid, n in d.get("by_reply", {}).items():
                out[rid] = out.get(rid, 0) + n
        return out

    def reset_stats(self):
        self.stats = {"days": {}}
        self.save_stats()

    def set_autostart(self, enabled):
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
        try:
            if enabled:
                cmd = ('"%s"' % sys.executable) if getattr(sys, "frozen", False) else \
                      '"%s" "%s"' % (sys.executable, Path(__file__).resolve().parent.parent / "run.py")
                winreg.SetValueEx(key, "NovaBinder", 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, "NovaBinder")
                except FileNotFoundError:
                    pass
        finally:
            winreg.CloseKey(key)