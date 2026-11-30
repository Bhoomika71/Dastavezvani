"""LangGraph conversation agent.

One call to run_turn() = one user turn. The graph reads state["step"] to know what the
user is answering, updates the state, and sets state["reply"] (what the app says next).
The caller (CLI now, FastAPI later) stores the state between turns.

Steps: await_story -> await_answer (repeat) -> await_confirm -> confirmed -> done
       (also: await_wrong_field, done_out_of_scope)
"""
from typing import Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from . import channels, extraction, knowledge
from .config import settings
from .extraction import is_skip
from .forms.base import FormConfig, merge_data
from .forms.consumer_complaint import FORM
from .intents import confirm_intent
from .text import spoken_summary, summary_text

GREETING = "नमस्ते! अपनी समस्या बताइए। माइक दबाकर बोलना शुरू कीजिए।"
OUT_OF_SCOPE_REPLY = ("यह अभी सपोर्ट नहीं है। यह ऐप सिर्फ़ उपभोक्ता शिकायतों "
                      "(जैसे ख़राब सामान, रिफंड, बिल) के लिए है।")
NO_FACTS_REPLY = "मुझे समस्या समझ नहीं आई। कृपया बताइए कि क्या हुआ, जैसे कौन सा सामान ख़राब निकला।"
WHICH_WRONG = "कौन सी जानकारी गलत है? जैसे, राशि, तारीख, विक्रेता या सामान।"
DONE_REPLY = "आपकी शिकायत का ड्राफ्ट तैयार है।"   # real draft arrives in Phase 8


class AgentState(TypedDict, total=False):
    data: dict                    # field name -> value
    skipped: list                 # fields the user chose not to answer
    asked: list                   # fields asked so far (corrections do not count)
    step: str
    current_field: Optional[str]
    retried: bool                 # already re-asked this question once?
    correcting: bool              # re-asking one field after "nahi"
    user_input: str
    reply: str                    # what the app says next
    summary: str
    summary_speech: str           # same summary, written for the voice
    speech: str                   # what to SPEAK this turn (empty = speak reply)
    out_of_scope: Optional[str]
    law: list                     # retrieved provisions (Phase 4)
    procedure: list               # where/when to file provisions (shown with law)
    channels: list                # recommended filing channels


def new_state(form: FormConfig = FORM) -> AgentState:
    return AgentState(
        data=form.empty_data(), skipped=[], asked=[], step="await_story",
        current_field=None, retried=False, correcting=False, user_input="",
        reply=GREETING, summary="", summary_speech="", speech="", out_of_scope=None, law=[], procedure=[], channels=[],
    )


def build_graph(form: FormConfig = FORM):
    # ---- nodes: each returns only the state keys it changes ----
    def extract(s):
        r = extraction.extract_story(s["user_input"], form)
        if r.out_of_scope:
            return {"out_of_scope": r.out_of_scope, "step": "done_out_of_scope",
                    "reply": OUT_OF_SCOPE_REPLY}
        data = merge_data(s["data"], r.data)
        # a greeting or empty story: ask again instead of starting the questions
        if not any(data.get(k) for k in ("product_or_service", "issue_description", "grievance_type")):
            return {"data": data, "step": "await_story", "reply": NO_FACTS_REPLY}
        return {"data": data, "step": "story_done"}

    def apply_answer(s):
        field, text = s["current_field"], s["user_input"]
        if is_skip(text):
            return {"skipped": s["skipped"] + [field], "retried": False, "step": "answered"}
        value, unclear, extras = extraction.parse_answer(field, text, form)
        data = dict(s["data"])
        if value is not None and not unclear:
            data[field] = value
        data = merge_data(data, extras)      # keep other facts the user mentioned
        if data.get(field) in (None, ""):    # the asked field is still unanswered
            if not s["retried"]:             # re-ask once with an example
                spec = form.spec(field)
                return {"data": data, "retried": True, "step": "await_answer",
                        "reply": f"माफ़ कीजिए, समझ नहीं आया। {spec.question_hi} {spec.example_hi}"}
            return {"data": data, "skipped": s["skipped"] + [field],
                    "retried": False, "step": "answered"}
        return {"data": data, "retried": False, "step": "answered"}

    def check_missing(s):
        return {}  # the decision is made in the conditional edge below

    def ask_next(s):
        f = form.missing(s["data"], s["skipped"])[0]
        return {"current_field": f.name, "asked": s["asked"] + [f.name],
                "retried": False, "step": "await_answer", "reply": f.question_hi}

    def confirm(s):
        summary, spoken = summary_text(s["data"]), spoken_summary(s["data"])
        return {"summary": summary, "summary_speech": spoken, "correcting": False,
                "step": "await_confirm", "reply": summary + " क्या यह सही है?",
                "speech": spoken + " क्या यह सही है?"}

    def start_correction(s, field):
        data = dict(s["data"])
        data[field] = None
        return {"data": data, "skipped": [x for x in s["skipped"] if x != field],
                "current_field": field, "correcting": True, "retried": False,
                "step": "await_answer", "reply": form.spec(field).question_hi}

    def handle_confirm(s):
        intent = confirm_intent(s["user_input"])
        if intent == "yes":
            return {"step": "confirmed"}
        if intent == "no":
            field = form.find_field(s["user_input"])
            if field:
                return start_correction(s, field)
            return {"step": "await_wrong_field", "reply": WHICH_WRONG}
        return {"step": "await_confirm",
                "reply": "कृपया 'हाँ' या 'नहीं' बोलिए। " + s["summary"],
                "speech": "कृपया हाँ या नहीं बोलिए। " + s["summary_speech"]}

    def handle_wrong_field(s):
        if confirm_intent(s["user_input"]) == "yes":
            return {"step": "confirmed"}
        field = form.find_field(s["user_input"])
        if field:
            return start_correction(s, field)
        return {"step": "await_wrong_field", "reply": WHICH_WRONG}

    def retrieve_law(s):
        law, procedure = knowledge.search_for(s["data"])
        return {"law": law, "procedure": procedure,
                "channels": channels.recommend_channels(s["data"])}

    def draft(s):
        return {"step": "done", "reply": DONE_REPLY}  # TODO Phase 8: real bilingual draft

    def finished(s):
        return {"reply": "नई शिकायत शुरू करने के लिए रीसेट कीजिए।"}

    # ---- routing ----
    def route_start(s):
        return {"await_story": "extract", "await_answer": "apply_answer",
                "await_confirm": "handle_confirm",
                "await_wrong_field": "handle_wrong_field"}.get(s["step"], "finished")

    def after_extract(s):
        return "check_missing" if s["step"] == "story_done" else END

    def after_apply(s):
        if s["step"] == "await_answer":      # re-asked, wait for the user
            return END
        return "confirm" if s["correcting"] else "check_missing"

    def after_check(s):
        can_ask = form.missing(s["data"], s["skipped"]) and len(s["asked"]) < settings.max_followups
        return "ask_next" if can_ask else "confirm"

    def after_confirm_step(s):
        return "retrieve_law" if s["step"] == "confirmed" else END

    g = StateGraph(AgentState)
    for name, fn in [("extract", extract), ("apply_answer", apply_answer),
                     ("check_missing", check_missing), ("ask_next", ask_next),
                     ("confirm", confirm), ("handle_confirm", handle_confirm),
                     ("handle_wrong_field", handle_wrong_field),
                     ("retrieve_law", retrieve_law), ("draft", draft), ("finished", finished)]:
        g.add_node(name, fn)

    g.add_conditional_edges(START, route_start)
    g.add_conditional_edges("extract", after_extract)
    g.add_conditional_edges("apply_answer", after_apply)
    g.add_conditional_edges("check_missing", after_check)
    g.add_edge("ask_next", END)
    g.add_edge("confirm", END)
    g.add_conditional_edges("handle_confirm", after_confirm_step)
    g.add_conditional_edges("handle_wrong_field", after_confirm_step)
    g.add_edge("retrieve_law", "draft")
    g.add_edge("draft", END)
    g.add_edge("finished", END)
    return g.compile()


_graph = None


def run_turn(state: AgentState, user_text: str, form: FormConfig = FORM) -> AgentState:
    """Feed one user message into the agent. Returns the new state (see state['reply'])."""
    global _graph
    if _graph is None:
        _graph = build_graph(form)
    return _graph.invoke({**state, "user_input": user_text, "speech": ""})
