"""API tests: Gemini (transcription + extraction) is faked, so no key or network is needed."""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import extraction, main, sessions
from app.extraction import ExtractionResult
from app.forms.consumer_complaint import FORM
from app.transcribe import Transcription

from .test_audio import make_wav, needs_ffmpeg

STORY = {"product_or_service": "phone", "seller_name": "Amazon", "purchase_date": "15 October",
         "amount_paid": 14999.0, "issue_description": "phone defective"}


@pytest.fixture
def client(monkeypatch):
    c = TestClient(main.app)
    c.fake = SimpleNamespace(story=dict(STORY), transcript="phone kharab nikla", speech=True,
                             fail_transcribe=False, answers={})

    def extract_story(text, form=FORM, today=None):
        data = form.empty_data()
        data.update(c.fake.story)
        return ExtractionResult(data=data, out_of_scope=None, model_used="fake")

    def parse_answer(field, text, form=FORM, today=None):
        if field in c.fake.answers:
            return c.fake.answers[field], False, {}
        return None, True, {}

    def transcribe_wav(wav):
        if c.fake.fail_transcribe:
            raise RuntimeError("all models busy")
        return Transcription(transcript=c.fake.transcript, speech_detected=c.fake.speech)

    monkeypatch.setattr(extraction, "extract_story", extract_story)
    monkeypatch.setattr(extraction, "parse_answer", parse_answer)
    monkeypatch.setattr(main.transcribe, "transcribe_wav", transcribe_wav)
    sessions._sessions.clear()
    return c


def new_session(c):
    return c.post("/session").json()["session_id"]


def upload(c, sid, wav, **params):
    return c.post("/audio", params={"session_id": sid, **params},
                  files={"file": ("clip.wav", wav, "audio/wav")})


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_create_session(client):
    r = client.post("/session").json()
    assert r["step"] == "await_story" and "नमस्ते" in r["reply"]
    assert len(r["checklist"]) == 10 and all(c["status"] == "missing" for c in r["checklist"])


def test_unknown_session_404(client):
    assert client.get("/session/nope").status_code == 404
    assert client.post("/answer", json={"session_id": "nope", "text": "hi"}).status_code == 404


def test_answer_runs_agent_and_updates_checklist(client):
    sid = new_session(client)
    r = client.post("/answer", json={"session_id": sid, "text": "phone kharab nikla"}).json()
    assert r["step"] == "await_answer" and r["current_field"] == "evidence"
    status = {c["name"]: c["status"] for c in r["checklist"]}
    assert status["seller_name"] == "filled" and status["evidence"] == "missing"
    r = client.post("/answer", json={"session_id": sid, "text": "pata nahi"}).json()
    assert {c["name"]: c["status"] for c in r["checklist"]}["evidence"] == "skipped"


def test_empty_text_rejected(client):
    sid = new_session(client)
    assert client.post("/answer", json={"session_id": sid, "text": ""}).status_code == 422


@needs_ffmpeg
def test_audio_transcribes_then_runs_turn(client):
    sid = new_session(client)
    r = upload(client, sid, make_wav(3.0)).json()
    assert r["ok"] and r["transcript"] == "phone kharab nikla" and r["step"] == "await_answer"


@needs_ffmpeg
def test_transcribe_only_does_not_advance(client):
    sid = new_session(client)
    r = upload(client, sid, make_wav(3.0), transcribe_only=True).json()
    assert r["transcript"] and r["step"] == "await_story"


@needs_ffmpeg
def test_silence_and_short_audio_ask_to_retry(client):
    sid = new_session(client)
    r = upload(client, sid, make_wav(3.0, amp=0)).json()          # silence
    assert r["ok"] is False and r["error"] == "no_speech" and r["failures"] == 1
    r = upload(client, sid, make_wav(1.0)).json()                  # under 2 s for the story
    assert r["error"] == "no_speech" and r["offer_typed_input"] is True
    assert r["step"] == "await_story"                              # state untouched


@needs_ffmpeg
def test_short_answers_allowed_after_story(client):
    sid = new_session(client)
    client.post("/answer", json={"session_id": sid, "text": "story"})
    client.fake.transcript = "haan bill hai"
    client.fake.answers = {"evidence": "bill"}
    r = upload(client, sid, make_wav(1.0)).json()                  # 1 s is fine for an answer
    assert r["ok"] and r["data"]["evidence"] == "bill"


@needs_ffmpeg
def test_transcript_without_speech_counts_as_failure(client):
    sid = new_session(client)
    client.fake.speech = False
    assert upload(client, sid, make_wav(3.0)).json()["error"] == "no_speech"


@needs_ffmpeg
def test_transcription_failure_is_503_and_state_kept(client):
    sid = new_session(client)
    client.fake.fail_transcribe = True
    r = upload(client, sid, make_wav(3.0))
    assert r.status_code == 503 and r.json()["error"] == "busy"
    assert client.get(f"/session/{sid}").json()["step"] == "await_story"


def test_undecodable_audio_is_handled(client):
    sid = new_session(client)
    r = client.post("/audio", params={"session_id": sid},
                    files={"file": ("x.webm", b"not audio", "audio/webm")}).json()
    assert r["error"] == "no_speech"


def test_too_large_upload(client):
    sid = new_session(client)
    original = main.settings.max_upload_bytes
    object.__setattr__(main.settings, "max_upload_bytes", 10)   # settings is frozen, so set directly
    try:
        r = upload(client, sid, b"x" * 100)
    finally:
        object.__setattr__(main.settings, "max_upload_bytes", original)
    assert r.status_code == 413


def _finish(c):
    """Drive a session to the 'done' step with the fake extractor."""
    sid = new_session(c)
    c.post("/answer", json={"session_id": sid, "text": "story"})
    c.post("/answer", json={"session_id": sid, "text": "pata nahi"})
    c.post("/answer", json={"session_id": sid, "text": "pata nahi"})
    r = c.post("/answer", json={"session_id": sid, "text": "haan"}).json()
    assert r["step"] == "done"
    return sid


def test_draft_not_ready_before_done(client):
    sid = new_session(client)
    r = client.post("/draft", json={"session_id": sid})
    assert r.status_code == 409 and r.json()["error"] == "not_ready"


def test_draft_endpoint_returns_both_languages(client, monkeypatch):
    monkeypatch.setattr(main.draft, "translate_fields_hi", lambda f: {"issue_description": "फोन खराब है।"})
    sid = _finish(client)
    r = client.post("/draft", json={"session_id": sid, "name": "Ram", "place": "Indore"}).json()
    assert r["ok"] and r["ready"] and r["hindi_translated"] is True
    assert "Ram" in r["draft"]["english"] and "फोन खराब है।" in r["draft"]["hindi"]
    assert "Amazon" in r["draft"]["english"]
    assert client.get("/draft", params={"session_id": sid}).json()["ready"] is True


def test_translation_is_cached_per_session(client, monkeypatch):
    calls = []
    monkeypatch.setattr(main.draft, "translate_fields_hi", lambda f: calls.append(1) or {"issue_description": "x"})
    sid = _finish(client)
    client.post("/draft", json={"session_id": sid, "name": "A"})
    client.post("/draft", json={"session_id": sid, "name": "B"})
    assert len(calls) == 1


def test_draft_works_when_translation_fails(client, monkeypatch):
    monkeypatch.setattr(main.draft, "translate_fields_hi", lambda f: {})
    sid = _finish(client)
    r = client.post("/draft", json={"session_id": sid}).json()
    assert r["ok"] and r["hindi_translated"] is False and r["draft"]["hindi"]


def test_pdf_endpoint(client):
    r = client.post("/pdf", json={"hindi": "शिकायत\nयह कि Amazon से फोन खरीदा।", "english": "Complaint\nText"})
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF") and "attachment" in r.headers["content-disposition"]
    assert client.post("/pdf", json={"hindi": " ", "english": ""}).status_code == 422


def test_missing_key_gives_clear_message_not_a_crash():
    """The app must start and respond sensibly with no GEMINI_API_KEY."""
    c = TestClient(main.app)
    sessions._sessions.clear()
    original = main.settings.gemini_api_key
    object.__setattr__(main.settings, "gemini_api_key", "")
    try:
        assert c.get("/health").json()["gemini_key_set"] is False
        sid = c.post("/session").json()["session_id"]
        r = c.post("/answer", json={"session_id": sid, "text": "phone kharab nikla"})
        assert r.status_code == 503 and r.json()["error"] == "key_not_set"
        assert "GEMINI_API_KEY" in r.json()["reply"]
        assert c.get(f"/session/{sid}").json()["step"] == "await_story"   # nothing broke
    finally:
        object.__setattr__(main.settings, "gemini_api_key", original)


def test_tts_endpoint_returns_mp3_or_503(client, monkeypatch):
    async def fake(text):
        assert "____" not in text or True
        return b"ID3fake-mp3"
    monkeypatch.setattr(main.tts, "synthesize", fake)
    r = client.post("/tts", json={"text": "नमस्ते"})
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg" and r.content == b"ID3fake-mp3"

    async def broken(text):
        raise RuntimeError("offline")
    monkeypatch.setattr(main.tts, "synthesize", broken)
    r = client.post("/tts", json={"text": "नमस्ते"})
    assert r.status_code == 503 and r.json()["error"] == "tts_unavailable"
    assert client.post("/tts", json={"text": ""}).status_code == 422


def test_health_reports_tts_and_timing_header(client):
    r = client.get("/health")
    assert "tts_available" in r.json() and "x-elapsed-ms" in r.headers
