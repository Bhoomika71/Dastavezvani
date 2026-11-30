"""FastAPI app.

Run from the project root:
  uvicorn app.main:app --reload --app-dir backend
Then open http://127.0.0.1:8000/docs to try every endpoint (you can upload audio there).
"""
import json
import logging
import time

from fastapi import FastAPI, File, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, audio, draft, knowledge, llm, pdf, sessions, transcribe, tts
from .config import ROOT, settings
from .forms.consumer_complaint import FORM

log = logging.getLogger("dastavezvani")

NO_SPEECH_REPLY = "आवाज़ साफ़ नहीं आई। शांत जगह से दोबारा बोलिए।"
BUSY_REPLY = "थोड़ा रुकिए, दोबारा कोशिश कीजिए।"
KEY_REPLY = ("Gemini API key सेट नहीं है, इसलिए AI सुविधा बंद है। "
             "Gemini API key is not set: add GEMINI_API_KEY to .env (see README).")

app = FastAPI(title="DastavezVani", version="0.5")
@app.middleware("http")
async def timing(request: Request, call_next):
    """Adds X-Elapsed-ms to every response and logs slow ones, to see where the lag is."""
    t0 = time.time()
    response = await call_next(request)
    ms = int((time.time() - t0) * 1000)
    response.headers["X-Elapsed-ms"] = str(ms)
    if ms > 3000:
        log.warning("slow request %s %s took %d ms", request.method, request.url.path, ms)
    return response


app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ---------- helpers ----------
def _view(sess: sessions.Session, **extra) -> dict:
    """Everything the frontend needs after each turn (live checklist, reply, law, channels)."""
    st = sess.state
    checklist = []
    for f in FORM.fields:
        value = st["data"].get(f.name)
        status = "filled" if value not in (None, "") else ("skipped" if f.name in st["skipped"] else "missing")
        checklist.append({"name": f.name, "label_hi": f.label_hi, "label_en": f.label_en,
                          "value": value, "status": status})
    return {"ok": True, "session_id": sess.id, "reply": st["reply"], "speech": st.get("speech") or st["reply"],
            "step": st["step"],
            "current_field": st["current_field"], "asked_count": len(st["asked"]),
            "max_followups": settings.max_followups, "checklist": checklist, "data": st["data"],
            "out_of_scope": st["out_of_scope"], "law": st["law"], "procedure": st["procedure"],
            "channels": st["channels"], "failures": sess.failures,
            "offer_typed_input": sess.failures >= 2, **extra}


def _error(status: int, code: str, reply: str, **extra) -> JSONResponse:
    return JSONResponse(status_code=status, content={"ok": False, "error": code, "reply": reply, **extra})


def _find(session_id: str):
    try:
        return sessions.get(session_id), None
    except KeyError:
        return None, _error(404, "unknown_session", "सत्र नहीं मिला। नई शिकायत शुरू कीजिए।")


def _no_speech(sess: sessions.Session) -> dict:
    """Expected situation, not an HTTP error: ask the user to try again."""
    sess.failures += 1
    return _view(sess, ok=False, error="no_speech", reply=NO_SPEECH_REPLY)


def _run_turn(sess: sessions.Session, text: str, **extra):
    try:
        new_state = agent.run_turn(sess.state, text)
    except llm.KeyNotSet:
        return _error(503, "key_not_set", KEY_REPLY)
    except Exception:  # noqa: BLE001  (e.g. all Gemini models busy)
        log.exception("agent turn failed")
        return _error(503, "busy", BUSY_REPLY)
    sess.state = new_state              # only replaced when the whole turn succeeded
    sess.failures = 0
    return _view(sess, **extra)


# ---------- endpoints ----------
class AnswerIn(BaseModel):
    session_id: str
    text: str = Field(min_length=1, max_length=1500)


@app.get("/health")
def health():
    return {"status": "ok", "models": list(settings.gemini_models),
            "gemini_key_set": bool(settings.gemini_api_key), "tts_available": tts.available(),
            "kb_entries_ready": len(knowledge.get_kb())}


@app.post("/session")
def create_session():
    return _view(sessions.create())


@app.get("/session/{session_id}")
def get_session(session_id: str):
    sess, err = _find(session_id)
    return err or _view(sess)


@app.post("/answer")
def answer(body: AnswerIn):
    """Typed or edited-transcript text for the current step."""
    sess, err = _find(body.session_id)
    if err:
        return err
    return _run_turn(sess, body.text.strip())


@app.post("/audio")
def audio_in(session_id: str = Query(...), transcribe_only: bool = Query(False),
             file: UploadFile = File(...)):
    """Voice for the current step. Transcribes, then runs one agent turn.
    With transcribe_only=true it only returns the transcript (for the editable-transcript screen)."""
    sess, err = _find(session_id)
    if err:
        return err
    data = file.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        return _error(413, "too_large", "रिकॉर्डिंग बहुत बड़ी है। छोटा बोलिए।")

    min_seconds = settings.min_story_seconds if sess.state["step"] == "await_story" else settings.min_answer_seconds
    try:
        wav = audio.to_wav16k(data, file.filename or "", max_seconds=settings.max_record_seconds)
        info = audio.analyze_wav(wav)
    except audio.AudioError:
        log.warning("could not decode audio")
        return _no_speech(sess)
    if info.seconds < min_seconds or info.rms < settings.min_rms:
        return _no_speech(sess)

    try:
        t = transcribe.transcribe_wav(wav)
    except llm.KeyNotSet:
        return _error(503, "key_not_set", KEY_REPLY)
    except Exception:  # noqa: BLE001
        log.exception("transcription failed")
        return _error(503, "busy", BUSY_REPLY)
    if not t.speech_detected or not t.transcript.strip():
        return _no_speech(sess)

    if transcribe_only:
        sess.failures = 0
        return _view(sess, transcript=t.transcript, low_confidence=t.low_confidence)
    return _run_turn(sess, t.transcript.strip(), transcript=t.transcript, low_confidence=t.low_confidence)


class DraftIn(BaseModel):
    session_id: str
    name: str = Field(default="", max_length=120)
    address: str = Field(default="", max_length=300)
    phone: str = Field(default="", max_length=30)
    place: str = Field(default="", max_length=120)


class PdfIn(BaseModel):
    hindi: str = Field(default="", max_length=30000)
    english: str = Field(default="", max_length=30000)


def _make_draft(sess: sessions.Session, details: dict):
    """Template draft from the facts; free-text fields are translated once and cached per session."""
    st = sess.state
    if st["step"] != "done":
        return _error(409, "not_ready", "पहले जानकारी पूरी कीजिए।")
    fields = {k: st["data"].get(k) for k in draft.TRANSLATE_KEYS if st["data"].get(k) not in (None, "")}
    key = json.dumps(fields, sort_keys=True, ensure_ascii=False)
    if key not in sess.hi_cache:
        translated = draft.translate_fields_hi(fields)
        if translated:                      # do not cache a failed translation
            sess.hi_cache[key] = translated
    hi = sess.hi_cache.get(key, {})
    text = draft.build_draft(st["data"], st["law"], details, hi)
    return _view(sess, ready=True, draft=text, hindi_translated=bool(hi))


@app.post("/draft")
def make_draft(body: DraftIn):
    sess, err = _find(body.session_id)
    if err:
        return err
    return _make_draft(sess, {"name": body.name, "address": body.address,
                              "phone": body.phone, "place": body.place})


@app.get("/draft")
def get_draft(session_id: str = Query(...)):
    sess, err = _find(session_id)
    return err or _make_draft(sess, {})


class TtsIn(BaseModel):
    text: str = Field(min_length=1, max_length=tts.MAX_CHARS)


@app.post("/tts")
async def speak(body: TtsIn):
    """Natural Hindi speech (MP3). 503 means: use the browser's own voice instead."""
    try:
        data = await tts.synthesize(body.text)
    except Exception:  # noqa: BLE001  (offline, service changed, empty text ...)
        log.warning("tts unavailable", exc_info=True)
        return _error(503, "tts_unavailable", "आवाज़ सेवा अभी उपलब्ध नहीं है।")
    return Response(content=data, media_type="audio/mpeg", headers={"Cache-Control": "max-age=3600"})


@app.post("/pdf")
def make_pdf(body: PdfIn):
    """Render the (possibly edited) Hindi + English text as a PDF download."""
    if not (body.hindi.strip() or body.english.strip()):
        return _error(422, "empty", "PDF के लिए कोई पाठ नहीं है।")
    try:
        data = pdf.render_pdf(body.hindi, body.english)
    except Exception:  # noqa: BLE001
        log.exception("pdf failed")
        return _error(500, "pdf_failed", "PDF नहीं बन पाई। दोबारा कोशिश कीजिए।")
    return Response(content=data, media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="dastavezvani-complaint.pdf"'})


# Frontend (Phase 6): served from /frontend when index.html exists. Must be mounted last.
_frontend = ROOT / "frontend"
if (_frontend / "index.html").exists():
    app.mount("/", StaticFiles(directory=_frontend, html=True), name="frontend")
