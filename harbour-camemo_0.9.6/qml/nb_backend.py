import os
import re
import shutil
import json
import time
from datetime import datetime

# Loggfil for feilsøking
LOG_FILE = os.path.expanduser("~/nbsail_debug.log")


def log(msg):
    """Skriver meldinger til stdout og loggfil."""
    try:
        safe_msg = str(msg)
        clean_stdout_msg = safe_msg.encode('ascii', errors='backslashreplace').decode('ascii')
        print(f"[NBSAIL] {clean_stdout_msg}")

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(f"[{timestamp}] {safe_msg}\n")
    except Exception:
        pass


def get_default_notes_dir(*args, **kwargs):
    """Returnerer hovedmappen for alle notater (~/Documents/notes)."""
    docs_notes = os.path.expanduser("~/Documents/notes")
    if not os.path.exists(docs_notes):
        try:
            os.makedirs(docs_notes, exist_ok=True)
        except Exception:
            pass
    return docs_notes


def get_mobile_base_dir(*args, **kwargs):
    """Returnerer mappen hvor mobile notatbøker ligger (~/Documents/notes/mobile)."""
    mobile_dir = os.path.expanduser("~/Documents/notes/mobile")
    if not os.path.exists(mobile_dir):
        try:
            os.makedirs(mobile_dir, exist_ok=True)
        except Exception:
            pass
    return mobile_dir


def init_environment(*args, **kwargs):
    """Initialiserer innstillinger og config.json hvis den ikke finnes."""
    default_quicknotes = os.path.expanduser("~/Documents/notes/mobile/quickNotes")
    os.makedirs(default_quicknotes, exist_ok=True)

    config_dir = os.path.expanduser("~/.config/NBsail")
    config_file = os.path.join(config_dir, "config.json")

    default_config = {
        "notes_path": default_quicknotes,
        "active_notebook": "quickNotes",
        "language": "en"
    }

    if not os.path.exists(config_dir):
        try:
            os.makedirs(config_dir, exist_ok=True)
        except Exception:
            pass

    if not os.path.exists(config_file):
        try:
            with open(config_file, "w", encoding="utf-8") as f:
                json.dump(default_config, f, indent=4)
        except Exception as e:
            log(f"Feil ved opprettelse av config.json: {e}")
        return default_config

    try:
        with open(config_file, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        log(f"Feil ved lesing av config.json: {e}")
        return default_config


def get_setting(key="active_notebook", default=None, *args, **kwargs):
    """Henter en innstilling fra config.json."""
    config = init_environment()
    return config.get(key, default)


def set_setting(key=None, value=None, *args, **kwargs):
    """Oppdaterer en innstilling i config.json."""
    if not key:
        return "Error: Missing key"
    config_dir = os.path.expanduser("~/.config/NBsail")
    config_file = os.path.join(config_dir, "config.json")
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
    """Henter den absolutte stien til mappen for den aktive notatblokken."""
    notes_path = get_setting("notes_path", "")
    if notes_path and os.path.exists(notes_path):
        return notes_path

    active_nb = get_setting("active_notebook", "quickNotes")

    if active_nb == "quickNotes":
        special_quicknotes = os.path.expanduser("~/Documents/notes/mobile/quickNotes")
        if not os.path.exists(special_quicknotes):
            os.makedirs(special_quicknotes, exist_ok=True)
        return special_quicknotes

    docs_base = get_default_notes_dir()
    mobile_path = os.path.join(docs_base, "mobile", active_nb)
    pc_path = os.path.join(docs_base, "pc", active_nb)

    if os.path.exists(pc_path):
        return pc_path
    elif os.path.exists(mobile_path):
        return mobile_path
    else:
        os.makedirs(mobile_path, exist_ok=True)
        return mobile_path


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

    active_nb = get_active_notebook()
    while parts and parts[0] in ("mobile", "pc", "quickNotes", active_nb):
        parts.pop(0)

    return os.path.join(*parts) if parts else ""


def _resolve_target_note_dir(folder_path):
    """Beregner den faktiske mappen for et nytt notat under ~/Documents/notes/mobile/."""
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
        else:
            qn_dir = os.path.join(mobile_base, "quickNotes")
            os.makedirs(qn_dir, exist_ok=True)
            return qn_dir

    parts = [p for p in clean.replace("\\", "/").split("/") if p and p not in (".", "..")]

    if not parts:
        qn_dir = os.path.join(mobile_base, "quickNotes")
        os.makedirs(qn_dir, exist_ok=True)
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

    return target


# ==============================================================================
# --- NOTATBLOKK-HÅNDTERING ---
# ==============================================================================

def get_notebooks_grouped(*args, **kwargs):
    """Returnerer notatblokker strengt gruppert etter 'mobile' og 'pc' uten kollisjon."""
    result = {
        "mobile": [],
        "pc": []
    }

    docs_base = get_default_notes_dir()

    mobile_dir = os.path.join(docs_base, "mobile")
    if os.path.exists(mobile_dir):
        try:
            for entry in os.listdir(mobile_dir):
                full_path = os.path.join(mobile_dir, entry)
                if os.path.isdir(full_path) and not entry.startswith('.'):
                    result["mobile"].append(entry)
        except Exception:
            pass

    if "quickNotes" not in result["mobile"]:
        result["mobile"].insert(0, "quickNotes")

    pc_dir = os.path.join(docs_base, "pc")
    if os.path.exists(pc_dir):
        try:
            for entry in os.listdir(pc_dir):
                full_path = os.path.join(pc_dir, entry)
                if os.path.isdir(full_path) and not entry.startswith('.'):
                    result["pc"].append(entry)
        except Exception:
            pass

    result["mobile"] = sorted(list(set(result["mobile"])))
    result["pc"] = sorted(list(set(result["pc"])))
    return result


def get_notebooks(*args, **kwargs):
    """Returnerer en flat sortert liste over alle notatblokker."""
    try:
        grouped = get_notebooks_grouped()
        all_nbs = []
        for cat in ["mobile", "pc"]:
            if cat in grouped:
                for nb in grouped[cat]:
                    if nb not in all_nbs:
                        all_nbs.append(nb)
        if "quickNotes" not in all_nbs:
            all_nbs.insert(0, "quickNotes")
        return all_nbs
    except Exception as e:
        log(f"Feil ved henting av notatblokker: {e}")
        return ["quickNotes"]


def get_notebooks_detailed(*args, **kwargs):
    """Returnerer notatbøker med eksplisitt kategori (mobile/pc)."""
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
    """Returnerer navnet på aktiv notatblokk."""
    return get_setting("active_notebook", "quickNotes")


def set_active_notebook(notebook_name=None, category="pc", *args, **kwargs):
    """Bytter aktiv notatblokk ved å bruke både navn og kategori for å unngå kollisjoner."""
    if notebook_name is None and args:
        notebook_name = args[0]
        if len(args) > 1:
            category = args[1]

    if not notebook_name:
        return "Error: Ugyldig notatblokknavn"

    clean_name = str(notebook_name).strip()
    docs_base = get_default_notes_dir()

    if category and category in ("mobile", "pc"):
        target_path = os.path.join(docs_base, category, clean_name)
    else:
        if clean_name == "quickNotes":
            target_path = os.path.expanduser("~/Documents/notes/mobile/quickNotes")
        else:
            mobile_path = os.path.join(docs_base, "mobile", clean_name)
            pc_path = os.path.join(docs_base, "pc", clean_name)

            if os.path.exists(pc_path):
                target_path = pc_path
            elif os.path.exists(mobile_path):
                target_path = mobile_path
            else:
                target_path = mobile_path

    os.makedirs(target_path, exist_ok=True)

    set_setting("notes_path", target_path)
    set_setting("active_notebook", clean_name)
    log(f"Byttet aktiv notatblokk til: {clean_name} under {category} ({target_path})")
    return "OK"


def create_notebook(notebook_name=None, *args, **kwargs):
    """Oppretter en ny notatblokk under ~/Documents/notes/mobile/."""
    if notebook_name is None and args:
        notebook_name = args[0]

    if not notebook_name or not str(notebook_name).strip():
        return "Error: Ugyldig navn"

    clean_name = str(notebook_name).strip()
    docs_base = get_default_notes_dir()
    target_path = os.path.join(docs_base, "mobile", clean_name)
    os.makedirs(target_path, exist_ok=True)

    return set_active_notebook(clean_name, "mobile")


# ==============================================================================
# --- SIKKERHETSSJEKK FOR PC-NOTATER ---
# ==============================================================================

def is_pc_note(file_path):
    """Sjekker om en fil befinner seg i ~/Documents/notes/pc."""
    if not file_path:
        return False

    # Løs opp stien slik at relative ID-er (fra QML) blir riktige absolutte stier
    resolved_path = resolve_note_path(file_path)
    check_path = resolved_path if resolved_path else file_path

    pc_dir = os.path.abspath(os.path.expanduser("~/Documents/notes/pc"))
    abs_path = os.path.abspath(check_path)
    return abs_path.startswith(pc_dir)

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
                else:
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
            if parent_id not in children_by_parent:
                children_by_parent[parent_id] = []
            children_by_parent[parent_id].append(item)

        root_files = []
        try:
            for entry in os.listdir(nb_dir):
                full_path = os.path.join(nb_dir, entry)
                if os.path.isfile(full_path) and not entry.startswith('.') and entry not in ignored_dirs:
                    root_files.append((entry, full_path))
        except Exception as e:
            log(f"Feil ved skanning av rotmappe: {e}")

        for filename, full_path in sorted(root_files, key=lambda x: x[0].lower()):
            display_title = extract_title_from_file(full_path)
            add_child("dir:quickNotes_root", {
                "id": str(filename),
                "title": str(display_title),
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

        sorted_dir_keys = sorted(dir_dict.keys(), key=lambda x: x.lower())

        for rel_dir in sorted_dir_keys:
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
                display_title = extract_title_from_file(full_path)

                add_child(dir_id, {
                    "id": str(rel_file_path),
                    "title": str(display_title),
                    "is_dir": False,
                    "level": level + 1,
                    "parent": str(dir_id)
                })

        items = []
        root_item = {
            "id": "dir:quickNotes_root",
            "title": str(active_nb_name),
            "is_dir": True,
            "level": 0,
            "parent": ""
        }
        items.append(root_item)

        def dfs(parent_id):
            if parent_id in children_by_parent:
                sorted_children = sorted(
                    children_by_parent[parent_id],
                    key=lambda x: (not x.get("is_dir", False), x.get("title", "").lower())
                )
                for child in sorted_children:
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

                parent_dir = "" if rel_root == "." else rel_root

                files_with_mtime.append({
                    "full_path": full_path,
                    "rel_path": rel_file_path,
                    "parent": parent_dir,
                    "mtime": mtime
                })

        files_with_mtime.sort(key=lambda x: x["mtime"], reverse=True)

        recent_items = []
        for item in files_with_mtime[:limit]:
            display_title = extract_title_from_file(item["full_path"])
            recent_items.append({
                "id": str(item["rel_path"]),
                "title": str(display_title),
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
        pc_dir = os.path.abspath(os.path.join(docs_base, "pc"))
        files_with_mtime = []

        for root, dirs, files in os.walk(docs_base):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in (".basket", ".git")]

            for file in files:
                if file.startswith('.') or file == "config.json":
                    continue

                full_path = os.path.join(root, file)
                rel_file_path = os.path.relpath(full_path, docs_base)

                abs_path = os.path.abspath(full_path)
                category = "pc" if abs_path.startswith(pc_dir) else "mobile"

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

        recent_items = []
        for item in files_with_mtime[:limit]:
            display_title = extract_title_from_file(item["full_path"])
            recent_items.append({
                "id": str(item["rel_path"]),
                "title": str(display_title),
                "is_dir": False,
                "level": 0,
                "parent": "",
                "category": item["category"]
            })

        return recent_items
    except Exception as e:
        log(f"Feil i get_bookmarks (global): {e}")
        return []


def resolve_note_path(note_id):
    """Hjelpefunksjon for å finne absolutt filsti for et notat/element."""
    if not note_id:
        return None

    clean_path = str(note_id).replace("dir:", "").strip()
    if not clean_path:
        return None

    if os.path.isabs(clean_path) and os.path.exists(clean_path):
        return clean_path

    active_nb_dir = get_active_notebook_dir()
    cleaned_rel = _clean_target_folder(clean_path)

    path_in_active = os.path.join(active_nb_dir, cleaned_rel if cleaned_rel else clean_path)
    if os.path.exists(path_in_active):
        return path_in_active

    base_dir = get_default_notes_dir()
    path_in_base = os.path.join(base_dir, clean_path)
    if os.path.exists(path_in_base):
        return path_in_base

    return path_in_active


def get_note_content(note_id=None, *args, **kwargs):
    """Leser og returnerer innholdet i et notat direkte fra disken."""
    try:
        if note_id is None and args:
            note_id = args[0]
        if not note_id:
            return ""

        full_path = resolve_note_path(note_id)

        if full_path and os.path.exists(full_path) and os.path.isfile(full_path):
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

        if is_pc_note(target_dir):
            log(f"Mappeoppretting nektet for PC-notatblokk: {target_dir}")
            return "Feil: Mappeoppretting nektet for PC-notatblokk (skrivebeskyttet)."

        os.makedirs(target_dir, exist_ok=True)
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

    note_content = ""
    raw_folder = ""

    if folder_path is not None:
        note_content = str(content_or_title).strip() if content_or_title else ""
        raw_folder = folder_path
    elif title is not None and not folder_path:
        note_content = str(content_or_title).strip() if content_or_title else ""
        raw_folder = title
    else:
        note_content = str(content_or_title).strip() if content_or_title else ""

    if not note_content:
        return False

    lines = [l.strip() for l in note_content.splitlines() if l.strip()]
    if lines:
        first_line = lines[0].lstrip('#').strip()
        clean_filename = re.sub(r'[\\/*?:"<>|]', "", first_line)
        note_title = clean_filename if clean_filename else "Uten tittel"
    else:
        note_title = "Uten tittel"

    target_dir = _resolve_target_note_dir(raw_folder)

    filename = f"{note_title}.md" if not note_title.endswith('.md') else note_title
    file_path = os.path.join(target_dir, filename)

    if is_pc_note(file_path) or is_pc_note(target_dir):
        log(f"Notatoppretting nektet for PC-notat: {file_path}")
        return False

    os.makedirs(target_dir, exist_ok=True)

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
    """
    Henter oversikt over mapper.
    Ved 'CREATE_NOTE' hentes alle mobile/skrivbare mapper slik at brukeren
    kan velge fritt uten å bli sperret av skrivebeskyttede PC-mapper.
    """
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

        # Spesialmodus for "Nytt notat": Hent kun mobile/skrivbare mapper
        if notebook_name in ("CREATE_NOTE", "ALL_MOBILE", "MOBILE"):
            folders.add("quickNotes")
            if os.path.exists(mobile_base):
                for root, dirs, files in os.walk(mobile_base):
                    dirs[:] = [d for d in dirs if not d.startswith('.') and d not in (".basket", ".git")]
                    rel_path = os.path.relpath(root, mobile_base)
                    if rel_path != ".":
                        clean_rel = rel_path.replace("\\", "/")
                        folders.add(clean_rel)
            return sorted(list(folders))

        folders.add("/")
        is_all = not notebook_name or str(notebook_name).strip() in (
            "ALL", "Alle notatblokker", "Alle notebooks", "Alle mapper", "/", ""
        )

        if is_all:
            if os.path.exists(mobile_base):
                for root, dirs, files in os.walk(mobile_base):
                    dirs[:] = [d for d in dirs if not d.startswith('.') and d not in (".basket", ".git")]
                    rel_path = os.path.relpath(root, mobile_base)
                    if rel_path != ".":
                        folders.add(f"{rel_path} (mobile)")

            if os.path.exists(pc_base):
                for root, dirs, files in os.walk(pc_base):
                    dirs[:] = [d for d in dirs if not d.startswith('.') and d not in (".basket", ".git")]
                    rel_path = os.path.relpath(root, pc_base)
                    if rel_path != ".":
                        folders.add(f"{rel_path} (pc)")
        else:
            clean_nb = str(notebook_name).strip()
            tag = "mobile"
            if clean_nb == "quickNotes":
                nb_dir = os.path.expanduser("~/Documents/notes/mobile/quickNotes")
            else:
                mobile_path = os.path.join(mobile_base, clean_nb)
                pc_path = os.path.join(pc_base, clean_nb)

                if os.path.exists(pc_path):
                    nb_dir = pc_path
                    tag = "pc"
                elif os.path.exists(mobile_path):
                    nb_dir = mobile_path
                    tag = "mobile"
                else:
                    nb_dir = mobile_path

            if os.path.exists(nb_dir):
                for root, dirs, files in os.walk(nb_dir):
                    dirs[:] = [d for d in dirs if not d.startswith('.') and d not in (".basket", ".git", "mobile", "pc")]
                    rel_path = os.path.relpath(root, nb_dir)
                    if rel_path != ".":
                        folders.add(f"{rel_path} ({tag})")

        return sorted(list(folders))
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
                matches_all_terms = all(term.lower() in full_text_lower for term in search_terms)

                if not matches_all_terms:
                    continue

                lines = file_content.splitlines()
                snippets_list = []
                total_matches_count = 0

                for term in search_terms:
                    pattern = re.compile(re.escape(term), re.IGNORECASE)
                    term_found = False

                    if pattern.search(note_title):
                        words = note_title.split()
                        highlighted_words = []
                        for w in words:
                            if pattern.search(w):
                                highlighted_words.append(pattern.sub(r"<b><i>\g<0></i></b>", w))
                            else:
                                highlighted_words.append(w)
                        snippet_str = " ".join(highlighted_words)
                        if snippet_str not in snippets_list:
                            snippets_list.append(snippet_str)
                            total_matches_count += 1
                            term_found = True

                    if not term_found:
                        for line in lines:
                            line_str = line.strip()
                            if not line_str:
                                continue

                            match = pattern.search(line_str)
                            if match:
                                match_start = match.start()
                                match_end = match.end()

                                word_start = match_start
                                word_end = match_end

                                while word_start > 0 and not line_str[word_start - 1].isspace():
                                    word_start -= 1
                                while word_end < len(line_str) and not line_str[word_end].isspace():
                                    word_end += 1

                                word_text = line_str[word_start:word_end]

                                rel_start = match_start - word_start
                                rel_end = match_end - word_start
                                highlighted_word = (
                                    word_text[:rel_start] +
                                    f"<b><i>{word_text[rel_start:rel_end]}</i></b>" +
                                    word_text[rel_end:]
                                )

                                before_text = line_str[:word_start].strip()
                                words_before = before_text.split()[-1:] if before_text else []

                                after_text = line_str[word_end:].strip()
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
    """Returnerer stien til papirkurven."""
    basket_dir = os.path.expanduser("~/.config/NBsail/.basket")
    os.makedirs(basket_dir, exist_ok=True)
    return basket_dir


def delete_item(item_id=None, *args, **kwargs):
    """Flytter fil eller mappe til papirkurven."""
    try:
        if item_id is None and args:
            item_id = args[0]
        if not item_id:
            return "Error: Ugyldig element-ID"

        full_path = resolve_note_path(item_id)
        if full_path and is_pc_note(full_path):
            return "Feil: Kan ikke slette filer som ligger under ~/Documents/notes/pc (skrivebeskyttet)."

        basket_dir = _get_basket_dir()
        clean_path = str(item_id).replace("dir:", "").strip()

        if clean_path in ("quickNotes_root", "quickNotes", "Home", ""):
            return "Error: Kan ikke slette rotmappen."

        if not full_path or not os.path.exists(full_path):
            return f"Error: Elementet finnes ikke ({clean_path})"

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

        meta = {
            "basket_id": basket_id,
            "original_rel_path": clean_path,
            "notebook_dir": get_active_notebook_dir(),
            "title": title,
            "is_dir": is_dir,
            "deleted_at": timestamp
        }

        meta_path = os.path.join(basket_dir, f"{basket_id}.json")
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=4, ensure_ascii=False)

        log(f"Flyttet til papirkurv: {clean_path} -> {basket_id}")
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
                meta_path = os.path.join(basket_dir, file)
                try:
                    with open(meta_path, "r", encoding="utf-8") as f:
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
        clean_id = str(basket_id).strip()

        meta_path = os.path.join(basket_dir, f"{clean_id}.json")
        if not os.path.exists(meta_path):
            return f"Feil: Fant ikke metadata for {clean_id}"

        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)

        original_rel_path = meta.get("original_rel_path")
        notebook_dir = meta.get("notebook_dir") or get_active_notebook_dir()
        is_dir = meta.get("is_dir", False)

        if not original_rel_path:
            return "Feil: Ugyldig metadata (mangler opprinnelig sti)"

        if is_dir:
            basket_item_path = os.path.join(basket_dir, clean_id)
        else:
            basket_item_path = os.path.join(basket_dir, f"{clean_id}.file")

        if not os.path.exists(basket_item_path):
            return "Feil: Selve elementet ble ikke funnet i papirkurven."

        target_path = os.path.join(notebook_dir, original_rel_path)

        target_parent = os.path.dirname(target_path)
        if target_parent and not os.path.exists(target_parent):
            os.makedirs(target_parent, exist_ok=True)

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
        if not os.path.exists(basket_dir):
            return "OK"

        for entry in os.listdir(basket_dir):
            full_path = os.path.join(basket_dir, entry)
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
        clean_id = str(basket_id).strip()

        meta_path = os.path.join(basket_dir, f"{clean_id}.json")
        if os.path.exists(meta_path):
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            is_dir = meta.get("is_dir", False)
        else:
            is_dir = os.path.isdir(os.path.join(basket_dir, clean_id))

        # Slett selve filen eller mappen
        if is_dir:
            item_path = os.path.join(basket_dir, clean_id)
            if os.path.exists(item_path):
                shutil.rmtree(item_path)
        else:
            item_path = os.path.join(basket_dir, f"{clean_id}.file")
            if os.path.exists(item_path):
                os.remove(item_path)

        # Slett metadatafilen (.json)
        if os.path.exists(meta_path):
            os.remove(meta_path)

        log(f"Slettet permanent fra papirkurv: {clean_id}")
        return "OK"
    except Exception as e:
        log(f"Feil ved permanent sletting: {e}")
        return f"Error: {str(e)}"
