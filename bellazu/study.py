"""NJ real-estate exam study content and progress (no Streamlit, no network).

Content comes from data/study/catalog.json in the source tree, or from
data/study.lock (compressed + encrypted with the app passcode) on the server.
Lesson podcasts come from data/podcast.lock (the 12 MP3s zipped and encrypted
the same way); scripts and raw MP3s stay out of the public tree.
Progress is a plain dict meant to live on the saved-homes list (saves.normalize
keeps it, encrypted like the homes themselves). Nothing here reads a listing
API or a RentCast key.
"""
from __future__ import annotations

import base64
import hashlib
import io
import zipfile
import json
import random
import re
import zlib
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import keylock

ROOT = Path(__file__).resolve().parent.parent
PLAIN = ROOT / "data" / "study" / "catalog.json"   # readable copy (source tree only)
LOCK = ROOT / "data" / "study.lock"                # what ships
PODLOCK = ROOT / "data" / "podcast.lock"           # encrypted lesson MP3s (what ships)
TZ = ZoneInfo("America/New_York")
_MEMO = {}
_POD_MEMO = {}

EXAM_Q = 110
EXAM_MIN = 240
EXAM_PASS = 70


def today() -> str:
    return datetime.now(TZ).date().isoformat()


def pack(plain_json: str) -> str:
    return base64.b64encode(zlib.compress(plain_json.encode(), 9)).decode()


def unpack(txt: str) -> str:
    return zlib.decompress(base64.b64decode(txt)).decode()


def load(passcode=None):
    """Catalog dict or None. Plain JSON when present, else the lock opened with the passcode."""
    try:
        if PLAIN.exists():
            k = ("plain", PLAIN.stat().st_mtime)
            if k not in _MEMO:
                _MEMO.clear()
                _MEMO[k] = json.loads(PLAIN.read_text(encoding="utf-8"))
            return _MEMO[k]
        if LOCK.exists() and passcode:
            k = ("lock", passcode)
            if k not in _MEMO:
                raw = keylock.unlock(LOCK, passcode)
                _MEMO.clear()
                _MEMO[k] = json.loads(unpack(raw)) if raw else None
            return _MEMO[k]
    except Exception:
        return None
    return None


def load_audio(passcode=None):
    """dict lesson_id -> MP3 bytes, or empty dict. Decrypts data/podcast.lock once per process."""
    if not passcode or not PODLOCK.exists():
        return {}
    k = ("pod", passcode, PODLOCK.stat().st_mtime, PODLOCK.stat().st_size)
    if k in _POD_MEMO:
        return _POD_MEMO[k]
    try:
        raw, meta = keylock.unlock_bin(PODLOCK, passcode)
        if not raw:
            _POD_MEMO[k] = {}
            return {}
        out = {}
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for name in z.namelist():
                if not name.endswith(".mp3"):
                    continue
                lid = Path(name).stem
                data = z.read(name)
                for f in (meta.get("files") or []):
                    if f.get("id") == lid and f.get("sha256") and hashlib.sha256(data).hexdigest() != f["sha256"]:
                        data = None
                        break
                if data:
                    out[lid] = data
        _POD_MEMO.clear()
        _POD_MEMO[k] = out
        return out
    except Exception:
        return {}


def audio_for(passcode, lesson_id):
    """MP3 bytes for one lesson, or None."""
    if not lesson_id:
        return None
    return load_audio(passcode).get(lesson_id)


def empty_progress():
    return {
        "t": 0,
        "exam_date": None,
        "target": 75,
        "streak_last": None,
        "streak": 0,
        "best_streak": 0,
        "days": [],
        "lessons": {},
        "cards": {},
        "qs": {},
        "errors": {},
        "errors_cleared": {},
        "seeded": False,
        "seed_groups": [],
        "runs": {},
        "wrong_log": [],
        "attempts": [],
    }


def _ymd(s):
    if isinstance(s, str) and re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        try:
            date.fromisoformat(s)
            return s
        except Exception:
            return None
    return None


def _int(v, lo, hi, default=0):
    try:
        n = int(v)
    except Exception:
        return default
    return max(lo, min(hi, n))


def _float(v, lo, hi, default=0.0):
    try:
        n = float(v)
    except Exception:
        return default
    return max(lo, min(hi, n))


def norm_progress(d):
    """Keep only study fields (no names, no money, no addresses)."""
    if not isinstance(d, dict):
        return None
    out = empty_progress()
    out["t"] = _int(d.get("t"), 0, 10**15, 0)
    out["exam_date"] = _ymd(d.get("exam_date"))
    out["target"] = _int(d.get("target"), 50, 100, 75)
    out["streak_last"] = _ymd(d.get("streak_last"))
    out["streak"] = _int(d.get("streak"), 0, 10000, 0)
    out["best_streak"] = max(out["streak"], _int(d.get("best_streak"), 0, 10000, 0))
    days = d.get("days") if isinstance(d.get("days"), list) else []
    out["days"] = [x for x in days if _ymd(x)][-120:]
    out["seeded"] = bool(d.get("seeded"))
    raw_groups = d.get("seed_groups") if isinstance(d.get("seed_groups"), list) else []
    out["seed_groups"] = []
    for g in raw_groups[:40]:
        if isinstance(g, str) and g.strip():
            s = g.strip()[:40]
            if s not in out["seed_groups"]:
                out["seed_groups"].append(s)
    lessons = d.get("lessons") if isinstance(d.get("lessons"), dict) else {}
    for lid, rec in list(lessons.items())[:40]:
        if not isinstance(lid, str) or not isinstance(rec, dict):
            continue
        out["lessons"][lid[:24]] = {
            "manual": bool(rec.get("manual")),
            "quiz_best": _int(rec.get("quiz_best"), 0, 100, 0),
            "tf_best": _int(rec.get("tf_best"), 0, 100, 0),
            "seen": _int(rec.get("seen"), 0, 100000, 0),
        }
    cards = d.get("cards") if isinstance(d.get("cards"), dict) else {}
    for cid, rec in list(cards.items())[:2500]:
        if not isinstance(cid, str) or not isinstance(rec, dict):
            continue
        out["cards"][cid[:96]] = {
            "updated": _int(rec.get("updated"), 0, 10**15, 0),
            "ef": _float(rec.get("ef"), 1.3, 3.0, 2.5),
            "iv": _int(rec.get("iv"), 0, 3650, 0),
            "n": _int(rec.get("n"), 0, 10000, 0),
            "l": _int(rec.get("l"), 0, 10000, 0),
            "due": _ymd(rec.get("due")) or today(),
            "last": _ymd(rec.get("last")),
        }
    qs = d.get("qs") if isinstance(d.get("qs"), dict) else {}
    for qid, rec in list(qs.items())[:4000]:
        if not isinstance(qid, str) or not isinstance(rec, dict):
            continue
        out["qs"][qid[:80]] = {
            "updated": _int(rec.get("updated"), 0, 10**15, 0),
            "n": _int(rec.get("n"), 0, 10000, 0),
            "w": _int(rec.get("w"), 0, 10000, 0),
            "ok": _int(rec.get("ok"), 0, 10000, 0),
            "last": _ymd(rec.get("last")),
            "last_ok": bool(rec.get("last_ok")),
        }
    errors = d.get("errors") if isinstance(d.get("errors"), dict) else {}
    for qid, rec in list(errors.items())[:2000]:
        if not isinstance(qid, str) or not isinstance(rec, dict):
            continue
        out["errors"][qid[:80]] = {
            "updated": _int(rec.get("updated"), 0, 10**15, 0),
            "n": _int(rec.get("n"), 1, 10000, 1),
            "ok_streak": _int(rec.get("ok_streak"), 0, 100, 0),
            "pick": str(rec.get("pick") or "")[:4],
            "src": str(rec.get("src") or "app")[:12],
            "last": _ymd(rec.get("last")),
        }
    cleared = d.get("errors_cleared")
    if isinstance(cleared, dict):
        out["errors_cleared"] = {qid[:80]: _int(t, 0, 10**15, 0)
                                 for qid, t in list(cleared.items())[:4000] if isinstance(qid, str)}
    out["runs"] = _norm_runs(d.get("runs"))
    out["wrong_log"] = _norm_wrong_log(d.get("wrong_log"))
    out["attempts"] = _norm_attempts(d.get("attempts"))
    return out


ATTEMPTS_MAX = 80


def _norm_attempts(raw):
    """Every attempt (quiz, true/false, mock exam, math practice, math exam...) with each picked answer, kept
    after it is finished, abandoned or replaced by a new one, so «Mis resultados» can always show it again.
    Only ids and letters (question text comes from the catalog). One record per (kind, t0); newest last, capped."""
    out = {}
    if not isinstance(raw, list):
        return []
    for rec in raw[-(ATTEMPTS_MAX * 2):]:
        if not isinstance(rec, dict) or rec.get("k") not in RUN_KINDS:
            continue
        t0 = _int(rec.get("t0"), 0, 10**15, 0)
        ids = [x[:80] for x in (rec.get("ids") if isinstance(rec.get("ids"), list) else []) if isinstance(x, str)][:300]
        if not t0 or not ids:
            continue
        ans = rec.get("answers") if isinstance(rec.get("answers"), dict) else {}
        r = {"k": rec["k"], "t0": t0, "t": _int(rec.get("t"), 0, 10**15, t0), "ids": ids,
             "answers": {k[:80]: str(v or "")[:_ans_max(rec["k"])] for k, v in list(ans.items())[:300] if isinstance(k, str) and k[:80] in ids},
             "done": bool(rec.get("done"))}
        if rec.get("note"):
            r["note"] = str(rec.get("note"))[:24]
        key = (r["k"], t0)
        if key not in out or r["t"] >= out[key]["t"]:
            out[key] = r
    rows = sorted(out.values(), key=lambda r: (r["t"], r["t0"]))
    return rows[-ATTEMPTS_MAX:]


def attempt_put(prog, kind, data, done=False, t=None):
    """Upsert this attempt in prog['attempts'] (called on every saved answer, and at the end with done=True)."""
    if prog is None or kind not in RUN_KINDS or not data or not data.get("ids") or not data.get("t0"):
        return None
    now = int(t or datetime.now(TZ).timestamp() * 1000)
    lst = prog.setdefault("attempts", [])
    old = next((a for a in lst if a.get("k") == kind and int(a.get("t0") or 0) == int(data["t0"])), None)
    rec = {"k": kind, "t0": int(data["t0"]), "t": now, "ids": list(data["ids"]),
           "answers": {k: v for k, v in (data.get("answers") or {}).items()},
           "done": bool(done or (old or {}).get("done"))}
    if old and old.get("note"):
        rec["note"] = old["note"]
    lst[:] = [a for a in lst if a is not old] + [rec]
    del lst[:-ATTEMPTS_MAX]
    return rec


def attempts_list(prog, kinds=None):
    """Attempts newest first (optionally only some kinds)."""
    rows = [a for a in (prog.get("attempts") or []) if not kinds or a.get("k") in kinds]
    return sorted(rows, key=lambda a: (int(a.get("t") or 0), int(a.get("t0") or 0)), reverse=True)


def attempt_score(catalog, a):
    """(answered, correct, total) for an attempt."""
    if a.get("k") == "tabla":
        from . import study_tables
        return study_tables.attempt_score(catalog, a)
    ids = a.get("ids") or []
    ans = a.get("answers") or {}
    answered = sum(1 for q in ids if ans.get(q))
    ok = sum(1 for q in ids if ans.get(q) and grade_answer(q_by_id(catalog, q), ans.get(q))[0])
    return answered, ok, len(ids)


WRONG_LOG_MAX = 800
WRONG_MODES = ("exam", "quiz", "tf", "err", "esc", "tutor", "math", "mexam")


def _norm_wrong_log(raw):
    """Wrong-answer history: one entry per wrong answer, written the moment it is answered.
    Only ids and letters (question text/explanation come from the catalog). Newest last, capped."""
    out, seen = [], set()
    if not isinstance(raw, list):
        return out
    for e in raw[-(WRONG_LOG_MAX * 2):]:
        if not isinstance(e, dict) or not isinstance(e.get("q"), str) or not e.get("q"):
            continue
        mode = str(e.get("m") or "")
        if mode not in WRONG_MODES:
            continue
        r = {"q": e["q"][:80], "p": str(e.get("p") or "")[:2], "c": str(e.get("c") or "")[:2], "m": mode,
             "d": _ymd(e.get("d")) or today(), "t": _int(e.get("t"), 0, 10**15, 0), "r": _int(e.get("r"), 0, 10**15, 0)}
        k = wrong_key(r)
        if k in seen:
            continue
        seen.add(k)
        if "p" not in e:
            r.pop("p")            # older record without the chosen letter: the review shows only the correct answer
        out.append(r)
    out.sort(key=lambda r: (r["t"], r["q"]))
    return out[-WRONG_LOG_MAX:]


def wrong_key(e):
    # one entry per question per attempt (r = attempt start); outside an attempt (tutor) one per answer time
    return (e.get("m"), int(e.get("r") or 0) or int(e.get("t") or 0), e.get("q"))


def log_wrong(prog, q, pick, correct, mode, run_t=0):
    """Append a wrong answer to the history right away (called on every wrong answer, not at the end)."""
    if not q or mode not in WRONG_MODES:
        return None
    now = int(datetime.now(TZ).timestamp() * 1000)
    e = {"q": q["id"][:80], "p": str(pick or "")[:2], "c": str(correct or "")[:2], "m": mode, "d": today(),
         "t": now, "r": int(run_t or 0)}
    log = prog.setdefault("wrong_log", [])
    k = wrong_key(e)
    log[:] = [x for x in log if wrong_key(x) != k] + [e]
    del log[:-WRONG_LOG_MAX]
    return e


def wrong_attempts(prog):
    """History grouped by attempt, newest attempt first: [(mode, run_t, [entries])]."""
    groups = {}
    for e in prog.get("wrong_log") or []:
        key = (e.get("m"), int(e.get("r") or 0) if e.get("m") != "tutor" else 0, e.get("d") if e.get("m") == "tutor" else "")
        groups.setdefault(key, []).append(e)
    rows = [(k[0], k[1], v) for k, v in groups.items()]
    rows.sort(key=lambda g: (max(int(x.get("t") or 0) for x in g[2]), g[1]), reverse=True)
    return rows


RUN_KINDS = ("exam", "quiz", "tf", "err", "esc", "math", "mexam", "tabla")
ANSWER_MAX = {"tabla": 16}      # letters (A-D) keep 2 chars; the income tables store the typed number (e.g. "-4,000")


def _ans_max(kind):
    return ANSWER_MAX.get(kind, 2)


def _norm_runs(raw):
    """In-progress mock exam / quiz / true-false / missed-items / scenario attempts (ids and letters only), so a
    reconnect, a reload or another device can offer 'Continue'. A finished or abandoned attempt is a tombstone
    {t, gone} so the newest write wins when two copies merge."""
    out = {}
    if not isinstance(raw, dict):
        return out
    for kind in RUN_KINDS:
        rec = raw.get(kind)
        if not isinstance(rec, dict):
            continue
        t = _int(rec.get("t"), 0, 10**15, 0)
        if rec.get("gone"):
            out[kind] = {"t": t, "gone": True}
            continue
        ids = [x[:80] for x in (rec.get("ids") if isinstance(rec.get("ids"), list) else []) if isinstance(x, str)][:300]
        if not ids:
            continue
        ans = rec.get("answers") if isinstance(rec.get("answers"), dict) else {}
        r = {"t": t, "ids": ids, "i": _int(rec.get("i"), 0, len(ids), 0),
             "answers": {k[:80]: str(v or "")[:_ans_max(kind)] for k, v in list(ans.items())[:300] if isinstance(k, str)}}
        if rec.get("left") is not None:
            r["left"] = _int(rec.get("left"), 0, 86400, 0)
        if rec.get("t0"):
            r["t0"] = _int(rec.get("t0"), 0, 10**15, 0)
        if isinstance(rec.get("rec"), list):      # answers already counted in progress / Mis errores
            r["rec"] = [x[:80] for x in rec["rec"] if isinstance(x, str) and x in r["answers"]][:300]
        pend = rec.get("pending")
        if isinstance(pend, dict) and pend.get("correct") is not None:
            r["pending"] = {"i": _int(pend.get("i"), 0, 300, 0), "ok": bool(pend.get("ok")),
                            "correct": str(pend.get("correct") or "")[:2]}
        out[kind] = r
    return out


def _review_order(rec):
    """Order same-day reviews as well as legacy records that only stored a day."""
    rec = rec or {}
    return (rec.get("last") or "", int(rec.get("updated") or 0))


def merge_progress(a, b):
    """Union of two progress blobs. Per card/question the newest review wins; errors are united."""
    a = norm_progress(a) or empty_progress()
    b = norm_progress(b) or empty_progress()
    if a == empty_progress():
        return b
    if b == empty_progress():
        return a
    newer, older = (a, b) if int(a.get("t") or 0) >= int(b.get("t") or 0) else (b, a)
    out = empty_progress()
    out["t"] = max(int(a.get("t") or 0), int(b.get("t") or 0))
    out["exam_date"] = newer.get("exam_date")
    out["target"] = newer.get("target") or 75
    out["seeded"] = bool(a.get("seeded") or b.get("seeded"))
    groups = []
    for g in list(a.get("seed_groups") or []) + list(b.get("seed_groups") or []):
        if g and g not in groups:
            groups.append(g)
    out["seed_groups"] = groups[:40]
    # streak: later calendar day wins; same day keeps the higher count
    sa, sb = a.get("streak_last") or "", b.get("streak_last") or ""
    if sa > sb:
        out["streak_last"], out["streak"] = a.get("streak_last"), a.get("streak") or 0
    elif sb > sa:
        out["streak_last"], out["streak"] = b.get("streak_last"), b.get("streak") or 0
    else:
        out["streak_last"] = sa or None
        out["streak"] = max(int(a.get("streak") or 0), int(b.get("streak") or 0))
    out["best_streak"] = max(int(a.get("best_streak") or 0), int(b.get("best_streak") or 0), out["streak"])
    out["days"] = sorted(set((a.get("days") or []) + (b.get("days") or [])))[-120:]
    for lid in set(a.get("lessons", {})) | set(b.get("lessons", {})):
        x, y = (a.get("lessons") or {}).get(lid) or {}, (b.get("lessons") or {}).get(lid) or {}
        out["lessons"][lid] = {
            "manual": bool(x.get("manual") or y.get("manual")),
            "quiz_best": max(int(x.get("quiz_best") or 0), int(y.get("quiz_best") or 0)),
            "tf_best": max(int(x.get("tf_best") or 0), int(y.get("tf_best") or 0)),
            "seen": max(int(x.get("seen") or 0), int(y.get("seen") or 0)),
        }
    for cid in set(a.get("cards", {})) | set(b.get("cards", {})):
        x, y = (a.get("cards") or {}).get(cid), (b.get("cards") or {}).get(cid)
        if not x:
            out["cards"][cid] = y
        elif not y:
            out["cards"][cid] = x
        else:
            out["cards"][cid] = x if _review_order(x) >= _review_order(y) else y
    for qid in set(a.get("qs", {})) | set(b.get("qs", {})):
        x, y = (a.get("qs") or {}).get(qid), (b.get("qs") or {}).get(qid)
        if not x:
            out["qs"][qid] = y
        elif not y:
            out["qs"][qid] = x
        else:
            latest = x if _review_order(x) >= _review_order(y) else y
            out["qs"][qid] = {
                "updated": latest.get("updated") or 0,
                "n": max(int(x.get("n") or 0), int(y.get("n") or 0)),
                "w": max(int(x.get("w") or 0), int(y.get("w") or 0)),
                "ok": max(int(x.get("ok") or 0), int(y.get("ok") or 0)),
                "last": x.get("last") if (x.get("last") or "") >= (y.get("last") or "") else y.get("last"),
                "last_ok": latest.get("last_ok"),
            }
    for qid in set(a.get("errors", {})) | set(b.get("errors", {})):
        x, y = (a.get("errors") or {}).get(qid), (b.get("errors") or {}).get(qid)
        if not x:
            out["errors"][qid] = y
        elif not y:
            out["errors"][qid] = x
        else:
            latest = x if _review_order(x) >= _review_order(y) else y
            out["errors"][qid] = {
                "updated": latest.get("updated") or 0,
                "n": max(int(x.get("n") or 0), int(y.get("n") or 0)),
                "ok_streak": int(latest.get("ok_streak") or 0),
                "pick": (latest.get("pick") or "")[:4],
                "src": x.get("src") or y.get("src") or "app",
                "last": x.get("last") if (x.get("last") or "") >= (y.get("last") or "") else y.get("last"),
            }
    ra, rb = a.get("runs") or {}, b.get("runs") or {}
    for kind in set(ra) | set(rb):
        x, y = ra.get(kind), rb.get(kind)
        out["runs"][kind] = x if not y else y if not x else (x if int(x.get("t") or 0) >= int(y.get("t") or 0) else y)
    out["wrong_log"] = _norm_wrong_log(list(a.get("wrong_log") or []) + list(b.get("wrong_log") or []))
    out["attempts"] = _norm_attempts(list(a.get("attempts") or []) + list(b.get("attempts") or []))
    for qid in set(a["errors_cleared"]) | set(b["errors_cleared"]):
        t = max(a["errors_cleared"].get(qid, 0), b["errors_cleared"].get(qid, 0))
        out["errors_cleared"][qid] = t
        err = out["errors"].get(qid)
        if err and int(err.get("updated") or 0) <= t:
            out["errors"].pop(qid)
    return out


def class_quizzes(catalog, lesson=None):
    """Class (Adelante) quiz records with the picks per attempt; optional lesson filter. Rows whose question is gone are dropped."""
    qids = {q["id"] for q in (catalog or {}).get("questions") or []}
    out = []
    for z in (catalog or {}).get("class_quizzes") or []:
        if lesson and z.get("lesson") != lesson:
            continue
        items = [r for r in z.get("items") or [] if r.get("q") in qids]
        if items:
            out.append(dict(z, items=items))
    return out


def ensure_seeded(prog, catalog):
    """Offer class-log missed items. A later catalog may add a new seed group
    without putting back items already cleared from an earlier group."""
    if not catalog:
        return False
    qmap = {q["id"]: q for q in catalog.get("questions") or []}
    groups_done = set(prog.get("seed_groups") or [])
    if prog.get("seeded"):
        groups_done.add("initial")
    changed = False
    pending = []
    for qid in catalog.get("seed_errors") or []:
        group = (qmap.get(qid) or {}).get("seed_group") or "initial"
        if group in groups_done:
            continue
        pending.append((qid, group))
    new_groups = {g for _qid, g in pending}
    for qid, _group in pending:
        if qid not in prog["errors"]:
            q = qmap.get(qid) or {}
            prog["errors"][qid] = {"n": max(1, int(q.get("seed_n") or 1)), "ok_streak": 0,
                                   "pick": str(q.get("seed_pick") or "")[:4], "src": "log", "last": None}
            changed = True
    if new_groups:
        groups_done |= new_groups
        changed = True
    if groups_done != set(prog.get("seed_groups") or []):
        prog["seed_groups"] = sorted(groups_done)
        changed = True
    if not prog.get("seeded"):
        prog["seeded"] = True
        changed = True
    return changed


def note_activity(prog, day=None):
    """Mark a study action today and update the daily streak (America/New_York)."""
    day = day or today()
    if day not in prog["days"]:
        prog["days"].append(day)
        prog["days"] = sorted(set(prog["days"]))[-120:]
    last = prog.get("streak_last")
    if last == day:
        return False
    if last:
        try:
            gap = (date.fromisoformat(day) - date.fromisoformat(last)).days
        except Exception:
            gap = 99
        prog["streak"] = (prog.get("streak") or 0) + 1 if gap == 1 else 1
    else:
        prog["streak"] = 1
    prog["streak_last"] = day
    prog["best_streak"] = max(int(prog.get("best_streak") or 0), int(prog["streak"]))
    return True


def current_streak(prog):
    """A missed calendar day ends the displayed streak even before the next review."""
    last = _ymd((prog or {}).get("streak_last"))
    if last and 0 <= (date.fromisoformat(today()) - date.fromisoformat(last)).days <= 1:
        return int(prog.get("streak") or 0)
    return 0


def lesson_map(catalog):
    return {x["id"]: x for x in (catalog or {}).get("lessons") or []}


def questions_for(catalog, lesson=None, kind=None, topic=None):
    out = []
    for q in (catalog or {}).get("questions") or []:
        if lesson and q.get("lesson") != lesson:
            continue
        if kind and q.get("kind") != kind:
            continue
        if topic and q.get("topic") != topic:
            continue
        out.append(q)
    return out


MATH_LESSON = "mate"


def math_topics(catalog):
    """[(letter, title)] of the Matemáticas lesson (A-H), [] when the catalog has none."""
    les = lesson_map(catalog).get(MATH_LESSON) or {}
    return [(t["letter"], t["title"]) for t in les.get("math_topics") or []]


def math_questions(catalog, topic=None):
    return questions_for(catalog, MATH_LESSON, "mc", topic)


def math_exam(catalog, prog, n=24, seed=None):
    """Math exam: n multiple-choice problems drawn evenly from topics A-H (a bigger pool than n), unseen ones first,
    then shuffled so the order is random. A fresh seed per attempt gives a different exam each time."""
    topics = [t for t, _ in math_topics(catalog)]
    pools = {t: math_questions(catalog, t) for t in topics}
    pools = {t: v for t, v in pools.items() if v}
    if not pools:
        return []
    rng = random.Random(seed if seed is not None else random.random())
    qs = (prog or {}).get("qs") or {}
    eids = set((prog or {}).get("errors") or {})
    order = list(pools)
    rng.shuffle(order)
    for t in order:
        v = pools[t]
        rng.shuffle(v)
        # missed ones first, then the least practiced ones
        v.sort(key=lambda q: (0 if q["id"] in eids else 1, int((qs.get(q["id"]) or {}).get("n") or 0)))
    picked, i = [], 0
    n = min(int(n), sum(len(v) for v in pools.values()))
    while len(picked) < n:
        t = order[i % len(order)]
        if pools[t]:
            picked.append(pools[t].pop(0))
        i += 1
    rng.shuffle(picked)
    return picked


def scenarios(catalog):
    return list((catalog or {}).get("scenarios") or [])


def scenario_by_id(catalog, sid):
    if not sid:
        return None
    for s in scenarios(catalog):
        if s.get("id") == sid:
            return s
    return None


def questions_for_scenario(catalog, sid):
    out = [q for q in ((catalog or {}).get("questions") or []) if q.get("scenario") == sid]
    out.sort(key=lambda q: int(q.get("order") or 0))
    return out


def terms_for(catalog, lesson=None):
    out = []
    for t in (catalog or {}).get("terms") or []:
        if lesson and t.get("lesson") != lesson:
            continue
        out.append(t)
    return out


def q_by_id(catalog, qid):
    for q in (catalog or {}).get("questions") or []:
        if q.get("id") == qid:
            return q
    return None


def term_by_id(catalog, tid):
    for t in (catalog or {}).get("terms") or []:
        if t.get("id") == tid:
            return t
    return None


def review_card(card, quality, day=None):
    """Simple spaced repetition. quality: 0 again, 1 hard, 2 good, 3 easy."""
    day = day or today()
    card = dict(card or {})
    ef = _float(card.get("ef"), 1.3, 3.0, 2.5)
    iv = _int(card.get("iv"), 0, 3650, 0)
    n = _int(card.get("n"), 0, 10000, 0)
    lapses = _int(card.get("l"), 0, 10000, 0)
    q = _int(quality, 0, 3, 0)
    if q == 0:
        ef = max(1.3, ef - 0.2)
        iv = 0
        lapses += 1
        due = day  # due again today
    elif q == 1:
        ef = max(1.3, ef - 0.15)
        iv = 1 if iv <= 0 else max(1, round(iv * 1.2))
        due = (date.fromisoformat(day) + timedelta(days=iv)).isoformat()
    else:
        if q == 3:
            ef = min(3.0, ef + 0.15)
        if n == 0:
            iv = 1 if q == 2 else 2
        elif n == 1:
            iv = 3 if q == 2 else 4
        else:
            iv = max(1, round(iv * ef * (1.3 if q == 3 else 1.0)))
        due = (date.fromisoformat(day) + timedelta(days=iv)).isoformat()
    n += 1
    return {"ef": round(ef, 3), "iv": int(iv), "n": n, "l": lapses, "due": due, "last": day,
            "updated": max(int(datetime.now(TZ).timestamp() * 1000), int(card.get("updated") or 0) + 1)}


def due_cards(catalog, prog, lesson=None, limit=20):
    day = today()
    terms = terms_for(catalog, lesson)
    cards = prog.get("cards") or {}
    unseen, due, later = [], [], []
    for t in terms:
        rec = cards.get(t["id"])
        if not rec:
            unseen.append(t)
        elif (rec.get("due") or day) <= day:
            due.append(t)
        else:
            later.append(t)
    # unseen first, then due (more lapses first), then upcoming if needed
    due.sort(key=lambda t: -int((cards.get(t["id"]) or {}).get("l") or 0))
    queue = unseen + due
    if len(queue) < limit:
        later.sort(key=lambda t: (cards.get(t["id"]) or {}).get("due") or "9999")
        queue += later
    return queue[:limit]


def grade_answer(q, pick):
    """pick is 'A'/'B'/... or 'V'/'F'. Returns (ok, correct_letter)."""
    if not q:
        return False, ""
    correct = str(q.get("answer") or "").strip().upper()[:1]
    got = str(pick or "").strip().upper()[:1]
    if q.get("kind") == "tf":
        # UI may send 0/1 or V/F or A/B
        trans = {"0": "V", "1": "F", "A": "V", "B": "F", "V": "V", "F": "F", "T": "V"}
        got = trans.get(got, got)
        correct = trans.get(correct, correct)
    return got == correct and bool(correct), correct


def record_answer(prog, q, pick, ok):
    """Update per-question stats and the missed-item list."""
    if not q:
        return
    qid = q["id"]
    updated = max(int(datetime.now(TZ).timestamp() * 1000),
                  int(((prog.get("qs") or {}).get(qid) or {}).get("updated") or 0) + 1,
                  int((prog.get("errors_cleared") or {}).get(qid) or 0) + 1)
    rec = prog.setdefault("qs", {}).setdefault(qid, {"n": 0, "w": 0, "ok": 0, "last": None, "last_ok": False})
    rec["n"] = int(rec.get("n") or 0) + 1
    rec["last"] = today()
    rec["updated"] = updated
    rec["last_ok"] = bool(ok)
    if ok:
        rec["ok"] = int(rec.get("ok") or 0) + 1
        err = (prog.get("errors") or {}).get(qid)
        if err:
            err["ok_streak"] = int(err.get("ok_streak") or 0) + 1
            err["last"] = today()
            err["updated"] = updated
            if err["ok_streak"] >= 2:
                prog["errors"].pop(qid, None)
                prog.setdefault("errors_cleared", {})[qid] = updated
    else:
        rec["w"] = int(rec.get("w") or 0) + 1
        err = prog.setdefault("errors", {}).setdefault(qid, {"n": 0, "ok_streak": 0, "pick": "", "src": "app", "last": None})
        err["n"] = int(err.get("n") or 0) + 1
        err["ok_streak"] = 0
        err["pick"] = str(pick or "")[:4]
        err["last"] = today()
        err["updated"] = updated
        prog.setdefault("errors_cleared", {}).pop(qid, None)
        if not err.get("src"):
            err["src"] = "app"
    lid = q.get("lesson")
    if lid:
        ls = prog.setdefault("lessons", {}).setdefault(lid, {"manual": False, "quiz_best": 0, "tf_best": 0, "seen": 0})
        ls["seen"] = int(ls.get("seen") or 0) + 1


def record_quiz_score(prog, lesson, kind, pct):
    if not lesson:
        return
    ls = prog.setdefault("lessons", {}).setdefault(lesson, {"manual": False, "quiz_best": 0, "tf_best": 0, "seen": 0})
    key = "tf_best" if kind == "tf" else "quiz_best"
    ls[key] = max(int(ls.get(key) or 0), int(pct))


def mark_manual(prog, lesson):
    ls = prog.setdefault("lessons", {}).setdefault(lesson, {"manual": False, "quiz_best": 0, "tf_best": 0, "seen": 0})
    ls["manual"] = True


def pick_questions(catalog, prog, *, lesson=None, kind="mc", n=10, prefer_errors=True, seed=None, topic=None):
    pool = questions_for(catalog, lesson, kind, topic)
    if not pool:
        return []
    errs = []
    rest = []
    eids = set((prog or {}).get("errors") or {})
    for q in pool:
        (errs if (prefer_errors and q["id"] in eids) else rest).append(q)
    rng = random.Random(seed if seed is not None else (today() + str(n) + (lesson or "") + (kind or "any") + (topic or "")))
    rng.shuffle(errs)
    # mix lessons when lesson is None
    if lesson is None:
        buckets = {}
        for q in rest:
            buckets.setdefault(q.get("lesson") or "x", []).append(q)
        for v in buckets.values():
            rng.shuffle(v)
        mixed = []
        while any(buckets.values()):
            for k in list(buckets):
                if buckets[k]:
                    mixed.append(buckets[k].pop())
        rest = mixed
    else:
        rng.shuffle(rest)
    # unseen / previously missed first among the rest
    qs = (prog or {}).get("qs") or {}
    rest.sort(key=lambda q: (int((qs.get(q["id"]) or {}).get("n") or 0), -int((qs.get(q["id"]) or {}).get("w") or 0)))
    picked, seen = [], set()
    for q in errs + rest:
        if q["id"] in seen:
            continue
        picked.append(q)
        seen.add(q["id"])
        if len(picked) >= n:
            break
    return picked


def official_exam(catalog, prog, seed=None):
    """110 mixed multiple-choice items, PSI-style count (not official PSI items)."""
    n = min(EXAM_Q, len(questions_for(catalog, kind="mc")))
    return pick_questions(catalog, prog, kind="mc", n=n, prefer_errors=True, seed=seed)


def adelante_mock_exam(catalog):
    """Adelante Mock Test in exact original order (verbatim from Bella's exam screenshots)."""
    meta = (catalog or {}).get("mock_adelante") or {}
    out = []
    for qid in meta.get("ids") or []:
        q = q_by_id(catalog, qid)
        if q:
            out.append(q)
    return out


def score_pct(ok, total):
    if not total:
        return 0
    return int(round(100.0 * ok / total))


def meets_score(ok, total, target):
    """Compare the actual score, never a rounded display percentage."""
    return bool(total > 0 and 100 * ok >= target * total)


def days_until(exam_date):
    if not exam_date:
        return None
    try:
        return (date.fromisoformat(exam_date) - date.fromisoformat(today())).days
    except Exception:
        return None


def lesson_progress(catalog, prog, lid):
    terms = terms_for(catalog, lid)
    qs_mc = questions_for(catalog, lid, "mc")
    qs_tf = questions_for(catalog, lid, "tf")
    cards = prog.get("cards") or {}
    known = 0
    for t in terms:
        rec = cards.get(t["id"])
        if rec and int(rec.get("n") or 0) >= 2 and int(rec.get("iv") or 0) >= 3:
            known += 1
    rec = (prog.get("lessons") or {}).get(lid) or {}
    qids = {q["id"] for q in qs_mc + qs_tf}
    practiced = sum(1 for qid in qids if (prog.get("qs") or {}).get(qid, {}).get("n"))
    total_q = len(qids)
    pct = 0
    if rec.get("manual"):
        pct += 20
    if terms:
        pct += int(40 * known / len(terms))
    elif rec.get("manual"):
        pct += 10
    if total_q:
        pct += int(20 * practiced / total_q)
        best = max(int(rec.get("quiz_best") or 0), int(rec.get("tf_best") or 0))
        pct += int(20 * best / 100)
    else:
        pct += 10 if rec.get("manual") else 0
    return {
        "pct": min(100, pct),
        "terms": len(terms),
        "known": known,
        "q_total": total_q,
        "q_done": practiced,
        "quiz_best": int(rec.get("quiz_best") or 0),
        "tf_best": int(rec.get("tf_best") or 0),
        "manual": bool(rec.get("manual")),
        "mc": len(qs_mc),
        "tf": len(qs_tf),
    }


def overall_progress(catalog, prog):
    lessons = [x for x in (catalog or {}).get("lessons") or [] if x["id"] != "repaso"]
    if not lessons:
        lessons = (catalog or {}).get("lessons") or []
    rows = [lesson_progress(catalog, prog, x["id"]) for x in lessons]
    if not rows:
        return 0
    return int(round(sum(r["pct"] for r in rows) / len(rows)))


def counts(catalog):
    cat = catalog or {}
    qs = cat.get("questions") or []
    return {
        "lessons": len(cat.get("lessons") or []),
        "terms": len(cat.get("terms") or []),
        "questions": len(qs),
        "mc": sum(1 for q in qs if q.get("kind") == "mc"),
        "tf": sum(1 for q in qs if q.get("kind") == "tf"),
    }
