import os
import re
import shutil
import json
import time
from datetime import datetime

# ---------------------------------------------------------------------------
# Røtter og sikkerhet
# ---------------------------------------------------------------------------

_NOTES_ROOT = os.path.realpath(os.path.expanduser("~/Documents/notes"))
_APP_DATA = os.path.realpath(os.path.expanduser("~/.local/share/harbour-camemo"))
_LOG_FILE = os.path.join(_APP_DATA, "nbsail_debug.log")


def _ensure_dir(path):
    try:
        os.makedirs(path, exist_ok=True)
    except Exception:
        pass
    return path


def _is_within(path, root):
    """True hvis realpath(path) ligger i eller under realpath(root)."""
    if not path:
        return False
    try:
        p = os.path.realpath(path)
        r = os.path.realpath(root)
    except Exception:
        return False
    return p == r or p.startswith(r + os.sep)


def _safe_name(name, fallback="Uten tittel"):
    """Sanerer et fil-/mappenavn: ingen skråstreker, .. eller ledende punktum."""
    if name is None:
        return fallback
    s = str(name).strip()
    s = s.replace("\\", "/")
    s = re.sub(r'[\\/*?:"<>|]', "", s)
    s = s.replace("..", "").strip(" .")
    if not s or s in (".", ".."):
        return fallback
    return s


def log(msg):
    """Skriver meldinger til stdout og loggfil (i appens egen datamappe)."""
    try:
        safe_msg = str(msg)
        clean_stdout_msg = safe_msg.encode('ascii', errors='backslashreplace').decode('ascii')
        print(f"[NBSAIL] {clean_stdout_msg}")

        _ensure_dir(_APP_DATA)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(_LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(f"[{timestamp}] {safe_msg}\n")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Stier
# ---------------------------------------------------------------------------

def get_default_notes_dir(*args, **kwargs):
    """Returnerer hovedmappen for alle notater (~/Documents/notes)."""
    _ensure_dir(_NOTES_ROOT)
    return _NOTES_ROOT


def get_mobile_base_dir(*args, **kwargs):
    """Returnerer mappen hvor mobile notatbøker ligger (~/Documents/notes/mobile)."""
    d = os.path.join(_NOTES_ROOT, "mobile")
    _ensure_dir(d)
    return d


def _config_path():
    _ensure_dir(_APP_DATA)
    return os.path.join(_APP_DATA, "config.json")


def init_environment(*args, **kwargs):
    """Initialiserer innstillinger og config.json hvis den ikke finnes."""
    default_quicknotes = os.path.join(_NOTES_ROOT, "mobile", "quickNotes")
    _ensure_dir(default_quicknotes)

    config_file = _config_path()
    default_config = {
        "notes_path": default_quicknotes,
        "active_notebook": "quickNotes",
        "language": "en"
    }

    if not os.path.exists(config_file):
        try:
            with open(config_file, "w", encoding="utf-8") as f:
                json.dump(default_config, f, indent=4)
        except Exception as e:
            log(f"Feil ved opprettelse av config.json: {e}")
        return default_config

    try:
        with open(config_file, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        # Sikre at notes_path alltid peker innenfor notatene
        if not _is_within(cfg.get("notes_path", ""), _NOTES_ROOT):
            cfg["notes_path"] = default_quicknotes
        return cfg
    except Exception as e:
        log(f"Feil ved lesing av config.json: {e}")
        return default_config


def get_setting(key="active_notebook", default=None, *args, **kwargs):
    config = init_environment()
    return config.get(key, default)


def set_setting(key=None, value=None, *args, **kwargs):
    if not key:
        return "Error: Missing key"
    config_file = _config_path()
    config = init_environment()
    config[key] = value
    try:
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4)
        return "OK"
    except Exception as e:
        log(f"Feil ved lagring i config.json: {e}")
        return f"Error: {str(e)}"


def save_setting(key=None, value=None, *args, **kwargs):
    return set_setting(key, value, *args, **kwargs)


def get_active_notebook_dir(*args, **kwargs):
    """Henter absolutt sti til aktiv notatblokk – garantert innenfor notatene."""
    notes_path = get_setting("notes_path", "")
    if notes_path and _is_within(notes_path, _NOTES_ROOT) and os.path.isdir(notes_path):
        return notes_path

    active_nb = get_setting("active_notebook", "quickNotes")
    active_nb = _safe_name(active_nb, "quickNotes")

    if active_nb == "quickNotes":
        d = os.path.join(_NOTES_ROOT, "mobile", "quickNotes")
        _ensure_dir(d)
        return d

    docs_base = get_default_notes_dir()
    mobile_path = os.path.join(docs_base, "mobile", active_nb)
    pc_path = os.path.join(docs_base, "pc", active_nb)

    if os.path.isdir(pc_path):
        return pc_path
    if os.path.isdir(mobile_path):
        return mobile_path

    # Opprett ikke på nytt automatisk – fall tilbake til quickNotes.
    # En slettet notatblokk må ikke gjenopprettes bare fordi config peker på den.
    qn_dir = os.path.join(_NOTES_ROOT, "mobile", "quickNotes")
    _ensure_dir(qn_dir)
    return qn_dir


def _clean_target_folder(folder_path):
    """Renser opp og fjerner uønskede dupliserte mappereferanser og tagger."""
    if not folder_path:
        return ""
    clean = str(folder_path).replace("dir:", "").strip()

    if clean.endswith(" (mobile)"):
        clean = clean[:-9].strip()
    elif clean.endswith(" (pc)"):
        clean = clean[:-5].strip()

    if clean in ("/", "quickNotes_root", "Home (Rotmappe)", "Alle mapper", "quickNotes"):
        return ""

    parts = [p for p in clean.replace("\\", "/").split("/") if p and p not in (".", "..")]
    parts = [_safe_name(p) for p in parts if _safe_name(p)]

    active_nb = get_active_notebook()
    while parts and parts[0] in ("mobile", "pc", "quickNotes", active_nb):
        parts.pop(0)

    return os.path.join(*parts) if parts else ""


def _resolve_target_note_dir(folder_path):
    """Beregner mappe for et nytt notat – garantert under ~/Documents/notes/mobile."""
    docs_base = get_default_notes_dir()
    mobile_base = os.path.join(docs_base, "mobile")

    clean = str(folder_path or "").replace("dir:", "").strip()
    if clean.endswith(" (mobile)"):
        clean = clean[:-9].strip()
    elif clean.endswith(" (pc)"):
        clean = clean[:-5].strip()

    if clean in ("/", "quickNotes_root", "Home (Rotmappe)", "Alle mapper", ""):
        active_dir = get_active_notebook_dir()
        if not is_pc_note(active_dir):
            return active_dir
        qn_dir = os.path.join(mobile_base, "quickNotes")
        _ensure_dir(qn_dir)
        return qn_dir

    parts = [p for p in clean.replace("\\", "/").split("/") if p and p not in (".", "..")]
    parts = [_safe_name(p) for p in parts if _safe_name(p)]

    if not parts:
        qn_dir = os.path.join(mobile_base, "quickNotes")
        _ensure_dir(qn_dir)
        return qn_dir

    first_part = parts[0]
    possible_mobile_nb = os.path.join(mobile_base, first_part)

    if os.path.exists(possible_mobile_nb) or first_part == "quickNotes":
        target = os.path.join(mobile_base, *parts)
    else:
        active_dir = get_active_notebook_dir()
        if not is_pc_note(active_dir):
            target = os.path.join(active_dir, *parts)
        else:
            target = os.path.join(mobile_base, "quickNotes", *parts)

    # Sikkerhet: aldri utenfor notatene
    if not _is_within(target, _NOTES_ROOT):
        target = os.path.join(mobile_base, "quickNotes")
    return target


# ==============================================================================
# --- NOTATBLOKK-HÅNDTERING ---
# ==============================================================================

def get_notebooks_grouped(*args, **kwargs):
    result = {"mobile": [], "pc": []}
    docs_base = get_default_notes_dir()

    mobile_dir = os.path.join(docs_base, "mobile")
    if os.path.isdir(mobile_dir):
        try:
            for entry in os.listdir(mobile_dir):
                if entry.startswith('.'):
                    continue
                if os.path.isdir(os.path.join(mobile_dir, entry)):
                    result["mobile"].append(entry)
        except Exception:
            pass

    if "quickNotes" not in result["mobile"]:
        result["mobile"].insert(0, "quickNotes")

    pc_dir = os.path.join(docs_base, "pc")
    if os.path.isdir(pc_dir):
        try:
            for entry in os.listdir(pc_dir):
                if entry.startswith('.'):
                    continue
                if os.path.isdir(os.path.join(pc_dir, entry)):
                    result["pc"].append(entry)
        except Exception:
            pass

    result["mobile"] = sorted(set(result["mobile"]))
    result["pc"] = sorted(set(result["pc"]))
    return result


def get_notebooks(*args, **kwargs):
    try:
        grouped = get_notebooks_grouped()
        all_nbs = []
        for cat in ["mobile", "pc"]:
            for nb in grouped.get(cat, []):
                if nb not in all_nbs:
                    all_nbs.append(nb)
        if "quickNotes" not in all_nbs:
            all_nbs.insert(0, "quickNotes")
        return all_nbs
    except Exception as e:
        log(f"Feil ved henting av notatblokker: {e}")
        return ["quickNotes"]


def get_notebooks_detailed(*args, **kwargs):
    try:
        grouped = get_notebooks_grouped()
        detailed = []
        for nb in grouped.get("mobile", []):
            detailed.append({"name": nb, "category": "mobile"})
        for nb in grouped.get("pc", []):
            detailed.append({"name": nb, "category": "pc"})
        return detailed
    except Exception as e:
        log(f"Feil i get_notebooks_detailed: {e}")
        return []


def get_active_notebook(*args, **kwargs):
    return get_setting("active_notebook", "quickNotes")


def set_active_notebook(notebook_name=None, category="pc", *args, **kwargs):
    if notebook_name is None and args:
        notebook_name = args[0]
        if len(args) > 1:
            category = args[1]

    if not notebook_name:
        return "Error: Ugyldig notatblokknavn"

    clean_name = _safe_name(notebook_name, "")
    if not clean_name:
        return "Error: Ugyldig notatblokknavn"

    docs_base = get_default_notes_dir()
    if category in ("mobile", "pc"):
        target_path = os.path.join(docs_base, category, clean_name)
    else:
        if clean_name == "quickNotes":
            target_path = os.path.join(docs_base, "mobile", "quickNotes")
        else:
            mobile_path = os.path.join(docs_base, "mobile", clean_name)
            pc_path = os.path.join(docs_base, "pc", clean_name)
            if os.path.isdir(pc_path):
                target_path = pc_path
            elif os.path.isdir(mobile_path):
                target_path = mobile_path
            else:
                target_path = mobile_path

    if not _is_within(target_path, docs_base):
        return "Error: Ugyldig sti"

    _ensure_dir(target_path)
    set_setting("notes_path", target_path)
    set_setting("active_notebook", clean_name)
    log(f"Byttet aktiv notatblokk til: {clean_name} ({target_path})")
    return "OK"


def create_notebook(notebook_name=None, *args, **kwargs):
    """Oppretter en ny notatblokk under ~/Documents/notes/mobile/."""
    if notebook_name is None and args:
        notebook_name = args[0]

    clean_name = _safe_name(notebook_name, "")
    if not clean_name:
        return "Error: Ugyldig navn"

    docs_base = get_default_notes_dir()
    target_path = os.path.join(docs_base, "mobile", clean_name)
    if not _is_within(target_path, docs_base):
        return "Error: Ugyldig sti"
    _ensure_dir(target_path)
    return set_active_notebook(clean_name, "mobile")


def delete_notebook(notebook_name=None, category=None, *args, **kwargs):
    """Sletter en hel notatblokk (mappe) via navn og kategori."""
    if notebook_name is None and args:
        notebook_name = args[0]
        if len(args) > 1:
            category = args[1]

    if not notebook_name:
        return "Error: Ugyldig notatblokknavn"

    clean_name = _safe_name(notebook_name, "")
    if not clean_name:
        return "Error: Ugyldig notatblokknavn"

    if clean_name == "quickNotes":
        return "Error: Kan ikke slette quickNotes."

    docs_base = get_default_notes_dir()
    candidates = []
    if category in ("mobile", "pc"):
        candidates.append(os.path.join(docs_base, category, clean_name))
    else:
        candidates.append(os.path.join(docs_base, "mobile", clean_name))
        candidates.append(os.path.join(docs_base, "pc", clean_name))

    for cand in candidates:
        if os.path.isdir(cand) and _is_within(cand, _NOTES_ROOT):
            return delete_item(cand)

    return f"Error: Fant ikke notatblokk ({clean_name})"


# ==============================================================================
# --- SIKKERHETSSJEKK FOR PC-NOTATER ---
# ==============================================================================

def is_pc_note(file_path):
    """Sjekker om en fil befinner seg i ~/Documents/notes/pc (skrivebeskyttet)."""
    if not file_path:
        return False
    pc_dir = os.path.join(_NOTES_ROOT, "pc")
    # Hvis stien allerede er absolutt, sjekk direkte; ellers prøv resolve
    candidate = file_path
    if not os.path.isabs(candidate):
        resolved = resolve_note_path(file_path)
        candidate = resolved or file_path
    return _is_within(candidate, pc_dir)


# ==============================================================================
# --- TRESTRUKTUR OG NOTATER ---
# ==============================================================================

def extract_title_from_file(full_path):
    """Henter ut H1-tittel fra en Markdown-fil."""
    try:
        with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                line_str = line.strip()
                if not line_str:
                    continue
                if line_str.startswith('#'):
                    return line_str.lstrip('#').strip()
                words = line_str.split()
                return " ".join(words[:3])
    except Exception:
        pass
    return os.path.basename(full_path)


def get_tree_structure(*args, **kwargs):
    """Genererer trestrukturen for den aktive notatblokken til QML."""
    try:
        nb_dir = get_active_notebook_dir()
        active_nb_name = get_active_notebook()

        ignored_dirs = {".git", ".basket", "config.json", "mobile", "quickNotes"}
        children_by_parent = {}

        def add_child(parent_id, item):
            children_by_parent.setdefault(parent_id, []).append(item)

        root_files = []
        try:
            for entry in os.listdir(nb_dir):
                full_path = os.path.join(nb_dir, entry)
                if os.path.isfile(full_path) and not entry.startswith('.') and entry not in ignored_dirs:
                    root_files.append((entry, full_path))
        except Exception as e:
            log(f"Feil ved skanning av rotmappe: {e}")

        for filename, full_path in sorted(root_files, key=lambda x: x[0].lower()):
            add_child("dir:quickNotes_root", {
                "id": str(filename),
                "title": str(extract_title_from_file(full_path)),
                "is_dir": False,
                "level": 1,
                "parent": "dir:quickNotes_root"
            })

        dir_dict = {}
        for root, dirs, files in os.walk(nb_dir):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d.lower() not in ignored_dirs]
            rel_root = os.path.relpath(root, nb_dir)
            if rel_root == ".":
                continue
            valid_files = [f for f in files if not f.startswith('.') and f not in ignored_dirs]
            dir_dict[rel_root] = {
                "root": root,
                "files": sorted(valid_files, key=lambda x: x.lower())
            }

        for rel_dir in sorted(dir_dict.keys(), key=lambda x: x.lower()):
            dir_info = dir_dict[rel_dir]
            dir_id = f"dir:{rel_dir}"
            parent_dir = os.path.dirname(rel_dir)
            dir_name = os.path.basename(rel_dir)
            level = int(rel_dir.count(os.sep)) + 1
            parent_id = str(f"dir:{parent_dir}" if parent_dir and parent_dir != "." else "dir:quickNotes_root")

            add_child(parent_id, {
                "id": dir_id,
                "title": str(dir_name),
                "is_dir": True,
                "level": level,
                "parent": parent_id
            })

            for file in dir_info["files"]:
                full_path = os.path.join(dir_info["root"], file)
                rel_file_path = os.path.relpath(full_path, nb_dir)
                add_child(dir_id, {
                    "id": str(rel_file_path),
                    "title": str(extract_title_from_file(full_path)),
                    "is_dir": False,
                    "level": level + 1,
                    "parent": str(dir_id)
                })

        items = [{
            "id": "dir:quickNotes_root",
            "title": str(active_nb_name),
            "is_dir": True,
            "level": 0,
            "parent": ""
        }]

        def dfs(parent_id):
            for child in sorted(children_by_parent.get(parent_id, []),
                                key=lambda x: (not x.get("is_dir", False), x.get("title", "").lower())):
                items.append(child)
                if child.get("is_dir"):
                    dfs(child.get("id"))

        dfs("dir:quickNotes_root")
        return items
    except Exception as e:
        return [{"id": "err", "title": f"Feil: {str(e)}", "is_dir": False, "level": 0, "parent": ""}]


def get_recent_notes(limit=10, *args, **kwargs):
    """Henter de N sist endrede notatene."""
    try:
        if args and isinstance(args[0], (int, str)):
            try:
                limit = int(args[0])
            except ValueError:
                pass
        elif "limit" in kwargs:
            try:
                limit = int(kwargs["limit"])
            except ValueError:
                pass
    except Exception:
        limit = 10

    try:
        nb_dir = get_active_notebook_dir()
        files_with_mtime = []

        for root, dirs, files in os.walk(nb_dir):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in (".basket", ".git", "mobile", "quickNotes")]
            for file in files:
                if file.startswith('.') or file == "config.json":
                    continue
                full_path = os.path.join(root, file)
                rel_file_path = os.path.relpath(full_path, nb_dir)
                rel_root = os.path.relpath(root, nb_dir)
                try:
                    mtime = os.path.getmtime(full_path)
                except Exception:
                    mtime = 0
                files_with_mtime.append({
                    "full_path": full_path,
                    "rel_path": rel_file_path,
                    "parent": "" if rel_root == "." else rel_root,
                    "mtime": mtime
                })

        files_with_mtime.sort(key=lambda x: x["mtime"], reverse=True)

        recent_items = []
        for item in files_with_mtime[:limit]:
            recent_items.append({
                "id": str(item["rel_path"]),
                "title": str(extract_title_from_file(item["full_path"])),
                "is_dir": False,
                "level": 0 if not item["parent"] else int(item["parent"].count(os.sep) + 1),
                "parent": str(item["parent"])
            })
        return recent_items
    except Exception as e:
        log(f"Feil i get_recent_notes: {e}")
        return [{"id": "err", "title": f"Feil: {str(e)}", "is_dir": False, "level": 0, "parent": ""}]


def get_bookmarks(limit=10, *args, **kwargs):
    """Henter favoritter/søk fra hele ~/Documents/notes."""
    try:
        docs_base = get_default_notes_dir()
        pc_dir = os.path.join(docs_base, "pc")
        files_with_mtime = []

        for root, dirs, files in os.walk(docs_base):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in (".basket", ".git")]
            for file in files:
                if file.startswith('.') or file == "config.json":
                    continue
                full_path = os.path.join(root, file)
                rel_file_path = os.path.relpath(full_path, docs_base)
                category = "pc" if _is_within(full_path, pc_dir) else "mobile"
                try:
                    mtime = os.path.getmtime(full_path)
                except Exception:
                    mtime = 0
                files_with_mtime.append({
                    "full_path": full_path,
                    "rel_path": rel_file_path,
                    "category": category,
                    "mtime": mtime
                })

        files_with_mtime.sort(key=lambda x: x["mtime"], reverse=True)
        return [{
            "id": str(item["rel_path"]),
            "title": str(extract_title_from_file(item["full_path"])),
            "is_dir": False,
            "level": 0,
            "parent": "",
            "category": item["category"]
        } for item in files_with_mtime[:limit]]
    except Exception as e:
        log(f"Feil i get_bookmarks (global): {e}")
        return []


def _notes_root():
    return get_default_notes_dir()


def resolve_note_path(note_id):
    """
    Finner absolutt filsti for et notat/element.
    Godtar bare stier som etter realpath ligger innenfor ~/Documents/notes.
    """
    if not note_id:
        return None

    clean_path = str(note_id).replace("dir:", "").strip()
    if not clean_path:
        return None

    root = _notes_root()

    # 1) Absolutt sti: bare godta hvis den ligger under notes-roten
    if os.path.isabs(clean_path):
        if _is_within(clean_path, root) and os.path.exists(clean_path):
            return os.path.realpath(clean_path)
        return None

    # 2) Relativ sti: prøv aktiv notatblokk og deretter notes-roten
    active_nb_dir = get_active_notebook_dir()
    cleaned_rel = _clean_target_folder(clean_path)

    candidates = [
        os.path.join(active_nb_dir, cleaned_rel if cleaned_rel else clean_path),
        os.path.join(root, clean_path),
    ]
    for cand in candidates:
        if _is_within(cand, root) and os.path.exists(cand):
            return os.path.realpath(cand)

    # Ikke funnet – returner en trygg kandidat innenfor roten (eller None)
    fallback = candidates[0]
    return fallback if _is_within(fallback, root) else None


def get_note_content(note_id=None, *args, **kwargs):
    """Leser og returnerer innholdet i et notat direkte fra disken."""
    try:
        if note_id is None and args:
            note_id = args[0]
        if not note_id:
            return ""

        full_path = resolve_note_path(note_id)
        if full_path and os.path.isfile(full_path) and _is_within(full_path, _notes_root()):
            with open(full_path, 'r', encoding='utf-8', errors='replace') as f:
                return f.read()

        clean_path = str(note_id).replace("dir:", "").strip()
        return f"Feil: Filen ble ikke funnet ({clean_path})"
    except Exception as e:
        return f"Feil ved åpning av notat: {str(e)}"


def save_note_content(note_id=None, new_content="", *args, **kwargs):
    """Lagrer oppdatert innhold i et eksisterende notat."""
    try:
        if note_id is None and args:
            note_id = args[0]
            if len(args) > 1:
                new_content = args[1]

        if not note_id:
            return "Feil: Ugyldig notat-ID"

        full_path = resolve_note_path(note_id)
        if not full_path or not os.path.exists(full_path):
            return f"Feil: Fant ikke filstien for {note_id}"

        if not _is_within(full_path, get_active_notebook_dir()):
            return "Feil: Kan ikke skrive utenfor aktiv notatblokk."

        if is_pc_note(full_path):
            log(f"Redigering nektet for PC-notat: {full_path}")
            return "Feil: Kan ikke redigere filer som ligger under ~/Documents/notes/pc (skrivebeskyttet)."

        if os.path.isfile(full_path):
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(str(new_content))
            return "OK"

        return "Feil: Kan ikke skrive til en mappe."
    except Exception as e:
        return f"Feil ved lagring: {str(e)}"


def create_folder(folder_name=None, *args, **kwargs):
    """Oppretter en undermappe i den aktive notatblokken (under mobile). Blokkerer PC-mapper."""
    if folder_name is None and args:
        folder_name = args[0]
    if not folder_name or not str(folder_name).strip():
        return "Feil: Ugyldig mappenavn"

    cleaned_name = _clean_target_folder(folder_name)
    nb_dir = get_active_notebook_dir()
    try:
        target_dir = os.path.join(nb_dir, cleaned_name) if cleaned_name else nb_dir
        if not _is_within(target_dir, _notes_root()):
            return "Feil: Ugyldig mappeplassering."
        if is_pc_note(target_dir):
            log(f"Mappeoppretting nektet for PC-notatblokk: {target_dir}")
            return "Feil: Mappeoppretting nektet for PC-notatblokk (skrivebeskyttet)."
        _ensure_dir(target_dir)
        log(f"Opprettet mappe: {target_dir}")
        return "OK"
    except Exception as e:
        log(f"Feil ved opprettelse av mappe: {e}")
        return f"Feil ved opprettelse av mappe: {str(e)}"


def create_note(content_or_title="", title=None, folder_path=None, *args, **kwargs):
    """Oppretter en ny .md-fil i en mobil notatmappe basert på valgt bane eller første linje i teksten."""
    if args:
        content_or_title = args[0]
        if len(args) > 1:
            title = args[1]
        if len(args) > 2:
            folder_path = args[2]
    if "content" in kwargs:
        content_or_title = kwargs["content"]
    if "title" in kwargs:
        title = kwargs["title"]
    if "folder" in kwargs or "folder_path" in kwargs:
        folder_path = kwargs.get("folder") or kwargs.get("folder_path")

    note_content = str(content_or_title).strip() if content_or_title else ""
    if folder_path is not None:
        raw_folder = folder_path
    elif title is not None and not folder_path:
        raw_folder = title
    else:
        raw_folder = ""

    if not note_content:
        return False

    lines = [l.strip() for l in note_content.splitlines() if l.strip()]
    if lines:
        first_line = lines[0].lstrip('#').strip()
        clean_filename = re.sub(r'[\\/*?:"<>|]', "", first_line)
        note_title = _safe_name(clean_filename, "Uten tittel")
    else:
        note_title = "Uten tittel"

    target_dir = _resolve_target_note_dir(raw_folder)
    if not _is_within(target_dir, _notes_root()):
        return False

    filename = note_title if note_title.endswith(".md") else f"{note_title}.md"
    file_path = os.path.join(target_dir, filename)

    if is_pc_note(file_path) or is_pc_note(target_dir):
        log(f"Notatoppretting nektet for PC-notat: {file_path}")
        return False
    if not _is_within(file_path, _notes_root()):
        return False

    _ensure_dir(target_dir)
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(f"{note_content}\n")
        log(f"Opprettet notatfil: {file_path}")
        return True
    except Exception as e:
        log(f"Feil ved lagring av notat: {e}")
        return False


def loadFoldersForNotebook(notebook_name="ALL"):
    """Wrapper-funksjon for bakoverkompatibilitet med eldre QML-kall."""
    return get_folders(notebook_name)


def get_folders(notebook_id=None, *args, **kwargs):
    """Henter oversikt over mapper; CREATE_NOTE gir kun skrivbare mobile-mapper."""
    try:
        notebook_name = notebook_id
        if not notebook_name and args:
            notebook_name = args[0]
        if not notebook_name:
            notebook_name = kwargs.get("notebook") or kwargs.get("notebook_name")

        docs_base = get_default_notes_dir()
        mobile_base = os.path.join(docs_base, "mobile")
        pc_base = os.path.join(docs_base, "pc")
        folders = set()

        if notebook_name in ("CREATE_NOTE", "ALL_MOBILE", "MOBILE"):
            folders.add("quickNotes")
            if os.path.isdir(mobile_base):
                for root, dirs, files in os.walk(mobile_base):
                    dirs[:] = [d for d in dirs if not d.startswith('.') and d not in (".basket", ".git")]
                    rel_path = os.path.relpath(root, mobile_base)
                    if rel_path != ".":
                        folders.add(rel_path.replace("\\", "/"))
            return sorted(folders)

        folders.add("/")
        is_all = not notebook_name or str(notebook_name).strip() in (
            "ALL", "Alle notatblokker", "Alle notebooks", "Alle mapper", "/", ""
        )

        if is_all:
            for base, tag in ((mobile_base, "mobile"), (pc_base, "pc")):
                if os.path.isdir(base):
                    for root, dirs, files in os.walk(base):
                        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in (".basket", ".git")]
                        rel_path = os.path.relpath(root, base)
                        if rel_path != ".":
                            folders.add(f"{rel_path.replace(os.sep, '/')} ({tag})")
        else:
            clean_nb = _safe_name(notebook_name, "quickNotes")
            tag = "mobile"
            if clean_nb == "quickNotes":
                nb_dir = os.path.join(mobile_base, "quickNotes")
            else:
                mobile_path = os.path.join(mobile_base, clean_nb)
                pc_path = os.path.join(pc_base, clean_nb)
                if os.path.isdir(pc_path):
                    nb_dir, tag = pc_path, "pc"
                else:
                    nb_dir = mobile_path

            if os.path.isdir(nb_dir):
                for root, dirs, files in os.walk(nb_dir):
                    dirs[:] = [d for d in dirs if not d.startswith('.') and d not in (".basket", ".git", "mobile", "pc")]
                    rel_path = os.path.relpath(root, nb_dir)
                    if rel_path != ".":
                        folders.add(f"{rel_path.replace(os.sep, '/')} ({tag})")

        return sorted(folders)
    except Exception as e:
        log(f"Feil i get_folders(): {e}")
        return ["quickNotes"]


def search_notes(query="", folder="ALL", notebook="ALL", *args, **kwargs):
    """Søker på tvers av hele ~/Documents/notes."""
    try:
        if args:
            query = args[0]
            if len(args) > 1:
                folder = args[1]
            if len(args) > 2:
                notebook = args[2]

        if not query or not str(query).strip():
            return []

        search_terms = [t.strip() for t in str(query).strip().split() if t.strip()]
        if not search_terms:
            return []

        base_notes_dir = get_default_notes_dir()
        results = []

        for root, dirs, files in os.walk(base_notes_dir):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in (".basket", ".git")]
            for file in sorted(files):
                if file.startswith('.') or file == "config.json":
                    continue
                full_path = os.path.join(root, file)
                if not _is_within(full_path, base_notes_dir):
                    continue

                rel_file_path = os.path.relpath(full_path, base_notes_dir)
                rel_path_normalized = rel_file_path.replace("\\", "/")

                if notebook and notebook != "ALL":
                    if not rel_path_normalized.startswith(notebook + "/") and notebook not in rel_path_normalized.split("/"):
                        continue

                if folder and folder != "ALL":
                    clean_folder = str(folder)
                    target_category = None
                    if clean_folder.endswith(" (mobile)"):
                        clean_folder = clean_folder[:-9].strip()
                        target_category = "mobile"
                    elif clean_folder.endswith(" (pc)"):
                        clean_folder = clean_folder[:-5].strip()
                        target_category = "pc"
                    if target_category and not rel_path_normalized.startswith(target_category + "/"):
                        continue
                    if clean_folder and clean_folder != "/" and clean_folder not in rel_path_normalized:
                        continue

                note_title = extract_title_from_file(full_path)
                try:
                    with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                        file_content = f.read()
                except Exception:
                    continue

                full_text_lower = (note_title + "\n" + file_content).lower()
                if not all(term.lower() in full_text_lower for term in search_terms):
                    continue

                snippets_list = []
                total_matches_count = 0
                for term in search_terms:
                    pattern = re.compile(re.escape(term), re.IGNORECASE)
                    term_found = False
                    if pattern.search(note_title):
                        words = note_title.split()
                        highlighted = [pattern.sub(r"<b><i>\g<0></i></b>", w) if pattern.search(w) else w for w in words]
                        snippet_str = " ".join(highlighted)
                        if snippet_str not in snippets_list:
                            snippets_list.append(snippet_str)
                            total_matches_count += 1
                            term_found = True
                    if not term_found:
                        for line in file_content.splitlines():
                            line_str = line.strip()
                            if not line_str:
                                continue
                            match = pattern.search(line_str)
                            if match:
                                match_start, match_end = match.start(), match.end()
                                ws, we = match_start, match_end
                                while ws > 0 and not line_str[ws - 1].isspace():
                                    ws -= 1
                                while we < len(line_str) and not line_str[we].isspace():
                                    we += 1
                                word_text = line_str[ws:we]
                                rel_start, rel_end = match_start - ws, match_end - ws
                                highlighted_word = (word_text[:rel_start] +
                                                    f"<b><i>{word_text[rel_start:rel_end]}</i></b>" +
                                                    word_text[rel_end:])
                                before_text = line_str[:ws].strip()
                                after_text = line_str[we:].strip()
                                words_before = before_text.split()[-1:] if before_text else []
                                words_after = after_text.split()[:1] if after_text else []
                                snippet_str = f"{' '.join(words_before)} {highlighted_word} {' '.join(words_after)}".strip()
                                if snippet_str not in snippets_list:
                                    snippets_list.append(snippet_str)
                                    total_matches_count += 1
                                term_found = True
                                break
                if snippets_list:
                    results.append({
                        "title": str(note_title),
                        "path": str(rel_file_path),
                        "filename": str(file),
                        "snippets": "<br>".join(snippets_list),
                        "total_matches": total_matches_count
                    })
        return results
    except Exception as e:
        log(f"Søkefeil: {e}")
        return []


# ==============================================================================
# --- PAPIRKURV (.basket) ---
# ==============================================================================

def _get_basket_dir():
    """Returnerer stien til papirkurven (i appens egen datamappe)."""
    basket_dir = os.path.join(_APP_DATA, "basket")
    _ensure_dir(basket_dir)
    return basket_dir


def delete_item(item_id=None, *args, **kwargs):
    """Flytter fil eller mappe til papirkurven."""
    try:
        if item_id is None and args:
            item_id = args[0]
        if not item_id:
            return "Error: Ugyldig element-ID"

        clean_path = str(item_id).replace("dir:", "").strip()
        if clean_path in ("quickNotes_root", "quickNotes", "Home", ""):
            return "Error: Kan ikke slette rotmappen."

        full_path = resolve_note_path(item_id)
        if not full_path or not os.path.exists(full_path):
            return f"Error: Elementet finnes ikke ({clean_path})"

        # Sikkerhet: bare slette innenfor notatene og ikke i PC-notater
        if not _is_within(full_path, _notes_root()):
            return "Error: Kan ikke slette utenfor notatene."
        if is_pc_note(full_path):
            return "Feil: Kan ikke slette filer som ligger under ~/Documents/notes/pc (skrivebeskyttet)."

        # Hvis vi sletter den aktive notatblokken (eller en forelder av den),
        # nullstill config til quickNotes slik at den ikke gjenskappes.
        active_dir = os.path.realpath(get_active_notebook_dir())
        target_real = os.path.realpath(full_path)
        if active_dir == target_real or active_dir.startswith(target_real + os.sep):
            qn_dir = os.path.join(_NOTES_ROOT, "mobile", "quickNotes")
            _ensure_dir(qn_dir)
            set_setting("notes_path", qn_dir)
            set_setting("active_notebook", "quickNotes")
            log(f"Aktiv notatblokk ble slettet, nullstiller til quickNotes: {target_real}")

        basket_dir = _get_basket_dir()
        timestamp = int(time.time())
        basket_id = f"item_{timestamp}"
        is_dir = os.path.isdir(full_path)

        if is_dir:
            title = os.path.basename(clean_path)
            basket_item_path = os.path.join(basket_dir, basket_id)
            shutil.move(full_path, basket_item_path)
        else:
            title = extract_title_from_file(full_path)
            basket_item_path = os.path.join(basket_dir, f"{basket_id}.file")
            shutil.move(full_path, basket_item_path)

        if not _is_within(basket_item_path, basket_dir):
            return "Error: Intern feil ved flytting."

        meta = {
            "basket_id": basket_id,
            "original_rel_path": os.path.relpath(full_path, get_active_notebook_dir()),
            "notebook_dir": get_active_notebook_dir(),
            "title": title,
            "is_dir": is_dir,
            "deleted_at": timestamp
        }
        with open(os.path.join(basket_dir, f"{basket_id}.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=4, ensure_ascii=False)

        log(f"Flyttet til papirkurv: {full_path} -> {basket_id}")
        return "OK"
    except Exception as e:
        log(f"Feil ved sletting: {e}")
        return f"Error ved sletting: {str(e)}"


def get_basket_items(*args, **kwargs):
    """Henter elementer i papirkurven."""
    try:
        basket_dir = _get_basket_dir()
        items = []
        for file in os.listdir(basket_dir):
            if file.endswith(".json"):
                try:
                    with open(os.path.join(basket_dir, file), "r", encoding="utf-8") as f:
                        items.append(json.load(f))
                except Exception as e:
                    log(f"Feil ved lesing av papirkurv-meta {file}: {e}")
        items.sort(key=lambda x: x.get("deleted_at", 0), reverse=True)
        return items
    except Exception as e:
        log(f"Feil i get_basket_items: {e}")
        return []


def restore_basket_item(basket_id=None, *args, **kwargs):
    """Gjenoppretter et element fra papirkurven til sin opprinnelige plassering."""
    try:
        if basket_id is None and args:
            basket_id = args[0]
        if not basket_id:
            return "Feil: Ugyldig basket_id"

        basket_dir = _get_basket_dir()
        clean_id = _safe_name(basket_id, "")
        if not clean_id:
            return "Feil: Ugyldig basket_id"

        meta_path = os.path.join(basket_dir, f"{clean_id}.json")
        if not os.path.exists(meta_path):
            return f"Feil: Fant ikke metadata for {clean_id}"

        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)

        original_rel_path = meta.get("original_rel_path") or ""
        notebook_dir = meta.get("notebook_dir") or get_active_notebook_dir()
        is_dir = meta.get("is_dir", False)

        # Sikkerhet: notebook_dir må være innenfor notatene, og target innenfor den
        if not _is_within(notebook_dir, _notes_root()):
            return "Feil: Ugyldig notatblokkmappe i metadata."
        target_path = os.path.join(notebook_dir, original_rel_path)
        if not _is_within(target_path, _notes_root()):
            return "Feil: Ugyldig gjenopprettingssti i metadata."
        if is_pc_note(target_path):
            return "Feil: Kan ikke gjenopprette i PC-notatblokk."

        basket_item_path = os.path.join(basket_dir, clean_id if is_dir else f"{clean_id}.file")
        if not _is_within(basket_item_path, basket_dir):
            return "Feil: Ugyldig element i papirkurven."
        if not os.path.exists(basket_item_path):
            return "Feil: Selve elementet ble ikke funnet i papirkurven."

        target_parent = os.path.dirname(target_path)
        if target_parent and not os.path.exists(target_parent):
            _ensure_dir(target_parent)

        if os.path.exists(target_path):
            if is_dir:
                target_path = f"{target_path}_gjenopprettet_{int(time.time())}"
            else:
                base, ext = os.path.splitext(target_path)
                target_path = f"{base}_gjenopprettet_{int(time.time())}{ext}"

        shutil.move(basket_item_path, target_path)
        try:
            os.remove(meta_path)
        except Exception:
            pass

        log(f"Gjenopprettet fra papirkurv: {clean_id} -> {target_path}")
        return "OK"
    except Exception as e:
        log(f"Feil ved gjenoppretting: {e}")
        return f"Error ved gjenoppretting: {str(e)}"


def empty_basket(*args, **kwargs):
    """Tømmer hele papirkurven permanent."""
    try:
        basket_dir = _get_basket_dir()
        for entry in os.listdir(basket_dir):
            full_path = os.path.join(basket_dir, entry)
            if not _is_within(full_path, basket_dir):
                continue
            try:
                if os.path.isdir(full_path):
                    shutil.rmtree(full_path)
                else:
                    os.remove(full_path)
            except Exception as e:
                log(f"Feil ved sletting av {full_path} i papirkurv: {e}")
        log("Papirkurven ble tømt.")
        return "OK"
    except Exception as e:
        log(f"Feil ved tømming av papirkurv: {e}")
        return f"Error: {str(e)}"


def delete_permanently(basket_id=None, *args, **kwargs):
    """Sletter et element permanent fra papirkurven."""
    try:
        if basket_id is None and args:
            basket_id = args[0]
        if not basket_id:
            return "Feil: Ugyldig basket_id"

        basket_dir = _get_basket_dir()
        clean_id = _safe_name(basket_id, "")
        if not clean_id:
            return "Feil: Ugyldig basket_id"

        meta_path = os.path.join(basket_dir, f"{clean_id}.json")
        if os.path.exists(meta_path):
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            is_dir = meta.get("is_dir", False)
        else:
            is_dir = os.path.isdir(os.path.join(basket_dir, clean_id))

        item_path = os.path.join(basket_dir, clean_id if is_dir else f"{clean_id}.file")
        if not _is_within(item_path, basket_dir):
            return "Feil: Ugyldig element i papirkurven."
        if os.path.exists(item_path):
            if is_dir:
                shutil.rmtree(item_path)
            else:
                os.remove(item_path)

        if os.path.exists(meta_path):
            os.remove(meta_path)

        log(f"Slettet permanent fra papirkurv: {clean_id}")
        return "OK"
    except Exception as e:
        log(f"Feil ved permanent sletting: {e}")
        return f"Error: {str(e)}"
