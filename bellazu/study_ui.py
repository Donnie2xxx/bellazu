"""Streamlit UI for the BellaZu study section (Spanish-first, phone-friendly).

No listing or RentCast calls. Progress is mutated in the dict the app already
stores with saved homes, then on_change() writes it (browser + encrypted copy).
"""
from __future__ import annotations

import html as H
import time
from datetime import datetime

import streamlit as st

from . import study, study_tables

TTS_CSS = """
.bz-ttsbar {display:flex; gap:8px; flex-wrap:wrap; margin:8px 0 12px}
.bz-ttsbar button {min-height:2.8rem; padding:0 1.15rem; border-radius:999px; border:1px solid #fff;
  background:transparent; color:#fff; text-transform:uppercase; letter-spacing:.06em; font-size:.8rem; cursor:pointer}
.bz-ttsbar button:hover {background:#fff; color:#141414}
"""
TTS_JS = """
export default function({ data, parentElement }) {
  const parts = (data && data.parts) || [];
  const lang = (data && data.lang) || "es-US";
  let box = parentElement.__box;
  if (!box) {
    box = document.createElement("div");
    box.className = "bz-ttsbar";
    box.innerHTML = '<button type="button" data-a="play"></button><button type="button" data-a="stop"></button>';
    parentElement.appendChild(box);
    parentElement.__box = box;
  }
  const play = box.querySelector('[data-a=play]');
  const stop = box.querySelector('[data-a=stop]');
  play.textContent = (data && data.play) || "Listen";
  stop.textContent = (data && data.stop) || "Stop";
  parentElement.__parts = parts;
  parentElement.__lang = lang;
  play.onclick = () => {
    try { window.speechSynthesis.cancel(); } catch (e) {}
    const list = parentElement.__parts || [];
    const rec = (i) => {
      if (i >= list.length) return;
      const u = new SpeechSynthesisUtterance(list[i]);
      u.lang = parentElement.__lang || "es-US";
      u.rate = 0.95;
      u.onend = () => rec(i + 1);
      try { window.speechSynthesis.speak(u); } catch (e) {}
    };
    rec(0);
  };
  stop.onclick = () => { try { window.speechSynthesis.cancel(); } catch (e) {} };
}
"""
_TTS = st.components.v2.component("bz_study_tts", css=TTS_CSS, js=TTS_JS)

SECTIONS = [
    ("plan", "Plan", "Plan"),
    ("manual", "Manual", "Manual"),
    ("math", "Math", "Matemáticas"),
    ("cards", "Cards", "Tarjetas"),
    ("quiz", "Quiz", "Cuestionario"),
    ("tf", "True/False", "Verdadero/Falso"),
    ("escenario", "Scenario", "Escenario"),
    ("exam", "Mock exam", "Simulacro"),
    ("tutor", "Tutor mode", "Modo tutor"),
    ("errors", "Missed items", "Mis errores"),
    ("results", "My results", "Mis resultados"),
    ("podcast", "Podcast", "Podcast"),
]


def _es():
    return st.session_state.get("lang", "EN") == "ES"


def T(en, es):
    return es if _es() else en


def esc(s):
    return H.escape(s or "").replace("$", "&#36;")


def hwrite(s):
    st.markdown(s.replace("$", "&#36;"), unsafe_allow_html=True)


def _css():
    hwrite("""<style>
.bz-st-bar{height:8px;background:#2E2E2E;border-radius:99px;overflow:hidden;margin:.3rem 0 .85rem}
.bz-st-bar i{display:block;height:100%;background:#F4A7BB;border-radius:99px}
.bz-st-box{border:1px solid #F4A7BB;border-radius:16px;padding:12px 14px;margin:10px 0;color:#fff;line-height:1.45;font-size:.95rem}
.bz-st-box .k{color:#F4A7BB;text-transform:uppercase;letter-spacing:.08em;font-size:.72rem;margin-bottom:6px}
.bz-st-gk{border:1px dashed #A9A9A9;border-radius:12px;padding:8px 12px;color:#CFCFCF;font-size:.9rem;margin:8px 0}
.bz-st-card{border:1px solid #3A3A3A;border-radius:24px;padding:32px 18px;text-align:center;min-height:190px;
  display:flex;flex-direction:column;justify-content:center;margin:12px 0;background:#1B1B1B}
.bz-st-card .t{font-size:1.45rem;font-weight:600;line-height:1.25;color:#fff}
.bz-st-card .en{color:#F4A7BB;margin-top:10px;font-size:1rem}
.bz-st-card .def{color:#EEEEEE;font-size:1.05rem;line-height:1.45;text-align:left}
.bz-st-ok{color:#8FE3B5;font-weight:600}
.bz-st-no{color:#FF9DB5;font-weight:600}
.bz-st-meta{color:#A9A9A9;font-size:.88rem;line-height:1.45;margin:0 0 12px}
.bz-st-stem{font-size:1.08rem;line-height:1.45;margin:8px 0 14px;color:#fff}
.bz-st-row{border-top:1px solid #2E2E2E;padding:10px 0}
.bz-st-sc{border:1px solid #F4A7BB;border-radius:16px;padding:12px 10px;margin:8px 0;overflow-x:auto}
.bz-st-sc .k{color:#F4A7BB;text-transform:uppercase;letter-spacing:.08em;font-size:.72rem;margin-bottom:6px}
.bz-st-sc .n{color:#CFCFCF;font-size:.88rem;line-height:1.4;margin:0 0 8px}
.bz-st-sc table{width:100%;border-collapse:collapse;font-size:.88rem;color:#fff}
.bz-st-sc th,.bz-st-sc td{padding:5px 6px;border-bottom:1px solid #2E2E2E;text-align:left;vertical-align:top}
.bz-st-sc th:last-child,.bz-st-sc td:last-child{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
</style>""")


def _title(lesson):
    if not lesson:
        return T("All lessons", "Todas las clases")
    return lesson["title_es"] if _es() else lesson["title_en"]


def _bar(pct):
    p = max(0, min(100, int(pct)))
    hwrite(f"<div class='bz-st-bar' aria-label='{p}%'><i style='width:{p}%'></i></div>")


def _lessons(cat, include_all=True, with_terms=False):
    rows = list(cat.get("lessons") or [])
    if with_terms:
        have = {t["lesson"] for t in cat.get("terms") or []}
        # keep lessons even without terms if include_all path is for quizzes
    opts = []
    if include_all:
        opts.append(("all", T("All lessons", "Todas las clases")))
    for x in rows:
        opts.append((x["id"], _title(x)))
    return opts


def _pick_lesson(cat, key, include_all=True, with_terms=False):
    opts = _lessons(cat, include_all=include_all, with_terms=with_terms)
    if with_terms:
        have = {t["lesson"] for t in cat.get("terms") or []}
        keep = [("all", T("All lessons", "Todas las clases"))] if include_all else []
        keep += [(i, n) for i, n in opts if i == "all" or i in have]
        if len(keep) > (1 if include_all else 0):
            opts = keep
    ids = [o[0] for o in opts]
    labels = {o[0]: o[1] for o in opts}
    cur = st.session_state.get(key)
    if cur not in ids:
        st.session_state[key] = ids[0] if ids else "all"
    pick = st.selectbox(T("Lesson", "Clase"), ids, key=key, format_func=lambda i: labels.get(i, i))
    return None if pick == "all" else pick


def _render_blocks(blocks):
    for b in blocks or []:
        kind = b.get("t")
        if kind == "h":
            st.markdown(f"**{b.get('x') or ''}**")
        elif kind == "p":
            st.markdown((b.get("x") or "").replace("$", "\\$"))
        elif kind == "ul":
            st.markdown("\n".join(f"- {(x or '').replace('$', '\\$')}" for x in b.get("xs") or []))
        elif kind == "clave":
            badge = T(" · general knowledge", " · conocimiento general") if b.get("gk") else ""
            hwrite(f"<div class='bz-st-box'><div class='k'>{esc(T('To memorize', 'Para memorizar'))}{esc(badge)}</div>{esc(b.get('x'))}</div>")
        elif kind == "gk":
            hwrite(f"<div class='bz-st-gk'>{esc(T('General knowledge:', 'Conocimiento general:'))} {esc(b.get('x'))}</div>")
        elif kind == "truco":
            hwrite(f"<div class='bz-st-box'><div class='k'>{esc(T('Memory tip', 'Truco para recordar'))}</div>{esc(b.get('x'))}</div>")
        elif kind == "table":
            heads = b.get("heads") or []
            rows = b.get("rows") or []
            width = max([len(heads)] + [len(r) for r in rows] + [0])
            if not width:
                continue
            def pad(row):
                row = list(row) + [""] * (width - len(row))
                return "|" + "|".join((c or "").replace("|", "/") for c in row) + "|"
            lines = []
            if heads:
                lines.append(pad(heads))
                lines.append("|" + "|".join("---" for _ in range(width)) + "|")
            for r in rows:
                lines.append(pad(r))
            if lines:
                st.markdown("\n".join(lines).replace("$", "\\$"))


def _choices(q):
    if q.get("kind") == "tf":
        return [("V", T("True", "Verdadero")), ("F", T("False", "Falso"))]
    letters = "ABCD"
    return [(letters[i], c) for i, c in enumerate(q.get("choices") or [])]


def _stem(q):
    badge = f" <span class='bz-st-gk' style='display:inline;border:none;padding:0'>({esc(T('general knowledge', 'conocimiento general'))})</span>" if q.get("gk") else ""
    hwrite(f"<div class='bz-st-stem'>{esc(q.get('stem'))}{badge}</div>")


_MISSING = object()   # the chosen answer is not known (old saved records): show only the correct one


def _opt_text(letter, opts):
    """'A' + options -> 'A) text' (just the letter if the option text is unknown)."""
    letter = str(letter or "").strip()
    text = str(opts.get(letter, "") or "").strip()
    return f"{letter}) {text}" if text else letter


def _answer_lines(q, pick, correct, opts=None):
    """Wrong-answer correction, as HTML: ❌ Tu respuesta: A) ... / ✅ Respuesta correcta: D) ...
    pick=_MISSING (unknown) leaves out the 'your answer' line; pick '' means the question was left unanswered."""
    opts = dict(_choices(q)) if opts is None else opts
    parts = []
    if pick is not _MISSING:
        mine = _opt_text(pick, opts) if pick else T("(no answer)", "(sin responder)")
        parts.append(f"<p class='bz-st-no'>{esc('❌ ' + T('Your answer: ', 'Tu respuesta: ') + mine)}</p>")
    parts.append(f"<p class='bz-st-ok'>{esc('✅ ' + T('Correct answer: ', 'Respuesta correcta: ') + _opt_text(correct, opts))}</p>")
    return "".join(parts)


def _explain_body(text):
    if text:
        hwrite(f"<p class='bz-st-meta' style='margin:6px 0 2px'><b>{esc(T('Explanation:', 'Explicación:'))}</b></p>")
        st.markdown(str(text).replace("$", "\\$"))


def _explain(q, ok, correct, pick=_MISSING):
    if ok:
        hwrite(f"<p class='bz-st-ok'>{esc(T('Correct', 'Correcto'))}</p>")
        if q.get("explain"):
            st.markdown((q.get("explain") or "").replace("$", "\\$"))
        return
    hwrite(_answer_lines(q, pick, correct))
    _explain_body(q.get("explain"))


# ------------------------------------------------------------------ sections
def _scenario_table(sc):
    if not sc:
        return
    note = sc.get("note_es") if _es() else sc.get("note_en")
    rows = sc.get("rows") or []
    parts = ["<div class='bz-st-sc'>"]
    if note:
        parts.append(f"<p class='n'>{esc(note)}</p>")
    parts.append(f"<table><thead><tr><th>{esc(T('Item', 'Dato'))}</th><th>{esc(T('Amount', 'Monto'))}</th></tr></thead><tbody>")
    for row in rows:
        label = row[0] if row else ""
        val = row[1] if len(row) > 1 else ""
        parts.append(f"<tr><td>{esc(label)}</td><td>{esc(val)}</td></tr>")
    parts.append("</tbody></table></div>")
    hwrite("".join(parts))


def _show_scenario(cat, q, expanded=True):
    sc = study.scenario_by_id(cat, (q or {}).get("scenario"))
    if not sc:
        return
    title = sc.get("title_es") if _es() else sc.get("title_en")
    label = T("Scenario data (tap to hide or show)", "Datos del escenario (toque para ocultar o ver)")
    with st.expander(f"{label} — {title}", expanded=expanded):
        _scenario_table(sc)


def _plan(cat, prog, on_change):

    streak = study.current_streak(prog)
    best = int(prog.get("best_streak") or 0)
    if streak:
        hwrite(f"<p class='bz-st-fire'>🔥 {esc(T(f'{streak} day streak' if streak != 1 else '1 day streak', f'{streak} días seguidos' if streak != 1 else '1 día seguido'))}"
               f"{' · ' + esc(T(f'best {best}', f'mejor {best}')) if best else ''}</p>")
    else:
        hwrite(f"<p class='bz-st-meta'>{esc(T('Study a little today to start a streak.', 'Estudie un poco hoy para empezar una racha.'))}</p>")

    overall = study.overall_progress(cat, prog)
    hwrite(f"<div class='bz-st-meta'>{esc(T('Overall progress', 'Progreso general'))} · {overall}%</div>")
    _bar(overall)

    ex = cat.get("exam_style") or {}
    hwrite("<div class='bz-st-meta'>" + esc(T(
        f"Official NJ salesperson exam (PSI bulletin, updated 1 Feb 2026): {ex.get('questions', 110)} multiple-choice questions, "
        f"{ex.get('minutes', 240)} minutes, passing score {ex.get('pass_pct', 70)}% ({ex.get('pass_count', 77)} correct).",
        f"Examen oficial de vendedor de NJ (boletín de PSI, actualizado el 1 feb 2026): {ex.get('questions', 110)} preguntas de selección múltiple, "
        f"{ex.get('minutes', 240)} minutos, se aprueba con {ex.get('pass_pct', 70)}% ({ex.get('pass_count', 77)} correctas)."
    )) + "</div>")

    col1, col2 = st.columns(2)
    with col1:
        if "st_exam_date" not in st.session_state:
            default = None
            try:
                if prog.get("exam_date"):
                    default = __import__("datetime").date.fromisoformat(prog["exam_date"])
            except Exception:
                default = None
            st.session_state.st_exam_date = default
        picked = st.date_input(T("Exam date", "Fecha del examen"), key="st_exam_date", format="MM/DD/YYYY")
        new = picked.isoformat() if picked else None
        if new != prog.get("exam_date"):
            prog["exam_date"] = new
            on_change()
        left = study.days_until(prog.get("exam_date"))
        if left is None:
            st.caption(T("Pick a date to see a countdown.", "Elija una fecha para ver la cuenta regresiva."))
        elif left > 1:
            st.caption(T(f"{left} days left.", f"Faltan {left} días."))
        elif left == 1:
            st.caption(T("Tomorrow.", "Mañana."))
        elif left == 0:
            st.caption(T("That's today.", "Es hoy."))
        else:
            st.caption(T(f"{abs(left)} days ago.", f"Fue hace {abs(left)} días."))
    with col2:
        if "st_target" not in st.session_state:
            st.session_state.st_target = int(prog.get("target") or 75)
        tg = st.slider(T("Target score (%)", "Meta de puntaje (%)"), 60, 100, step=5, key="st_target")
        if tg != prog.get("target"):
            prog["target"] = int(tg)
            on_change()
        st.caption(T(f"The official passing score is {ex.get('pass_pct', 70)}%.", f"El puntaje oficial para aprobar es {ex.get('pass_pct', 70)}%."))

    st.markdown(f"**{T('Progress by lesson', 'Progreso por clase')}**")
    for les in cat.get("lessons") or []:
        info = study.lesson_progress(cat, prog, les["id"])
        bits = [f"{info['pct']}%"]
        if info["terms"]:
            bits.append(T(f"{info['known']}/{info['terms']} cards", f"{info['known']}/{info['terms']} tarjetas"))
        if info["mc"]:
            bits.append(T(f"{info['mc']} quiz", f"{info['mc']} cuestionario"))
        if info["tf"]:
            bits.append(T(f"{info['tf']} T/F", f"{info['tf']} V/F"))
        if not info["mc"] and not info["tf"]:
            bits.append(T("no quiz yet", "aún sin cuestionario"))
        if info["manual"]:
            bits.append(T("manual read", "manual leído"))
        hwrite(f"<div class='bz-st-row'><b>{esc(_title(les))}</b> · {esc(' · '.join(bits))}</div>")
        _bar(info["pct"])

    errs = len(prog.get("errors") or {})
    if errs:
        st.info(T(f"{errs} missed item(s) will show up more often.", f"{errs} error(es) volverán a salir con más frecuencia."))

    st.caption(T("Start with the manual, review your cards, then test yourself. Missed items help you choose what to practice next.",
                 "Empiece con el manual, repase las tarjetas y luego póngase a prueba. Sus errores le ayudan a elegir qué practicar después."))


def _manual(cat, prog, on_change):
    lid = _pick_lesson(cat, "st_man_l", include_all=False)
    les = study.lesson_map(cat).get(lid)
    if not les:
        return
    hwrite(f"<p class='bz-st-meta'>{esc(les.get('subtitle') or '')}"
           + (f" · {esc(T('Units', 'Unidades'))} {esc(les.get('units'))}" if les.get("units") else "") + "</p>")
    if les.get("claves"):
        hwrite(f"<div class='bz-st-box'><div class='k'>{esc(T('To memorize', 'Para memorizar'))}</div>"
               + "".join(f"<p>{esc(c)}</p>" for c in les["claves"]) + "</div>")
    for note in les.get("gk_notes") or []:
        hwrite(f"<div class='bz-st-gk'>{esc(T('General knowledge:', 'Conocimiento general:'))} {esc(note)}</div>")
    for sec in les.get("sections") or []:
        with st.expander(sec.get("h") or T("Section", "Apartado"), expanded=False):
            _render_blocks(sec.get("blocks"))
    if st.button(T("Mark this lesson as read", "Marcar esta clase como leída"), key="stb_man_read", type="primary", width="stretch"):
        study.mark_manual(prog, lid)
        study.note_activity(prog)
        on_change()
        st.success(T("Saved.", "Guardado."))


def _cards(cat, prog, on_change):
    lid = _pick_lesson(cat, "st_card_l", include_all=True, with_terms=True)
    terms = study.terms_for(cat, lid)
    if not terms:
        st.info(T("This lesson has no glossary cards yet.", "Esta clase aún no tiene tarjetas de glosario."))
        return
    st.session_state.setdefault("st_card_lang", "es")
    side = st.segmented_control(T("Show term in", "Mostrar el término en"), ["es", "en"], key="st_card_lang",
                                format_func=lambda k: "Español" if k == "es" else "English")
    ss = st.session_state
    queue = ss.get("st_card_q")
    q_les = ss.get("st_card_les")
    if not queue or q_les != (lid or "all"):
        ss.st_card_q = [t["id"] for t in study.due_cards(cat, prog, lid, limit=30)]
        ss.st_card_les = lid or "all"
        ss.st_card_i = 0
        ss.st_card_flip = False
    queue = ss.st_card_q
    i = int(ss.get("st_card_i") or 0)
    if i >= len(queue):
        st.success(T("That set is done. Start another round when ready.", "Terminó esta ronda. Puede empezar otra cuando quiera."))
        if st.button(T("Another round", "Otra ronda"), key="stb_card_more"):
            ss.st_card_q = [t["id"] for t in study.due_cards(cat, prog, lid, limit=30)]
            ss.st_card_i = 0
            ss.st_card_flip = False
            st.rerun()
        return
    term = study.term_by_id(cat, queue[i])
    if not term:
        ss.st_card_i = i + 1
        st.rerun()
        return
    st.caption(T(f"Card {i+1} of {len(queue)}", f"Tarjeta {i+1} de {len(queue)}"))
    front = term.get("es") if side != "en" else (term.get("en") or term.get("es"))
    other = term.get("en") if side != "en" else term.get("es")
    if not ss.get("st_card_flip"):
        extra = f"<div class='en'>{esc(other)}</div>" if other and other != front else ""
        hwrite(f"<div class='bz-st-card'><div class='t'>{esc(front)}</div>{extra}</div>")
        if st.button(T("Show definition", "Ver definición"), key="stb_card_show", type="primary", width="stretch"):
            ss.st_card_flip = True
            st.rerun()
    else:
        gk = ""
        if term.get("gk") or term.get("gk_note"):
            gk = f"<div class='en'>{esc(T('General knowledge', 'Conocimiento general'))}"
            if term.get("gk_note"):
                gk += f": {esc(term['gk_note'])}"
            gk += "</div>"
        hwrite(f"<div class='bz-st-card'><div class='t'>{esc(front)}</div>"
               f"<div class='en'>{esc(other)}</div><div class='def'>{esc(term.get('def'))}</div>{gk}</div>")
        cols = st.columns(4)
        labels = [
            (0, T("Again", "Otra vez")),
            (1, T("Hard", "Difícil")),
            (2, T("Good", "Bien")),
            (3, T("Easy", "Fácil")),
        ]
        clicked = None
        for col, (qval, lab) in zip(cols, labels):
            if col.button(lab, key=f"stb_card_q{qval}", width="stretch"):
                clicked = qval
        if clicked is not None:
            rec = (prog.get("cards") or {}).get(term["id"])
            prog.setdefault("cards", {})[term["id"]] = study.review_card(rec, clicked)
            study.note_activity(prog)
            on_change()
            if clicked == 0:
                queue.append(term["id"])
            ss.st_card_i = i + 1
            ss.st_card_flip = False
            st.rerun()


# ---- in-progress attempts: saved with the study progress (encrypted online copy + this browser) ----
def _run_put(prog, on_change, rk, data, left=None):
    if prog is None or not data or not data.get("ids"):
        return
    rec = {"t": study_now(), "ids": list(data["ids"]), "i": int(data.get("i") or 0),
           "answers": dict(data.get("answers") or {})}
    if left is not None:
        rec["left"] = max(0, int(left))
    if data.get("t0"):
        rec["t0"] = int(data["t0"])
    if data.get("rec"):
        rec["rec"] = list(data["rec"])
    pend = data.get("pending")
    if pend:
        rec["pending"] = {"i": int(pend.get("i") or 0), "ok": bool(pend.get("ok")), "correct": str(pend.get("correct") or "")}
    prog.setdefault("runs", {})[rk] = rec
    if not data.get("t0"):
        data["t0"] = rec["t"]
    rec["t0"] = int(data["t0"])
    study.attempt_put(prog, rk, data, t=rec["t"])          # «Mis resultados»: kept even after a new attempt replaces it
    on_change()


def _answer_now(prog, data, q, pick, ok, correct, mode, count=False):
    """Save one answer right away. A wrong answer always goes to the wrong-answer history (Mis respuestas malas).
    count=True (mock exam) also counts it in per-question stats + Mis errores now instead of at the end; quizzes keep
    counting at the end so «Salir sin guardar» still leaves their stats untouched."""
    if not ok:
        study.log_wrong(prog, q, pick, correct, mode, data.get("t0") or 0)
    if not count:
        return
    rec = data.setdefault("rec", [])
    if q["id"] in rec:
        return
    study.record_answer(prog, q, pick, ok)
    study.note_activity(prog)
    rec.append(q["id"])


def _run_drop(prog, on_change, rk):
    runs = prog.setdefault("runs", {})
    if rk in runs and not (runs[rk] or {}).get("gone"):
        runs[rk] = {"t": study_now(), "gone": True}
        on_change()


def study_now():
    return int(time.time() * 1000)


def _run_saved(prog, rk):
    rec = (prog.get("runs") or {}).get(rk)
    if not rec or rec.get("gone") or not rec.get("ids"):
        return None
    return rec


RUN_LABELS = {  # rk: (EN noun, ES noun, ES with article)
    "exam": ("mock exam", "simulacro", "un simulacro"),
    "quiz": ("quiz", "cuestionario", "un cuestionario"),
    "tf": ("true/false round", "verdadero/falso", "un verdadero/falso"),
    "err": ("missed-items practice", "práctica de errores", "una práctica de errores"),
    "esc": ("scenario practice", "escenario", "un escenario"),
    "math": ("math practice", "práctica de matemáticas", "una práctica de matemáticas"),
    "mexam": ("math exam", "examen de matemáticas", "un examen de matemáticas"),
    "tabla": ("income-table practice", "práctica de tablas de ingresos", "una práctica de tablas de ingresos"),
}


def _run_resume_card(prog, on_change, rk):
    """Offer 'Continue' / 'Start new' for an attempt saved by an earlier session. Returns True when a choice needs a rerun."""
    rec = _run_saved(prog, rk)
    if not rec:
        return False
    en, es_n, es_a = RUN_LABELS[rk]
    m = len(rec["ids"])
    n = min(int(rec.get("i") or 0) + 1, m)
    done_n = sum(1 for q in rec["ids"] if (rec.get("answers") or {}).get(q))
    st.info(T(f"You have an unfinished {en}: {done_n} of {m} answered. Your answers so far are saved.",
              f"Tienes {es_a} sin terminar: {done_n} de {m} contestadas. Tus respuestas hasta ahora están guardadas."))
    c1, c2 = st.columns(2)
    lbl = T(f"Continue {en} ({done_n} of {m} answered)", f"Continuar {es_n} ({done_n} de {m} contestadas)")
    if rk not in ("mexam", "tabla"):
        lbl = T(f"Continue {en} (question {n} of {m})", f"Continuar {es_n} (pregunta {n} de {m})")
    if c1.button(lbl, key=f"stb_{rk}_resume", type="primary", width="stretch"):
        _run_load(rk, rec)
        return True
    st.caption(T("Starting a new one does not erase this one: it stays in «My results» with every answer.",
                 "Empezar otro no borra este: se queda en «Mis resultados» con todas tus respuestas."))
    if c2.button(T("Start new", "Empezar nuevo"), key=f"stb_{rk}_fresh", width="stretch"):
        _run_drop(prog, on_change, rk)
        return True
    return False


def _run_load(rk, rec):
    """Put a saved attempt back on screen (resume card and «Mis resultados» → Continuar)."""
    ss = st.session_state
    data = {"ids": list(rec["ids"]), "i": int(rec.get("i") or 0), "answers": dict(rec.get("answers") or {}),
            "done": False, "n": len(rec["ids"])}
    if rec.get("pending"):
        data["pending"] = dict(rec["pending"])
    data["t0"] = int(rec.get("t0") or 0)
    data["rec"] = list(rec.get("rec") or [])
    ss["st_" + rk] = data
    if rk == "exam":
        ss.st_exam_end = time.time() + int(rec.get("left") if rec.get("left") is not None else 3600)   # the clock paused while away
        ss.st_exam_over = False
    if rk == "tabla":
        _tb_drop_widgets()                          # the typed numbers come back from the saved attempt
    if rk == "mexam":
        for k in [k for k in ss if str(k).startswith("stm_ex_")]:
            ss.pop(k, None)
        if rec.get("left") is not None:             # optional timer, paused while away
            ss.st_mexam_end = time.time() + int(rec["left"])
            ss.st_mexam_over = False
        else:
            ss.pop("st_mexam_end", None)
            ss.pop("st_mexam_over", None)


def _start_set(ss, key, ids, prog=None, on_change=None):
    ss[key] = {"ids": ids, "i": 0, "answers": {}, "done": False, "t0": study_now(), "rec": []}
    if prog is not None:
        _run_put(prog, on_change, key[3:], ss[key])


def _run_set(cat, prog, on_change, *, key, kind, title, allow_leave=False):
    ss = st.session_state
    data = ss.get(key)
    rk = key[3:]
    if not data or not data.get("ids"):
        if _run_resume_card(prog, on_change, rk):
            st.rerun()
        return
    ids = data["ids"]
    if data.get("done"):
        ok = sum(1 for qid, pick in data["answers"].items()
                 if study.grade_answer(study.q_by_id(cat, qid), pick)[0])
        total = len(ids)
        pct = study.score_pct(ok, total)
        st.success(T(f"Score: {ok} of {total} ({pct}%)", f"Puntaje: {ok} de {total} ({pct}%)"))
        target = int(prog.get("target") or 75)
        if study.meets_score(ok, total, target):
            st.caption(T(f"That meets the {target}% target.", f"Alcanzó la meta del {target}%."))
        else:
            st.caption(T(f"Target is {target}%. Try the missed items next.", f"La meta es {target}%. Luego practique lo que falló."))
        first = study.q_by_id(cat, ids[0]) if ids else None
        _show_scenario(cat, first, expanded=False)
        for n, qid in enumerate(ids, 1):
            q = study.q_by_id(cat, qid)
            if not q:
                continue
            pick = data["answers"].get(qid, _MISSING)
            good, correct = study.grade_answer(q, None if pick is _MISSING else pick)
            st.markdown(f"**{n}. {q.get('stem')}**")
            _explain(q, good, correct, pick)
            st.divider()
        if st.button(T("Practice again", "Practicar de nuevo"), key=f"b{key}_again"):
            ss.pop(key, None)
            st.rerun()
        return
    i = int(data.get("i") or 0)
    if i >= len(ids):
        # finalize
        lesson_ids = set()
        done_ids = set(data.get("rec") or [])
        for qid, pick in data["answers"].items():
            q = study.q_by_id(cat, qid)
            ok, _ = study.grade_answer(q, pick)
            if qid not in done_ids:            # answers from before per-answer saving
                study.record_answer(prog, q, pick, ok)
            if q:
                lesson_ids.add(q.get("lesson"))
        ok = sum(1 for qid, pick in data["answers"].items()
                 if study.grade_answer(study.q_by_id(cat, qid), pick)[0])
        pct = study.score_pct(ok, len(ids))
        if len(lesson_ids) == 1:
            study.record_quiz_score(prog, next(iter(lesson_ids)), kind, pct)
        study.note_activity(prog)
        data["done"] = True
        study.attempt_put(prog, rk, data, done=True)
        on_change()
        _run_drop(prog, on_change, rk)
        st.rerun()
        return
    q = study.q_by_id(cat, ids[i])
    st.caption(f"{title} · {i+1}/{len(ids)}")
    if not q:
        data["i"] = i + 1
        st.rerun()
        return
    _show_scenario(cat, q, expanded=True)
    _stem(q)
    pending = data.get("pending")
    if pending and pending.get("i") == i:
        ok, correct = pending["ok"], pending["correct"]
        _explain(q, ok, correct, (data.get("answers") or {}).get(q["id"], _MISSING))
        if st.button(T("Next", "Siguiente"), key=f"b{key}_next", type="primary", width="stretch"):
            data["pending"] = None
            data["i"] = i + 1
            _run_put(prog, on_change, rk, data)
            st.rerun()
        if allow_leave and st.button(T("Leave without saving", "Salir sin guardar"), key=f"b{key}_leave_feedback"):
            ss.pop(key, None)
            _run_drop(prog, on_change, rk)
            st.rerun()
        return
    for letter, text in _choices(q):
        if st.button(f"{letter}) {text}", key=f"b{key}_{i}_{letter}", width="stretch"):
            ok, correct = study.grade_answer(q, letter)
            data.setdefault("answers", {})[q["id"]] = letter
            data["pending"] = {"i": i, "ok": ok, "correct": correct}
            _answer_now(prog, data, q, letter, ok, correct, rk)
            _run_put(prog, on_change, rk, data)
            st.rerun()
    if allow_leave and not (data.get("pending") and data.get("pending").get("i") == i):
        st.caption(T("Leave now and this attempt is not counted in your progress (wrong answers stay in «Wrong-answer history»).",
                     "Si sale ahora, este intento no cuenta en su progreso (las respuestas malas se quedan en «Mis respuestas malas»)."))
        if st.button(T("Leave without saving", "Salir sin guardar"), key=f"b{key}_leave"):
            ss.pop(key, None)
            _run_drop(prog, on_change, rk)
            st.rerun()


def _quiz(cat, prog, on_change):
    lid = _pick_lesson(cat, "st_quiz_l", include_all=True)
    st.session_state.setdefault("st_quiz_n", 10)
    n = st.selectbox(T("How many questions", "Cuántas preguntas"), [5, 10, 15, 20], key="st_quiz_n")
    pool = study.questions_for(cat, lid, "mc")
    if not pool:
        st.info(T("No multiple-choice questions for this lesson yet.", "Aún no hay preguntas de selección múltiple para esta clase."))
        return
    if st.button(T("Start quiz", "Empezar cuestionario"), key="stb_quiz_go", type="primary", width="stretch"):
        picked = study.pick_questions(cat, prog, lesson=lid, kind="mc", n=min(int(n), len(pool)))
        _start_set(st.session_state, "st_quiz", [q["id"] for q in picked], prog, on_change)
        st.rerun()
    _run_set(cat, prog, on_change, key="st_quiz", kind="mc", title=T("Quiz", "Cuestionario"), allow_leave=True)


def _tf(cat, prog, on_change):
    lid = _pick_lesson(cat, "st_tf_l", include_all=True)
    st.session_state.setdefault("st_tf_n", 10)
    n = st.selectbox(T("How many statements", "Cuántas afirmaciones"), [5, 10, 15, 20], key="st_tf_n")
    pool = study.questions_for(cat, lid, "tf")
    if not pool:
        st.info(T("No true/false statements for this lesson yet.", "Aún no hay afirmaciones verdadero/falso para esta clase."))
        return
    if st.button(T("Start true/false", "Empezar verdadero/falso"), key="stb_tf_go", type="primary", width="stretch"):
        picked = study.pick_questions(cat, prog, lesson=lid, kind="tf", n=min(int(n), len(pool)))
        _start_set(st.session_state, "st_tf", [q["id"] for q in picked], prog, on_change)
        st.rerun()
    _run_set(cat, prog, on_change, key="st_tf", kind="tf", title=T("True/False", "Verdadero/Falso"), allow_leave=True)


@st.fragment(run_every=1)
def _exam_clock():
    end = st.session_state.get("st_exam_end")
    if not end or st.session_state.get("st_exam_over"):
        return
    left = int(end - time.time())
    if left <= 0:
        st.session_state.st_exam_over = True
        st.warning(T("Time is up. Your answers are being scored.", "Se acabó el tiempo. Se están calificando las respuestas."))
        st.rerun()
        return
    m, s = divmod(max(left, 0), 60)
    h, m = divmod(m, 60)
    label = f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
    st.caption(T(f"Time left: {label}", f"Tiempo restante: {label}"))


def _exam_left():
    end = st.session_state.get("st_exam_end")
    return max(0, int(end - time.time())) if end else None


def _exam(cat, prog, on_change):
    ss = st.session_state
    ex = cat.get("exam_style") or {}
    ad_meta = cat.get("mock_adelante") or {}
    ad_qs = study.adelante_mock_exam(cat)
    has_ad = bool(ad_qs)
    official_n = min(int(ex.get("questions") or 110), len(study.questions_for(cat, kind="mc")))
    modes = (["adelante", "official", "custom"] if has_ad else ["official", "custom"])
    if ss.get("st_exam_mode") not in modes:
        ss["st_exam_mode"] = modes[0]
    mode = st.segmented_control(
        T("Type", "Tipo"),
        modes,
        key="st_exam_mode",
        format_func=lambda k: (
            T("Adelante Mock Test", "Mock Test Adelante") if k == "adelante"
            else T("Mixed NJ style", "Mixto estilo NJ") if k == "official"
            else T("Custom", "Personalizado")
        ),
    )
    if mode not in modes:
        mode = modes[0]
    n = official_n
    minutes = int(ex.get("minutes") or 240)
    lid = None
    if mode == "adelante":
        n = len(ad_qs)
        minutes = int(ad_meta.get("minutes") or 180)
        st.caption(T(
            ad_meta.get("note_en") or f"{n} questions in exact exam order, {minutes} minutes, explanations after you finish.",
            ad_meta.get("note_es") or f"{n} preguntas en el orden exacto del examen, {minutes} minutos, con explicación al terminar.",
        ))
    elif mode == "custom":
        lid = _pick_lesson(cat, "st_exam_l", include_all=True)
        opts_n = sorted({10, 25, 50, 75, official_n})
        st.session_state.setdefault("st_exam_n", 25 if 25 in opts_n else opts_n[0])
        st.session_state.setdefault("st_exam_min", 30)
        n = st.select_slider(T("Questions", "Preguntas"), options=opts_n, key="st_exam_n")
        minutes = st.select_slider(T("Minutes", "Minutos"), options=[10, 20, 30, 45, 90, 150, 240], key="st_exam_min")
    else:
        st.caption(T(
            f"{official_n} mixed multiple-choice questions, {minutes} minutes, explanations after you finish. "
            f"Passing score on the real exam is {ex.get('pass_pct', 70)}% ({ex.get('pass_count', 77)} correct). These are practice items from class notes, not PSI's official bank.",
            f"{official_n} preguntas mixtas de selección múltiple, {minutes} minutos, con explicación de cada una al terminar. "
            f"En el examen real se aprueba con {ex.get('pass_pct', 70)}% ({ex.get('pass_count', 77)} correctas). Estas son preguntas de práctica de sus notas, no el banco oficial de PSI."
        ))
    data = ss.get("st_exam")
    if not data or data.get("done"):
        if data and data.get("done"):
            ok = sum(1 for qid, pick in data["answers"].items()
                     if study.grade_answer(study.q_by_id(cat, qid), pick)[0])
            total = len(data["ids"])
            pct = study.score_pct(ok, total)
            target = int(prog.get("target") or 75)
            official_pass = int(ex.get("pass_pct") or 70)
            st.success(T(f"Score: {ok} of {total} ({pct}%)", f"Puntaje: {ok} de {total} ({pct}%)"))
            flags = []
            flags.append(T(f"Target {target}%: {'met' if study.meets_score(ok, total, target) else 'not met'}",
                           f"Meta {target}%: {'alcanzada' if study.meets_score(ok, total, target) else 'no alcanzada'}"))
            flags.append(T(f"Official {official_pass}% line: {'would pass' if study.meets_score(ok, total, official_pass) else 'would not pass'}",
                           f"Línea oficial del {official_pass}%: {'aprobaría' if study.meets_score(ok, total, official_pass) else 'no aprobaría'}"))
            st.caption(" · ".join(flags))
            st.markdown(f"**{T('Every question, with an explanation', 'Cada pregunta, con su explicación')}**")
            for n_, qid in enumerate(data["ids"], 1):
                q = study.q_by_id(cat, qid)
                if not q:
                    continue
                pick = data["answers"].get(qid, _MISSING)
                good, correct = study.grade_answer(q, None if pick is _MISSING else pick)
                chose = (pick or "—") if pick is not _MISSING else "—"
                qnum = q.get("num")
                st.markdown(f"**#{qnum}. {q.get('stem')}**" if qnum else f"**{n_}. {q.get('stem')}**")
                if good:
                    st.caption(T(f"Your answer: {chose} · Correct: {correct}", f"Su respuesta: {chose} · Correcta: {correct}"))
                _show_scenario(cat, q, expanded=False)
                _explain(q, good, correct, pick)
                st.divider()
        if not data and _run_resume_card(prog, on_change, "exam"):
            st.rerun()
        if st.button(T("Start mock exam", "Empezar simulacro"), key="stb_exam_go", type="primary", width="stretch"):
            if mode == "adelante":
                picked = study.adelante_mock_exam(cat)
            elif mode == "official":
                picked = study.official_exam(cat, prog)
            else:
                pool = study.questions_for(cat, lid, "mc")
                picked = study.pick_questions(cat, prog, lesson=lid, kind="mc", n=min(int(n), len(pool)))
            if not picked:
                st.info(T("No multiple-choice questions for this lesson yet.", "Aún no hay preguntas de selección múltiple para esta clase."))
                return
            ss.st_exam = {"ids": [q["id"] for q in picked], "i": 0, "answers": {}, "done": False, "n": len(picked),
                          "t0": study_now(), "rec": []}
            ss.st_exam_end = time.time() + int(minutes) * 60
            ss.st_exam_over = False
            _run_put(prog, on_change, "exam", ss.st_exam, left=int(minutes) * 60)
            st.rerun()
        return

    if ss.get("st_exam_over") and not data.get("done"):
        # time expired: score whatever was answered (unanswered count as wrong)
        for qid in data["ids"]:
            data["answers"].setdefault(qid, "")
        _finish_exam(cat, prog, on_change, data)
        st.rerun()
        return

    _exam_clock()
    i = int(data.get("i") or 0)
    ids = data["ids"]
    if i >= len(ids):
        _finish_exam(cat, prog, on_change, data)
        st.rerun()
        return
    q = study.q_by_id(cat, ids[i])
    qnum = q.get("num") if q else None
    if qnum:
        st.caption(T(f"Question {i+1} of {len(ids)} · Exam #{qnum}", f"Pregunta {i+1} de {len(ids)} · #{qnum} del examen"))
    else:
        st.caption(T(f"Question {i+1} of {len(ids)}", f"Pregunta {i+1} de {len(ids)}"))
    if not q:
        data["i"] = i + 1
        st.rerun()
        return
    if data.get("rec"):
        st.caption(T("Each answer is saved as you go. Your wrong answers so far are in «Missed items» → «Wrong-answer history».",
                     "Cada respuesta se guarda al momento. Tus respuestas malas hasta ahora están en «Mis errores» → «Mis respuestas malas»."))
    _show_scenario(cat, q, expanded=True)
    _stem(q)
    for letter, text in _choices(q):
        if st.button(f"{letter}) {text}", key=f"stb_ex_{i}_{letter}", width="stretch"):
            data.setdefault("answers", {})[q["id"]] = letter
            ok, correct = study.grade_answer(q, letter)
            _answer_now(prog, data, q, letter, ok, correct, "exam", count=True)
            data["i"] = i + 1
            _run_put(prog, on_change, "exam", data, left=_exam_left())
            st.rerun()
    if st.button(T("Skip", "Saltar"), key=f"stb_ex_skip_{i}", type="tertiary"):
        data.setdefault("answers", {})[q["id"]] = ""
        data["i"] = i + 1
        _run_put(prog, on_change, "exam", data, left=_exam_left())
        st.rerun()
    if st.button(T("Quit this mock exam", "Abandonar este simulacro"), key="stb_exam_leave", type="tertiary"):
        for key in ("st_exam", "st_exam_end", "st_exam_over"):
            ss.pop(key, None)
        _run_drop(prog, on_change, "exam")
        st.rerun()


def _finish_exam(cat, prog, on_change, data):
    done_ids = set(data.get("rec") or [])
    for qid, pick in data["answers"].items():
        if qid in done_ids:                     # already counted when it was answered
            continue
        q = study.q_by_id(cat, qid)
        ok, correct = study.grade_answer(q, pick)
        study.record_answer(prog, q, pick, ok)
        if q and not ok:                        # skipped / unanswered (or answered before per-answer saving)
            study.log_wrong(prog, q, pick, correct, "exam", data.get("t0") or 0)
    study.note_activity(prog)
    data["done"] = True
    study.attempt_put(prog, "exam", data, done=True)
    on_change()
    st.session_state.st_exam_over = True
    _run_drop(prog, on_change, "exam")


def _tutor(cat, prog, on_change):
    ss = st.session_state
    lid = _pick_lesson(cat, "st_tu_l", include_all=True)
    pool = study.questions_for(cat, lid, "mc") or study.questions_for(cat, lid, None)
    if not pool:
        st.info(T("No questions for this lesson yet.", "Aún no hay preguntas para esta clase."))
        return
    st.caption(T(
        "Hints come first. The full explanation waits until after an answer.",
        "Primero las pistas. La explicación completa espera a que conteste."
    ))
    state = ss.get("st_tutor")
    if not state:
        if st.button(T("Next prompt", "Siguiente consigna"), key="stb_tu_new", type="primary", width="stretch"):
            picked = study.pick_questions(cat, prog, lesson=lid, kind=None, n=1)
            if picked:
                ss.st_tutor = {"id": picked[0]["id"], "hints": 0, "pick": None}
            st.rerun()
        return
    q = study.q_by_id(cat, state["id"])
    if not q:
        ss.pop("st_tutor", None)
        st.rerun()
        return
    _show_scenario(cat, q, expanded=True)
    _stem(q)
    hints = q.get("hints") or []
    shown = int(state.get("hints") or 0)
    for i, h in enumerate(hints[:shown]):
        st.info(T(f"Hint {i+1}: ", f"Pista {i+1}: ") + h)
    if shown < len(hints) and state.get("pick") is None:
        if st.button(T("Give me a hint", "Dame una pista"), key="stb_tu_hint", width="stretch"):
            state["hints"] = shown + 1
            st.rerun()
    if state.get("pick") is None:
        st.caption(T("When ready, choose an answer:", "Cuando esté lista, elija una respuesta:"))
        for letter, text in _choices(q):
            if st.button(f"{letter}) {text}", key=f"stb_tu_{letter}", width="stretch"):
                ok, correct = study.grade_answer(q, letter)
                study.record_answer(prog, q, letter, ok)
                if not ok:
                    study.log_wrong(prog, q, letter, correct, "tutor")
                study.note_activity(prog)
                on_change()
                state["pick"] = letter
                state["ok"] = ok
                state["correct"] = correct
                st.rerun()
    else:
        _explain(q, state.get("ok"), state.get("correct"), state["pick"] if state.get("pick") is not None else _MISSING)
        if st.button(T("Another question", "Otra pregunta"), key="stb_tu_next", type="primary", width="stretch"):
            picked = study.pick_questions(cat, prog, lesson=lid, kind=None, n=1)
            ss.st_tutor = {"id": picked[0]["id"], "hints": 0, "pick": None} if picked else None
            st.rerun()


MODE_LABELS = {  # mode: (EN, ES)
    "exam": ("Mock exam", "Simulacro"), "quiz": ("Quiz", "Cuestionario"), "tf": ("True/False", "Verdadero/Falso"),
    "err": ("Missed-items practice", "Práctica de errores"), "esc": ("Scenario", "Escenario"), "tutor": ("Tutor", "Modo tutor"),
    "math": ("Math practice", "Práctica de matemáticas"), "mexam": ("Math exam", "Examen de matemáticas"),
}


def _fmt_when(ms):
    if not ms:
        return ""
    from datetime import datetime as _dt
    d = _dt.fromtimestamp(ms / 1000, study.TZ)
    h = d.strftime("%I:%M %p").lstrip("0")
    return f"{d.month}/{d.day}/{d.year} {h}"


def _wrong_history(cat, prog):
    groups = study.wrong_attempts(prog)
    if not groups:
        st.info(T("No wrong answers saved yet. From now on, every wrong answer (mock exam, quiz, true/false, scenario, tutor) is saved here the moment you answer it.",
                  "Todavía no hay respuestas malas guardadas. Desde ahora, cada respuesta mala (simulacro, cuestionario, verdadero/falso, escenario, tutor) se guarda aquí en el momento en que contestas."))
        return
    total = sum(len(g[2]) for g in groups)
    st.caption(T(f"{total} wrong answer(s) in {len(groups)} attempt(s), newest first. Saved with your progress (encrypted), so they stay even if you leave.",
                 f"{total} respuesta(s) mala(s) en {len(groups)} intento(s), lo más nuevo primero. Se guardan con tu progreso (cifrado), así que se quedan aunque salgas."))
    runs = prog.get("runs") or {}
    live = {k: int((v or {}).get("t0") or 0) for k, v in runs.items() if v and not v.get("gone")}
    for gi, (mode, run_t, rows) in enumerate(groups):
        en, es_ = MODE_LABELS.get(mode, (mode, mode))
        when = _fmt_when(run_t or min(int(x.get("t") or 0) for x in rows))
        going = bool(run_t) and live.get(mode) == run_t
        tag = T(" · in progress", " · sin terminar") if going else ""
        with st.expander(f"{T(en, es_)} · {when} · {len(rows)} {T('wrong', 'malas')}{tag}", expanded=(gi == 0)):
            for n, e in enumerate(rows, 1):
                q = study.q_by_id(cat, e.get("q"))
                if not q:
                    continue
                st.markdown(f"**{n}. {q.get('stem')}**".replace("$", "\\$"))
                opts = dict(_choices(q))
                mine = e["p"] if "p" in e else _MISSING     # old entries without the pick: show only the correct one
                corr = e.get("c") or study.grade_answer(q, None)[1]
                hwrite(_answer_lines(q, mine, corr, opts))
                _explain_body(q.get("explain"))
                st.caption(_fmt_when(e.get("t")))
                st.divider()


ERR_VIEWS = {"hist": ("Wrong-answer history", "Mis respuestas malas"),
             "class": ("Class quiz misses", "Malas de clase"),
             "list": ("Practice list", "Lista para practicar")}


def _ordinal(n):
    return T({1: "1st", 2: "2nd", 3: "3rd"}.get(n, f"{n}th"), {1: "1.er", 2: "2.º", 3: "3.er"}.get(n, f"{n}.º"))


def _class_quizzes(cat, prog, on_change):
    allq = study.class_quizzes(cat)
    if not allq:
        st.info(T("No class quiz misses loaded yet.", "Todavía no hay malas de quizzes de clase."))
        return
    titles = {x["id"]: _title(x) for x in cat.get("lessons") or []}
    lids = ["all"] + sorted({z["lesson"] for z in allq}, key=lambda l: [x["id"] for x in cat["lessons"]].index(l)
                            if l in titles else 99)
    pick = st.selectbox(T("Lesson", "Clase"), lids, key="st_cq_l",
                        format_func=lambda i: T("All lessons", "Todas las clases") if i == "all" else titles.get(i, i))
    quizzes = study.class_quizzes(cat, None if pick == "all" else pick)
    st.caption(T("Questions you missed on the Adelante class quizzes: your answer, the right one and why. Practice them below.",
                 "Las preguntas que fallaste en los quizzes de clase de Adelante: tu respuesta, la correcta y por qué. Practícalas abajo."))
    for zi, z in enumerate(quizzes):
        hwrite(f"<div class='bz-st-stem'>{esc(T(z.get('title_en'), z.get('title_es')))}</div>")
        tries = " · ".join(T(f"{_ordinal(t['n'])} try: {t['ok']}/{t['total']} ({t['pct']}%)",
                             f"{_ordinal(t['n'])} intento: {t['ok']}/{t['total']} ({t['pct']}%)") for t in z.get("attempts") or [])
        if not z.get("attempts"):
            pass                                  # score not known (e.g. FIN 1 screenshots): no grade box
        elif z.get("passed"):
            st.success(tries + T(" ✅ Passed", " ✅ ¡Aprobado!"))
        else:
            st.warning(tries)
        if z.get("note_es"):
            st.caption(T(z.get("note_en") or z.get("note_es"), z.get("note_es")))
        items = z["items"]
        twice = [r["num"] for r in items if (r.get("misses") or 0) >= 2]
        cap = T(f"{len(items)} missed question(s)", f"{len(items)} pregunta(s) mala(s)")
        if twice:
            cap += T(f" · missed twice: #{', #'.join(map(str, twice))}", f" · fallada 2 veces: #{', #'.join(map(str, twice))}")
        st.caption(cap)
        if st.button(T(f"Practice these {len(items)}", f"Practicar estas {len(items)}"), key=f"stb_cq_go_{zi}",
                     type="primary", width="stretch"):
            _start_set(st.session_state, "st_err", [r["q"] for r in items], prog, on_change)
            st.rerun()
        for r in items:
            q = study.q_by_id(cat, r["q"])
            letters = "ABCD"
            opts = dict(_choices(q))
            if not _es() and r.get("choices_en"):
                opts = {letters[i]: c for i, c in enumerate(r["choices_en"])}
            stem = q.get("stem") if _es() else (r.get("stem_en") or q.get("stem"))
            st.markdown(f"**{r['num']}. {stem}**".replace("$", "\\$"))
            picks = r.get("picks") or []
            n_miss = r.get("misses") or sum(1 for x in picks if x)
            if n_miss >= 2:
                hwrite(f"<p class='bz-st-no'>{esc(T(f'❗ Missed {n_miss} times (every try)', f'❗ Fallada {n_miss} veces (en todos los intentos)'))}</p>")
            elif z.get("single_try"):
                hwrite(f"<p class='bz-st-meta'>{esc(T('Missed on the class quiz', 'Fallada en el quiz de clase'))}</p>")
            else:
                hwrite(f"<p class='bz-st-meta'>{esc(T('Missed on the 1st try, right on the retake ✅', 'Fallada en el 1.er intento, bien en el 2.º ✅'))}</p>")
            mine = next((x for x in picks if x), "")
            corr = q.get("answer") or ""
            hwrite(_answer_lines(q, mine if mine else _MISSING, corr, opts))   # pick not recorded: only the correct one
            _explain_body(T(r.get("explain_en"), r.get("explain_es")))
            if r.get("warn_es"):
                st.warning(T(r.get("warn_en"), r.get("warn_es")))
            st.divider()


def _errors(cat, prog, on_change):
    st.session_state.setdefault("st_err_view", "hist")
    view = st.segmented_control(T("View", "Ver"), list(ERR_VIEWS), key="st_err_view",
                                format_func=lambda k: T(*ERR_VIEWS[k]))
    if (view or "hist") == "hist" and not st.session_state.get("st_err"):
        _wrong_history(cat, prog)
        return
    if view == "class" and not st.session_state.get("st_err"):
        _class_quizzes(cat, prog, on_change)
        return
    eids = list((prog.get("errors") or {}).keys())
    if st.session_state.get("st_err"):
        _run_set(cat, prog, on_change, key="st_err", kind="mc", title=T("Missed items", "Mis errores"), allow_leave=True)
    if not eids:
        st.success(T("Nothing in the missed list right now. Missed answers will show up here.",
                     "No hay nada en la lista de errores ahora. Lo que falle en la app aparecerá aquí."))
        return
    st.caption(T(f"{len(eids)} item(s). They also come up more often in quizzes and the mock exam.",
                 f"{len(eids)} ítem(s). También salen más seguido en los cuestionarios y el simulacro."))
    if st.button(T("Practice missed items", "Practicar lo que fallé"), key="stb_err_go", type="primary", width="stretch"):
        ids = [i for i in eids if study.q_by_id(cat, i)]
        _start_set(st.session_state, "st_err", ids, prog, on_change)
        st.rerun()
    for qid in eids:
        q = study.q_by_id(cat, qid)
        rec = (prog.get("errors") or {}).get(qid) or {}
        if not q:
            continue
        src = rec.get("src") or "app"
        src_l = T("from the class error log", "del registro de errores de clase") if src == "log" else T("missed in the app", "fallado en la app")
        st.markdown(f"**{q.get('stem')}**")
        st.caption(f"{src_l} · {T('times missed', 'veces fallado')}: {rec.get('n') or 1}")


def _podcast(cat, _prog, on_change, passcode=None):
    lid = _pick_lesson(cat, "st_pod_l", include_all=False)
    les = study.lesson_map(cat).get(lid)
    if not les:
        return
    parts = [p for p in (les.get("script_parts") or []) if p]
    mp3 = study.audio_for(passcode, lid)
    if not parts and not mp3:
        st.info(T("No spoken script for this lesson yet.", "Aún no hay guion hablado para esta clase."))
        return
    if mp3:
        st.caption(T(
            "A slower, story-style recording of this lesson. English exam terms are said in English. The script is below if you want to follow along.",
            "Una grabación más lenta de esta clase, como quien cuenta un chisme. Las palabras en inglés se dicen en inglés. El texto está debajo por si quieres seguirlo.",
        ))
        st.audio(mp3, format="audio/mp3")
    else:
        src = les.get("script_src") or ""
        if src.startswith("generated"):
            st.caption(T("A read-aloud script built from the memorization notes of this lesson. The phone's own voice reads it (no extra service).",
                         "Un guion para leer en voz alta, armado con las claves de esta clase. La voz del teléfono lo lee (sin un servicio extra)."))
        else:
            st.caption(T("The spoken script written for this lesson. The phone's own voice can read it (no extra service).",
                         "El guion hablado escrito para esta clase. La voz del teléfono puede leerlo (sin un servicio extra)."))
        if parts:
            _TTS(key="bz_study_tts", data={
                "parts": parts,
                "lang": "es-US",
                "play": T("Listen", "Escuchar"),
                "stop": T("Stop", "Parar"),
            })
    for i, part in enumerate(parts, 1):
        with st.expander(T(f"Part {i}", f"Parte {i}"), expanded=(i == 1 and len(parts) < 4)):
            st.markdown(part.replace("$", "\\$"))
    if st.button(T("Count this as today's study", "Contar esto como estudio de hoy"), key="stb_pod_act"):
        study.note_activity(_prog)
        on_change()
        st.success(T("Saved.", "Guardado."))



def _escenario(cat, prog, on_change):
    rows = study.scenarios(cat)
    if not rows:
        st.info(T("No financial scenarios yet.", "Aún no hay escenarios financieros."))
        return
    st.markdown(T(
        "On the exam, one closing case is sometimes split across several questions and the figures are not all in one place. Here the full table is visible from the start. Questions go in order: first the method and the prorations, then the seller's net and the buyer's funds. You can hide or reopen the table on every question.",
        "En el examen, un mismo caso a veces viene partido en varias preguntas y los datos no están todos juntos. Aquí ve la tabla completa desde el principio. Las preguntas van en orden: primero el método y los prorrateos, luego el neto del vendedor y los fondos del comprador. Puede ocultar o volver a abrir la tabla en cada pregunta."
    ).replace("$", r"\$"))
    data = st.session_state.get("st_esc")
    running = bool(data and data.get("ids") and not data.get("done"))
    if not running:
        labels = {s["id"]: (s["title_es"] if _es() else s["title_en"]) for s in rows}
        ids = [s["id"] for s in rows]
        if st.session_state.get("st_esc_l") not in ids:
            st.session_state.st_esc_l = ids[0]
        sid = st.selectbox(T("Scenario", "Escenario"), ids, key="st_esc_l", format_func=lambda i: labels.get(i, i))
        sc = study.scenario_by_id(cat, sid)
        if not sc:
            return
        blurb = sc.get("blurb_es") if _es() else sc.get("blurb_en")
        if blurb:
            st.caption(blurb)
        qs = study.questions_for_scenario(cat, sid)
        st.caption(T(f"{len(qs)} questions, in order.", f"{len(qs)} preguntas, en orden."))
        _scenario_table(sc)
        if qs and st.button(T("Start this scenario", "Empezar este escenario"), key="stb_esc_go", type="primary", width="stretch"):
            _start_set(st.session_state, "st_esc", [q["id"] for q in qs], prog, on_change)
            st.rerun()
    _run_set(cat, prog, on_change, key="st_esc", kind="mc",
             title=T("Scenario", "Escenario"), allow_leave=True)



# ------------------------------------------------------------------ Matemáticas (2026-12-12)
def _math_cards(blocks):
    """Split a topic's blocks into one list per formula card (each starts with its 'h' block)."""
    cards, cur = [], None
    for b in blocks or []:
        if b.get("t") == "h":
            cur = [b]
            cards.append(cur)
        elif cur is not None:
            cur.append(b)
    return cards


def _math_topic_pick(cat, key, include_all=True):
    topics = study.math_topics(cat)
    ids = (["all"] if include_all else []) + [t for t, _ in topics]
    names = dict(topics)
    names["all"] = T("All topics", "Todos los temas")
    if st.session_state.get(key) not in ids:
        st.session_state[key] = ids[0]
    pick = st.selectbox(T("Topic", "Tema"), ids, key=key,
                        format_func=lambda i: names["all"] if i == "all" else f"{i}. {names[i]}")
    return None if pick == "all" else pick


def _math_formulas(cat, les):
    st.caption(T("Each formula has its class example and a memory tip. A ⚠️ note means the class notes disagree or have a typo.",
                 "Cada fórmula trae su ejemplo de la clase y un truco para recordar. Una nota ⚠️ avisa si las notas no coinciden o traen un error."))
    letter = _math_topic_pick(cat, "st_math_t")
    secs = {(s.get("h") or "?")[0]: s for s in les.get("sections") or []}
    shown = [letter] if letter else [t for t, _ in study.math_topics(cat)]
    for L in shown:
        sec = secs.get(L)
        if not sec:
            continue
        cards = _math_cards(sec.get("blocks"))
        if letter:
            hwrite(f"<div class='bz-hello' style='font-size:1.05rem'>{esc(sec.get('h'))}</div>")
            for c in cards:
                with st.container(border=True):
                    _render_blocks(c)
        else:
            with st.expander(sec.get("h"), expanded=False):
                for c in cards:
                    with st.container(border=True):
                        _render_blocks(c)
    if les.get("claves") and not letter:
        hwrite(f"<div class='bz-st-box'><div class='k'>{esc(T('Key points to memorize', 'Puntos clave para memorizar'))}</div>"
               + "".join(f"<p>{esc(c)}</p>" for c in les["claves"]) + "</div>")
    if letter:
        st.button(T("Practice this topic", "Practicar este tema"), key="stb_math_go_practice", type="primary", width="stretch",
                  on_click=lambda: st.session_state.update(st_math_v="practice"))


def _math_practice(cat, prog, on_change):
    ss = st.session_state
    letter = _math_topic_pick(cat, "st_math_t")
    pool = study.math_questions(cat, letter)
    ss.setdefault("st_math_n", 10)
    n = st.selectbox(T("How many problems", "Cuántos problemas"), [5, 10, 15], key="st_math_n")
    st.caption(T(f"{len(pool)} problems in this topic. After each answer you see if it was right and the solution step by step. "
                 "Problems marked «(para practicar, no viene de la clase)» are made up by BellaZu with the formulas from your sheet.",
                 f"{len(pool)} problemas en este tema. Después de cada respuesta ves si estuvo bien y la solución paso a paso. "
                 "Los marcados «(para practicar, no viene de la clase)» los armó BellaZu con las fórmulas de tu hoja."))
    if not pool:
        st.info(T("No problems here yet.", "Aún no hay problemas aquí."))
        return
    if st.button(T("Start practice", "Empezar práctica"), key="stb_math_go", type="primary", width="stretch"):
        picked = study.pick_questions(cat, prog, lesson=study.MATH_LESSON, kind="mc", n=min(int(n), len(pool)),
                                      topic=letter, seed=str(time.time()))
        _start_set(ss, "st_math", [q["id"] for q in picked], prog, on_change)
        st.rerun()
    _run_set(cat, prog, on_change, key="st_math", kind="mc", title=T("Math practice", "Práctica de matemáticas"), allow_leave=True)


@st.fragment(run_every=1)
def _mexam_clock():
    end = st.session_state.get("st_mexam_end")
    if not end or st.session_state.get("st_mexam_over"):
        return
    left = int(end - time.time())
    if left <= 0:
        st.session_state.st_mexam_over = True
        st.warning(T("Time is up. Your answers are being scored.", "Se acabó el tiempo. Se están calificando las respuestas."))
        st.rerun()
        return
    m, s = divmod(max(left, 0), 60)
    st.caption(T(f"Time left: {m:02d}:{s:02d}", f"Tiempo restante: {m:02d}:{s:02d}"))


def _mexam_left():
    end = st.session_state.get("st_mexam_end")
    return max(0, int(end - time.time())) if end else None


def _finish_mexam(cat, prog, on_change, data):
    ss = st.session_state
    for qid in data["ids"]:
        q = study.q_by_id(cat, qid)
        if not q:
            continue
        pick = data["answers"].get(qid) or ""
        ok, correct = study.grade_answer(q, pick)
        study.record_answer(prog, q, pick, ok)                      # counts in the stats and in Mis errores when wrong
        if not ok:
            study.log_wrong(prog, q, pick, correct, "mexam", data.get("t0") or 0)   # and in Mis respuestas malas
    n_ok = sum(1 for qid in data["ids"] if study.grade_answer(study.q_by_id(cat, qid), data["answers"].get(qid) or "")[0])
    study.record_quiz_score(prog, study.MATH_LESSON, "mc", study.score_pct(n_ok, len(data["ids"])))
    study.note_activity(prog)
    data["done"] = True
    study.attempt_put(prog, "mexam", data, done=True)
    ss.pop("st_mexam_end", None)
    ss.pop("st_mexam_over", None)
    _run_drop(prog, on_change, "mexam")
    on_change()


def _mexam_results(cat, prog, data):
    ids = data["ids"]
    rows = []
    for qid in ids:
        q = study.q_by_id(cat, qid)
        if q:
            pick = data["answers"].get(qid) or ""
            ok, correct = study.grade_answer(q, pick)
            rows.append((q, pick, ok, correct))
    n_ok = sum(1 for r in rows if r[2])
    total = len(rows)
    pct = study.score_pct(n_ok, total)
    st.success(T(f"Score: {n_ok} of {total} ({pct}%)", f"Puntaje: {n_ok} de {total} ({pct}%)"))
    target = int(prog.get("target") or 75)
    st.caption(T(f"Target {target}%: {'met' if study.meets_score(n_ok, total, target) else 'not met'}",
                 f"Meta {target}%: {'alcanzada' if study.meets_score(n_ok, total, target) else 'no alcanzada'}"))
    names = dict(study.math_topics(cat))
    by = {}
    for q, _p, ok, _c in rows:
        a = by.setdefault(q.get("topic") or "?", [0, 0])
        a[1] += 1
        a[0] += 1 if ok else 0
    lines = [f"|{T('Topic', 'Tema')}|{T('Correct', 'Correctas')}|", "|---|---|"]
    for L in sorted(by):
        lines.append(f"|{L}. {names.get(L, '')}|{by[L][0]} / {by[L][1]}|")
    st.markdown("\n".join(lines))
    missed = [r for r in rows if not r[2]]
    if missed:
        st.caption(T(f"{len(missed)} missed: they are now in «Missed items» (practice list and wrong-answer history).",
                     f"{len(missed)} fallada(s): ya están en «Mis errores» (lista para practicar y respuestas malas)."))
    st.markdown(f"**{T('Every problem, with the step-by-step solution', 'Cada problema, con su solución paso a paso')}**")
    for n_, (q, pick, ok, correct) in enumerate(rows, 1):
        opts = dict(_choices(q))
        L = q.get("topic") or ""
        st.markdown(f"**{n_}. {'✅' if ok else '❌'} {T('Topic', 'Tema')} {L}: {names.get(L, '')}**")
        st.markdown(q.get("stem", "").replace("$", "\\$"))
        if ok:
            mine = f"{pick}) {opts.get(pick, '')}" if pick else T("(no answer)", "(sin responder)")
            st.markdown((T("Your answer: ", "Tu respuesta: ") + mine + "  \n" + T("Correct: ", "Correcta: ") + f"{correct}) {opts.get(correct, '')}").replace("$", "\\$"))
            _explain(q, ok, correct)
        else:
            hwrite(_answer_lines(q, pick, correct, opts))
            _explain_body(q.get("explain"))
        st.divider()


def _math_exam(cat, prog, on_change):
    ss = st.session_state
    data = ss.get("st_mexam")
    pool_n = len(study.math_questions(cat))
    if data and data.get("done"):
        _mexam_results(cat, prog, data)
        if st.button(T("Take another math exam", "Hacer otro examen de matemáticas"), key="stb_mexam_again", type="primary", width="stretch"):
            ss.pop("st_mexam", None)
            st.rerun()
        return
    if not data or not data.get("ids"):
        if _run_resume_card(prog, on_change, "mexam"):
            st.rerun()
        st.caption(T(
            f"Math exam: problems from all 8 topics (A–H), multiple choice A–D, drawn at random from a bank of {pool_n} and shuffled. "
            "Answer all of them, then press Submit. You see your score, your answer vs. the correct one and the step-by-step solution. "
            "The ones you miss go to «Missed items». The timer is optional.",
            f"Examen de matemáticas: problemas de los 8 temas (A–H), selección múltiple A–D, sacados al azar de un banco de {pool_n} y en orden mezclado. "
            "Contesta todos y luego pulsa Entregar. Verás tu puntaje, tu respuesta contra la correcta y la solución paso a paso. "
            "Los que falles van a «Mis errores». El reloj es opcional."))
        ss.setdefault("st_mexam_n", 24)
        n = st.select_slider(T("Problems", "Problemas"), options=[8, 16, 24], key="st_mexam_n")
        timed = st.toggle(T("Use a timer (optional)", "Usar reloj (opcional)"), key="st_mexam_timed")
        minutes = 0
        if timed:
            ss.setdefault("st_mexam_min", 30)
            minutes = st.select_slider(T("Minutes", "Minutos"), options=[15, 20, 30, 45, 60], key="st_mexam_min")
        if st.button(T("Start math exam", "Empezar examen de matemáticas"), key="stb_mexam_go", type="primary", width="stretch"):
            picked = study.math_exam(cat, prog, int(n))
            if not picked:
                st.info(T("No math problems yet.", "Aún no hay problemas de matemáticas."))
                return
            ss.st_mexam = {"ids": [q["id"] for q in picked], "i": 0, "answers": {}, "done": False, "n": len(picked),
                           "t0": study_now(), "rec": []}
            if timed:
                ss.st_mexam_end = time.time() + int(minutes) * 60
                ss.st_mexam_over = False
            else:
                ss.pop("st_mexam_end", None)
                ss.pop("st_mexam_over", None)
            _run_put(prog, on_change, "mexam", ss.st_mexam, left=(int(minutes) * 60 if timed else None))
            st.rerun()
        return

    if ss.get("st_mexam_over") and not data.get("done"):
        _finish_mexam(cat, prog, on_change, data)
        st.rerun()
        return
    ids = data["ids"]
    if ss.get("st_mexam_end"):
        _mexam_clock()
    done_n = sum(1 for qid in ids if data["answers"].get(qid))
    st.caption(T(f"{len(ids)} problems · answered {done_n} of {len(ids)}. Each answer is saved as you go.",
                 f"{len(ids)} problemas · contestados {done_n} de {len(ids)}. Cada respuesta se guarda al momento."))
    changed = False
    for n_, qid in enumerate(ids, 1):
        q = study.q_by_id(cat, qid)
        if not q:
            continue
        key = f"stm_ex_{data.get('t0') or 0}_{n_}"
        if key not in ss and data["answers"].get(qid):
            ss[key] = data["answers"][qid]
        hwrite(f"<div class='bz-st-stem'>{n_}. {esc(q.get('stem'))}</div>")
        opts = _choices(q)
        texts = dict(opts)
        st.radio(f"{n_}", [L for L, _ in opts], index=None, key=key, label_visibility="collapsed",
                 format_func=lambda L, texts=texts: f"{L}) {texts.get(L, '')}".replace("$", "\\$"))
        v = ss.get(key) or ""
        if data["answers"].get(qid, "") != v:
            data["answers"][qid] = v
            changed = True
    if changed:
        _run_put(prog, on_change, "mexam", data, left=_mexam_left())
    left_n = len(ids) - sum(1 for qid in ids if data["answers"].get(qid))
    if left_n:
        st.warning(T(f"{left_n} problem(s) without an answer. They count as wrong if you submit now.",
                     f"Te faltan {left_n} problema(s) por contestar. Cuentan como malos si entregas ahora."))
    if st.button(T("Submit exam", "Entregar examen"), key="stb_mexam_submit", type="primary", width="stretch"):
        _finish_mexam(cat, prog, on_change, data)
        st.rerun()
    if st.button(T("Quit without grading", "Salir sin calificar"), key="stb_mexam_leave", type="tertiary"):
        for k in [k for k in ss if str(k).startswith("stm_ex_")]:
            ss.pop(k, None)
        for k in ("st_mexam", "st_mexam_end", "st_mexam_over"):
            ss.pop(k, None)
        _run_drop(prog, on_change, "mexam")
        st.rerun()


# ------------------------------------------------------------------ Tablas de ingresos: NOI y flujo (2026-12-16)
def _tb_css():
    hwrite("""<style>
.bz-tb-tag{display:inline-block;font-size:.78rem;border-radius:99px;padding:2px 10px;margin:2px 0 6px;border:1px solid #F4A7BB;color:#F4A7BB}
.bz-tb-tag.cl{background:#F4A7BB;color:#1B1B1B;font-weight:600}
.bz-tb-title{font-size:1.08rem;font-weight:600;line-height:1.35;color:#fff;margin:2px 0 6px}
.bz-tb-story{border-left:3px solid #F4A7BB;padding:6px 12px;margin:6px 0 10px;color:#EEE;font-size:.95rem;line-height:1.5;background:#1B1B1B;border-radius:0 12px 12px 0}
.bz-tb-l{font-size:.93rem;line-height:1.3;color:#fff}
.bz-tb-l .op{display:inline-block;width:1.1rem;color:#F4A7BB;font-weight:700}
.bz-tb-l .en{display:block;color:#A9A9A9;font-size:.78rem;margin-left:1.1rem}
.bz-tb-l.sec{margin-top:6px}
.bz-tb-v{text-align:right;font-variant-numeric:tabular-nums;font-size:1rem;color:#fff;padding-right:4px}
.bz-tb-l .m-ok{color:#8FE3B5;font-weight:700;margin-left:6px}
.bz-tb-l .m-no{color:#FF9DB5;font-weight:700;margin-left:6px}
.bz-tb-sum{font-size:.92rem;margin:8px 0}
.st-key-bz_tb [data-testid=stVerticalBlock]{gap:.3rem}
.st-key-bz_tb [data-testid=stHorizontalBlock]{flex-wrap:nowrap !important;gap:.5rem}
.st-key-bz_tb [data-testid=stColumn]{min-width:0 !important}
.st-key-bz_tb [data-testid=stElementContainer]:has(.tbm){display:none}
.st-key-bz_tb [data-testid=stColumn]:has(.tbm-ok) input{border-color:#8FE3B5 !important;box-shadow:0 0 0 1px #8FE3B5}
.st-key-bz_tb [data-testid=stColumn]:has(.tbm-no) input{border-color:#FF9DB5 !important;box-shadow:0 0 0 1px #FF9DB5}
.st-key-bz_tb input{text-align:right;font-size:1rem}
.st-key-bz_tb details summary{font-size:.8rem;padding:.2rem .5rem}
.st-key-bz_tb details p{font-size:.88rem;line-height:1.45;margin:0 0 .3rem}
.st-key-bz_tb details{border-color:#2E2E2E}
</style>""")


def _tb_label_html(ex, key, mark="", sec=False):
    op, es_n, en_n, _short, _p = study_tables.ROWS[key]
    first, second = (es_n, en_n) if _es() else (en_n, es_n)
    return (f"<div class='bz-tb-l{' sec' if sec else ''}'><span class='op'>{esc(op) if op else '&nbsp;'}</span>{esc(first)}"
            f"{mark}<span class='en'>({esc(second)})</span></div>")


def _tb_status(ex, data):
    """Per exercise: ' ' not started, '◐' started, '✅' all correct."""
    n, ok, tot = study_tables.exercise_score(ex, data.get("answers"))
    return "✅" if tot and ok == tot else ("◐" if n else "○")


def _tb_row(ex, key, data, first_row):
    ss = st.session_state
    cid = study_tables.cell_id(ex["id"], key)
    val = ex["vals"][key]
    sec = (key in ("PRE", "EFI", "VAL")) and not first_row
    is_in = key in ex["inputs"]
    if not is_in:
        c1, c2 = st.columns([6, 4], vertical_alignment="center")
        c1.markdown(_tb_label_html(ex, key, sec=sec).replace("$", "&#36;"), unsafe_allow_html=True)
        c2.markdown(f"<div class='bz-tb-v'>{esc(study_tables.fmt(key, val))}</div>".replace("$", "&#36;"), unsafe_allow_html=True)
        return
    wkey = f"stt_{data.get('t0') or 0}_{cid}"
    if wkey not in ss and data["answers"].get(cid):
        ss[wkey] = data["answers"][cid]
    text = ss.get(wkey) or ""
    res = study_tables.check(key, text, val)
    cls = "ok" if res is True else "no" if res is False else "nn"
    mark = {"ok": "<span class='m-ok'>✓</span>", "no": "<span class='m-no'>✗</span>", "nn": ""}[cls]
    c1, c2 = st.columns([6, 4], vertical_alignment="center")
    c1.markdown(_tb_label_html(ex, key, mark, sec).replace("$", "&#36;"), unsafe_allow_html=True)
    c2.markdown(f"<span class='tbm tbm-{cls}'></span>", unsafe_allow_html=True)
    c2.text_input(f"{study_tables.label(key)}", key=wkey, label_visibility="collapsed",
                  placeholder="%" if study_tables.is_pct(key) else "$")
    with st.expander(T("See the step", "Ver paso")):
        st.markdown(study_tables.step(ex, key).replace("$", "\\$"))


def _tb_collect(ex, data):
    """Save each typed cell the moment it changes (same mechanism as the math exam: study.runs + study.attempts)."""
    ss = st.session_state
    changed = False
    for key in ex["inputs"]:
        cid = study_tables.cell_id(ex["id"], key)
        wkey = f"stt_{data.get('t0') or 0}_{cid}"
        if wkey not in ss:
            continue
        v = str(ss.get(wkey) or "").strip()[:16]
        if data["answers"].get(cid, "") != v:
            data["answers"][cid] = v
            changed = True
    return changed


def _tb_drop_widgets():
    ss = st.session_state
    for k in [k for k in ss if str(k).startswith("stt_")]:
        ss.pop(k, None)


def _tb_nav(ids, delta):
    ss = st.session_state
    cur = ss.get("st_tabla_ex")
    i = ids.index(cur) if cur in ids else 0
    ss.st_tabla_ex = ids[max(0, min(len(ids) - 1, i + delta))]


def _tb_summary(cat, prog, data):
    exs = study_tables.exercises(cat)
    n, ok, tot = study_tables.attempt_score(cat, data)
    st.success(T(f"Correct cells: {ok} of {tot} ({n} answered)", f"Celdas correctas: {ok} de {tot} ({n} contestadas)"))
    lines = [f"|{T('Exercise', 'Ejercicio')}|{T('Correct', 'Correctas')}|", "|---|---|"]
    for k, ex in enumerate(exs, 1):
        a, o, t = study_tables.exercise_score(ex, data.get("answers"))
        lines.append(f"|{k}. {ex['title_es']}|{o} / {t}|")
    st.markdown("\n".join(lines).replace("$", "\\$"))


def _math_tablas(cat, prog, on_change):
    ss = st.session_state
    exs = study_tables.exercises(cat)
    if not exs:
        st.info(T("No income tables in this study catalog yet.", "Todavía no hay tablas de ingresos en este catálogo."))
        return
    _tb_css()
    n_class = sum(1 for e in exs if e["src"] == "clase")
    hwrite("<p class='bz-st-meta'>" + esc(T(
        f"{len(exs)} table exercises for income properties: {n_class} from the class and {len(exs) - n_class} to practice. Type the numbers in the boxes next to «=»; "
        "each one turns ✓ or ✗ and has a «See the step». Every number is saved the moment you type it.",
        f"{len(exs)} ejercicios con tablas de propiedades que generan ingresos: {n_class} de la clase y {len(exs) - n_class} para practicar. Escribe los números en las casillas junto al «=»; "
        "cada una se marca ✓ o ✗ y tiene su «Ver paso». Cada número se guarda en el momento en que lo escribes.")) + "</p>")
    hwrite("<div class='bz-st-box'><div class='k'>" + esc(T("Memory trick", "Truco para recordar")) + "</div>"
           + "<br>".join(esc(x) for x in study_tables.TRUCO_LINES) + "</div>")
    data = ss.get("st_tabla")
    if not data or not data.get("ids"):
        if _run_resume_card(prog, on_change, "tabla"):
            st.rerun()
        if st.button(T("Start income-table practice", "Empezar práctica de tablas"), key="stb_tabla_go", type="primary", width="stretch"):
            _tb_drop_widgets()
            ss.st_tabla = {"ids": study_tables.all_cell_ids(cat), "i": 0, "answers": {}, "done": False,
                           "n": len(exs), "t0": study_now(), "rec": []}
            _run_put(prog, on_change, "tabla", ss.st_tabla)
            st.rerun()
        return
    if data.get("done"):
        _tb_summary(cat, prog, data)
        st.caption(T("This attempt is saved in «My results».", "Este intento queda guardado en «Mis resultados»."))
        if st.button(T("Do another attempt", "Hacer otro intento"), key="stb_tabla_again", type="primary", width="stretch"):
            ss.pop("st_tabla", None)
            _tb_drop_widgets()
            st.rerun()
        return
    ids = [e["id"] for e in exs]
    if ss.get("st_tabla_ex") not in ids:
        ss.st_tabla_ex = ids[0]
    n, ok, tot = study_tables.attempt_score(cat, data)
    st.caption(T(f"Answered {n} of {tot} · correct {ok}. Each answer is saved as you go.",
                 f"Contestadas {n} de {tot} · correctas {ok}. Cada respuesta se guarda al momento."))
    names = {e["id"]: f"{_tb_status(e, data)} {i}. {e.get('short_es') or e['title_es']}" for i, e in enumerate(exs, 1)}
    with st.container(key="bz_tb"):
        st.selectbox(T("Exercise", "Ejercicio"), ids, key="st_tabla_ex", format_func=lambda k: names.get(k, k))
        b1, b2 = st.columns(2)
        b1.button(T("◀ Previous", "◀ Anterior"), key="stb_tabla_prev", width="stretch", on_click=_tb_nav, args=(ids, -1))
        b2.button(T("Next ▶", "Siguiente ▶"), key="stb_tabla_next", width="stretch", on_click=_tb_nav, args=(ids, 1))
        ex = next(e for e in exs if e["id"] == ss.st_tabla_ex)
        is_class = ex["src"] == "clase"
        hwrite(f"<span class='bz-tb-tag{' cl' if is_class else ''}'>{esc(ex['tag_es'])}</span>"
               f"<div class='bz-tb-title'>{esc(ex['title_es'])}</div>")
        if ex.get("story_es"):
            hwrite(f"<div class='bz-tb-story'>{esc(ex['story_es'])}</div>")
        if ex.get("intro_es"):
            hwrite("<p class='bz-st-meta'>" + esc(ex["intro_es"]) + "</p>")
        for i, key in enumerate(ex["rows"]):
            _tb_row(ex, key, data, i == 0)
        if _tb_collect(ex, data):
            study.note_activity(prog)
            _run_put(prog, on_change, "tabla", data)
        a, o, t = study_tables.exercise_score(ex, data["answers"])
        if t and o == t:
            st.success(T("All cells correct in this exercise.", "Todas las casillas de este ejercicio están bien."))
        else:
            msg = T("This exercise: %d correct of %d cells." % (o, t), "Este ejercicio: %d correctas de %d casillas." % (o, t))
            hwrite("<div class='bz-tb-sum'>" + esc(msg) + "</div>")
    if st.button(T("Finish this attempt", "Terminar este intento"), key="stb_tabla_finish", type="primary", width="stretch"):
        data["done"] = True
        study.attempt_put(prog, "tabla", data, done=True)
        _run_drop(prog, on_change, "tabla")
        on_change()
        st.rerun()
    st.caption(T("Starting a new attempt does not erase this one: it stays in «My results» with every answer.",
                 "Empezar un intento nuevo no borra este: se queda en «Mis resultados» con todas tus respuestas."))
    if st.button(T("Start a new attempt", "Empezar un intento nuevo"), key="stb_tabla_new", width="stretch"):
        ss.pop("st_tabla", None)
        _tb_drop_widgets()
        _run_drop(prog, on_change, "tabla")
        st.rerun()


def _tb_attempt_body(cat, a):
    """«Mis resultados»: each exercise of an income-table attempt, every typed answer vs. the correct one."""
    seen = []
    for cid in a["ids"]:
        e = study_tables.split_cell(cid)[0]
        if e not in seen:
            seen.append(e)
    untouched = []
    for ex_id in seen:
        ex = study_tables.by_id(cat, ex_id)
        if not ex:
            continue
        ans = a.get("answers") or {}
        n, ok, tot = study_tables.exercise_score(ex, ans)
        if not n:                                   # nothing typed there: one line at the end instead of an empty table
            untouched.append(ex.get("short_es") or ex["title_es"])
            continue
        lines = [f"**{ex['title_es']}** · {ok} / {tot}  ", f"*{ex['tag_es']}*", "",
                 f"|{T('Row', 'Fila')}|{T('Your answer', 'Tu respuesta')}|{T('Correct', 'Correcta')}||", "|---|---|---|---|"]
        for k in ex["inputs"]:
            t = str(ans.get(study_tables.cell_id(ex_id, k)) or "").strip()
            r = study_tables.check(k, t, ex["vals"][k])
            lines.append(f"|{study_tables.ROWS[k][3]}|{t or T('(no answer)', '(sin responder)')}|{study_tables.fmt(k, ex['vals'][k])}|"
                         + ("✅" if r else "➖" if r is None else "❌") + "|")
        st.markdown("\n".join(lines).replace("$", "\\$"))
    if untouched:
        st.caption(T("No answers yet in: ", "Sin respuestas todavía en: ") + " · ".join(untouched))


def _math(cat, prog, on_change):
    ss = st.session_state
    les = study.lesson_map(cat).get(study.MATH_LESSON)
    if not les:
        st.info(T("Math is not in this study catalog yet.", "Matemáticas todavía no está en este catálogo."))
        return
    cnt = len(study.math_questions(cat))
    hwrite("<p class='bz-st-meta'>" + esc(T(
        f"Formulas from your math sheet (topics A–H), {cnt} practice problems and a math exam. Everything in Spanish; the buttons follow your language.",
        f"Las fórmulas de tu hoja de matemáticas (temas A–H), {cnt} problemas de práctica y un examen de matemáticas.")) + "</p>")
    ss.setdefault("st_math_v", "formulas")
    view = st.segmented_control(T("What do you want to do?", "¿Qué quieres hacer?"), ["formulas", "practice", "tablas", "exam", "results"], key="st_math_v",
                                format_func=lambda k: {"formulas": T("Formulas", "Fórmulas"), "practice": T("Practice", "Practicar"),
                                                       "tablas": T("Income tables", "Tablas NOI"),
                                                       "exam": T("Math exam", "Examen de math"),
                                                       "results": T("My results", "Mis resultados")}[k])
    view = view or "formulas"
    if view == "formulas":
        _math_formulas(cat, les)
    elif view == "practice":
        _math_practice(cat, prog, on_change)
    elif view == "tablas":
        _math_tablas(cat, prog, on_change)
    elif view == "results":
        _results(cat, prog, on_change, kinds=("mexam", "math", "tabla"), key="m")
    else:
        _math_exam(cat, prog, on_change)



RUN_SECTION = {"exam": ("exam", None), "quiz": ("quiz", None), "tf": ("tf", None), "err": ("errors", None),
               "esc": ("escenario", None), "math": ("math", "practice"), "mexam": ("math", "exam"), "tabla": ("math", "tablas")}


def _continue_attempt(prog, on_change, a):
    """«Mis resultados» → Continuar: make this attempt the open one again and jump to it (button callback)."""
    rk = a["k"]
    ss = st.session_state
    rec = {"t": study_now(), "ids": list(a["ids"]), "answers": dict(a.get("answers") or {}), "t0": int(a["t0"]),
           "i": next((n for n, q in enumerate(a["ids"]) if not (a.get("answers") or {}).get(q)), len(a["ids"]))}
    if rk != "mexam":
        rec["rec"] = []
    prog.setdefault("runs", {})[rk] = rec
    _run_load(rk, rec)
    sec, view = RUN_SECTION.get(rk, ("plan", None))
    ss.st_sec = sec
    if view:
        ss.st_math_v = view
    on_change()


def _when(ms):
    try:
        d = datetime.fromtimestamp(int(ms) / 1000, study.TZ)
    except Exception:
        return ""
    h = d.strftime("%I:%M %p").lstrip("0")
    return f"{d.day}/{d.month}/{d.year} {h} ET"


def _attempt_alive(cat, a):
    if a.get("k") == "tabla":
        return any(study_tables.by_id(cat, study_tables.split_cell(q)[0]) for q in a["ids"])
    return any(study.q_by_id(cat, q) for q in a["ids"])


def _results(cat, prog, on_change, kinds=None, key="a"):
    rows = [a for a in study.attempts_list(prog, kinds) if _attempt_alive(cat, a)]
    hwrite("<p class='bz-st-meta'>" + esc(T(
        "Every attempt with each answer you picked, saved the moment you pick it (also online, encrypted with your passcode). "
        "Unfinished ones can be continued.",
        "Cada intento con cada respuesta que marcaste, guardada en el momento en que la marcas (también en línea, cifrada con tu código). "
        "Los que no terminaste los puedes continuar.")) + "</p>")
    if not rows:
        st.info(T("No attempts saved yet.", "Todavía no hay intentos guardados."))
        return
    open_runs = prog.get("runs") or {}
    for n_, a in enumerate(rows[:40]):
        en, es_n, _ = RUN_LABELS.get(a["k"], (a["k"], a["k"], a["k"]))
        answered, ok, total = study.attempt_score(cat, a)
        state = (T("finished", "terminado") if a.get("done") else T("unfinished", "sin terminar"))
        note = (" · " + T("recovered", "recuperado")) if a.get("note") == "recuperado" else ""
        head = T(f"{en.capitalize()} · {_when(a['t0'])} · {answered} of {total} answered · {ok} correct · {state}{note}",
                 f"{es_n.capitalize()} · {_when(a['t0'])} · {answered} de {total} contestadas · {ok} correctas · {state}{note}")
        with st.expander(head, expanded=(n_ == 0)):
            if not a.get("done"):
                cur = open_runs.get(a["k"]) or {}
                is_open = not cur.get("gone") and int(cur.get("t0") or 0) == int(a["t0"])
                st.button(T("Continue this attempt", "Continuar este intento") if not is_open else T("Continue (it is the open one)", "Continuar (es el que está abierto)"),
                          key=f"stb_res_{key}_{a['k']}_{a['t0']}", type="primary", width="stretch",
                          on_click=_continue_attempt, args=(prog, on_change, a))
            if a["k"] == "tabla":
                _tb_attempt_body(cat, a)
                continue
            lines = []
            for i, qid in enumerate(a["ids"], 1):
                q = study.q_by_id(cat, qid)
                if not q:
                    continue
                pick = (a.get("answers") or {}).get(qid) or ""
                good, correct = study.grade_answer(q, pick)
                opts = dict(_choices(q))
                mark = "✅" if (pick and good) else ("➖" if not pick else "❌")
                mine = f"{pick}) {opts.get(pick, '')}" if pick else T("(no answer)", "(sin responder)")
                lines.append(f"**{i}. {mark}** " + q.get("stem", "") + "  \n" + T("Your answer: ", "Tu respuesta: ") + mine
                             + "  \n" + T("Correct: ", "Correcta: ") + f"{correct}) {opts.get(correct, '')}")
            st.markdown("\n\n".join(lines).replace("$", "\\$"))


def render(*, progress, on_change, passcode):
    _css()
    cat = study.load(passcode)
    if not cat:
        st.error(T("Study notes could not be opened. Enter the passcode again.",
                   "No se pudieron abrir las notas de estudio. Entre de nuevo con el código."))
        return
    prog = progress
    base = study.empty_progress()
    for k, v in base.items():
        prog.setdefault(k, v)
    if study.ensure_seeded(prog, cat):
        on_change()

    cnt = study.counts(cat)
    hwrite(f"<div class='bz-hello'>{esc(T('Study for the NJ exam', 'Estudiar para el examen de NJ'))}</div>")
    hwrite("<p class='bz-st-meta'>" + esc(T(
        f"{cnt['lessons']} lessons · {cnt['terms']} terms · {cnt['questions']} practice items ({cnt['mc']} multiple choice, {cnt['tf']} true/false). "
        f"{cat.get('note_en') or ''}",
        f"{cnt['lessons']} clases · {cnt['terms']} términos · {cnt['questions']} ítems de práctica ({cnt['mc']} de selección, {cnt['tf']} verdadero/falso). "
        f"{cat.get('note_es') or ''}"
    )) + "</p>")

    labels = {k: (es if _es() else en) for k, en, es in SECTIONS}
    keys = [k for k, _, _ in SECTIONS]
    if st.session_state.get("st_sec") not in keys:
        st.session_state.st_sec = "plan"
    sec = st.pills(T("Section", "Apartado"), keys, key="st_sec", format_func=lambda k: labels[k])
    sec = sec or "plan"
    if sec == "plan":
        _plan(cat, prog, on_change)
    elif sec == "manual":
        _manual(cat, prog, on_change)
    elif sec == "math":
        _math(cat, prog, on_change)
    elif sec == "cards":
        _cards(cat, prog, on_change)
    elif sec == "quiz":
        _quiz(cat, prog, on_change)
    elif sec == "tf":
        _tf(cat, prog, on_change)
    elif sec == "escenario":
        _escenario(cat, prog, on_change)
    elif sec == "exam":
        _exam(cat, prog, on_change)
    elif sec == "tutor":
        _tutor(cat, prog, on_change)
    elif sec == "errors":
        _errors(cat, prog, on_change)
    elif sec == "results":
        _results(cat, prog, on_change)
    else:
        _podcast(cat, prog, on_change, passcode)
