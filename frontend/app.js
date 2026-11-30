/* DastavezVani frontend. Plain JavaScript, no build step.
   Hands-free mode: the app speaks, then listens by itself, detects when you stop talking and sends it.
   Tap-to-talk (S2 -> S3 edit screen) is used when hands-free is switched off.
   All text from the server is written with textContent, never innerHTML. */
(function () {
  "use strict";

  var MAX_SECONDS = 90;
  // Hands-free listening settings (milliseconds unless noted). Tune silenceMs if it cuts you off.
  var HF = { frameMs: 50, calibrateFrames: 6, silenceMs: 1500, noSpeechMs: 8000, minSpeechFrames: 3,
             storyMax: 90, followMax: 20, startDelayMs: 350 };
  var S = {
    sessionId: null, view: null, prevStep: "await_story", recordFrom: "S1", lastAction: null,
    rec: null, checklistTimer: null, voice: null, enVoice: null, voiceNoted: false, speakGen: 0,
    reading: false, audio: null, serverTTS: false, ttsFails: 0, ttsBroken: false,
    handsFree: true, hfActive: false, hf: null, listening: false, hfMisses: 0, busy: false, heardTimer: null
  };

  function $(id) { return document.getElementById(id); }

  // ---------- small helpers ----------
  function formatINR(x) {
    var n = Number(x);
    if (!isFinite(n)) return String(x);
    return "₹" + n.toLocaleString("en-IN", { maximumFractionDigits: 2 });
  }
  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  var STEP_OF = { S1: 1, S2: 1, S3: 1, S4: 2, S5: 2, S6: 3, S7: 4, S8: 4, S9: 4, SX: 0 };
  function show(id) {
    var screens = document.querySelectorAll(".screen");
    for (var i = 0; i < screens.length; i++) screens[i].hidden = screens[i].id !== id;
    var n = STEP_OF[id] || 0, items = document.querySelectorAll("#stepper li");
    for (var j = 0; j < items.length; j++) {
      var k = Number(items[j].getAttribute("data-n"));
      items[j].className = k < n ? "done" : (k === n ? "active" : "");
    }
    window.scrollTo(0, 0);
  }
  function setStatus(t) { $("status").textContent = t || ""; }
  function clearBanner() { $("banner").hidden = true; $("retryBtn").hidden = true; }
  function banner(msg, retryFn, info) {
    $("bannerText").textContent = msg;
    $("banner").className = info ? "info" : "";
    $("banner").hidden = false;
    var btn = $("retryBtn");
    btn.hidden = !retryFn;
    btn.onclick = retryFn ? function () { clearBanner(); retryFn(); } : null;
  }
  function labelValue(item) {
    if (item.name === "amount_paid" && item.value !== null) return formatINR(item.value);
    return String(item.value);
  }
  function showHeard(text, lowConf) {
    var h = $("heard");
    h.textContent = "मैंने सुना: " + text + (lowConf ? "  (साफ़ नहीं था, कृपया जाँच लें)" : "");
    h.hidden = false;
    clearTimeout(S.heardTimer);
    S.heardTimer = setTimeout(function () { h.hidden = true; }, 6000);
  }

  // ---------- spoken replies ----------
  // Two engines: the server's natural Hindi voice (/tts), or the browser's own voice as a fallback.
  function voiceScore(v) {
    var score = 0;
    if (/natural|neural|online/i.test(v.name || "")) score += 4;
    if (/google/i.test(v.name || "")) score += 3;
    if (/^hi[-_]IN$/i.test(v.lang)) score += 1;
    return score;
  }
  function pickEnglishVoice() {
    if (!("speechSynthesis" in window)) return;
    var vs = window.speechSynthesis.getVoices() || [], best = null, bestScore = -1;
    for (var i = 0; i < vs.length; i++) {
      if (!/^en/i.test(vs[i].lang)) continue;
      var sc = voiceScore(vs[i]) + (/^en[-_]IN$/i.test(vs[i].lang) ? 5 : 0);
      if (sc > bestScore) { best = vs[i]; bestScore = sc; }
    }
    S.enVoice = best;
  }
  function pickVoice() {
    if (!("speechSynthesis" in window)) return;
    pickEnglishVoice();
    var vs = window.speechSynthesis.getVoices() || [], best = null;
    for (var i = 0; i < vs.length; i++) {
      if (!/^hi/i.test(vs[i].lang)) continue;
      if (!best || voiceScore(vs[i]) > voiceScore(best)) best = vs[i];
    }
    S.voice = best;
  }

  // Browser engine: short sentences (Chrome stops long ones); Roman letters go to an English voice.
  function splitForSpeech(text) {
    var out = [];
    var sentences = String(text).replace(/\s+/g, " ").match(/[^।?!]+[।?!]?/g) || [];
    sentences.forEach(function (sentence) {
      var runs = sentence.match(/[A-Za-z0-9][A-Za-z0-9 .,'&%\/-]*|[^A-Za-z0-9]+/g) || [];
      runs.forEach(function (run) {
        var t = run.trim();
        if (!/[A-Za-z0-9\u0900-\u097F]/.test(t)) return;
        var lang = /[A-Za-z0-9]/.test(t) && !/[\u0900-\u097F]/.test(t) ? "en-IN" : "hi-IN";
        while (t.length > 140) {
          var cut = t.lastIndexOf(" ", 140);
          if (cut < 40) cut = 140;
          out.push({ text: t.slice(0, cut), lang: lang });
          t = t.slice(cut).trim();
        }
        if (t) out.push({ text: t, lang: lang });
      });
    });
    return out;
  }
  function playNext(gen, parts, i, onDone) {
    if (gen !== S.speakGen) return;
    if (i >= parts.length) { if (onDone) onDone(); return; }
    var p = parts[i], done = false, wd;
    var u = new window.SpeechSynthesisUtterance(p.text);
    u.lang = p.lang; u.rate = 0.92;
    var v = p.lang === "hi-IN" ? S.voice : S.enVoice;
    if (v) u.voice = v;
    function next() {
      if (done) return;
      done = true; clearTimeout(wd);
      playNext(gen, parts, i + 1, onDone);
    }
    u.onend = next; u.onerror = next;
    wd = setTimeout(next, Math.max(4000, p.text.length * 250));
    window.speechSynthesis.speak(u);
  }
  function speakBrowser(text, gen, onDone) {
    if (!("speechSynthesis" in window)) { if (onDone) onDone(); return; }
    window.speechSynthesis.cancel();
    if (!S.voice && !S.voiceNoted && (window.speechSynthesis.getVoices() || []).length) {
      S.voiceNoted = true;
      banner("इस ब्राउज़र में हिंदी आवाज़ नहीं मिली। Chrome या Edge में खोलिए, या स्क्रीन पर पढ़िए।", null, true);
    }
    var parts = splitForSpeech(text);
    setTimeout(function () { playNext(gen, parts, 0, onDone); }, 60);
  }

  // Server engine: natural Hindi MP3 per sentence group, with the next piece fetched while one plays.
  function chunkSentences(text, max) {
    var sentences = String(text).replace(/\s+/g, " ").match(/[^।?!]+[।?!]?/g) || [];
    var out = [], cur = "";
    sentences.forEach(function (s) {
      if ((cur + " " + s).length > max && cur) { out.push(cur.trim()); cur = s; } else cur += " " + s;
    });
    if (cur.trim()) out.push(cur.trim());
    return out;
  }
  async function fetchTts(text) {
    var ctl = typeof AbortController !== "undefined" ? new AbortController() : null;
    var timer = setTimeout(function () { if (ctl) ctl.abort(); }, 7000);
    try {
      var r = await fetch("/tts", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: text }), signal: ctl ? ctl.signal : undefined });
      if (!r.ok) return null;
      return await r.blob();
    } catch (e) { return null; } finally { clearTimeout(timer); }
  }
  function playBlob(blob, gen) {
    return new Promise(function (resolve) {
      var url = window.URL.createObjectURL(blob), a = new window.Audio(url), settled = false;
      function end() {
        if (settled) return;
        settled = true; clearTimeout(wd);
        try { window.URL.revokeObjectURL(url); } catch (e) { /* ignore */ }
        if (S.audio === a) S.audio = null;
        resolve();
      }
      var wd = setTimeout(end, 45000);
      S.audio = a;
      a.onended = end; a.onerror = end;
      var p = a.play();
      if (p && p.catch) p.catch(end);          // autoplay blocked: carry on silently
    });
  }
  async function speakServer(text, gen, onDone) {
    var chunks = chunkSentences(text, 240);
    if (!chunks.length) { if (onDone) onDone(); return; }
    var next = fetchTts(chunks[0]);
    for (var i = 0; i < chunks.length; i++) {
      var current = next;
      if (i + 1 < chunks.length) next = fetchTts(chunks[i + 1]);
      var blob = await current;
      if (gen !== S.speakGen) return;
      if (!blob) {                              // service down: use the browser voice for the rest
        S.ttsFails++;
        if (S.ttsFails >= 2) S.ttsBroken = true;
        return speakBrowser(chunks.slice(i).join(" "), gen, onDone);
      }
      S.ttsFails = 0;
      await playBlob(blob, gen);
      if (gen !== S.speakGen) return;
    }
    if (onDone) onDone();
  }

  function stopSpeaking() {
    S.speakGen++;
    if (S.audio) { try { S.audio.pause(); } catch (e) { /* ignore */ } S.audio = null; }
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  }
  function speak(text, onDone) {
    if (!text) { if (onDone) onDone(); return; }
    stopSpeaking();
    var gen = S.speakGen;
    if (S.serverTTS && !S.ttsBroken) speakServer(text, gen, onDone);
    else speakBrowser(text, gen, onDone);
  }

  // ---------- talking to the server ----------
  async function api(path, options) {
    var slow = setTimeout(function () { setStatus("थोड़ा रुकिए…"); }, 8000);
    try {
      var r = await fetch(path, options);
      var body = {};
      try { body = await r.json(); } catch (e) { body = {}; }
      return { status: r.status, body: body };
    } catch (e) {
      return { status: 0, body: { error: "network" } };
    } finally {
      clearTimeout(slow);
      setStatus("");
    }
  }
  function postJSON(path, data) {
    return api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
  }

  // ---------- rendering ----------
  function renderChecklist(list, container, compact) {
    clear(container);
    list.forEach(function (item) {
      var filled = item.status === "filled";
      var li = el("li", filled ? "filled" : "");
      if (compact) { li.textContent = (filled ? "✓ " : "") + item.label_hi; }
      else {
        li.appendChild(el("span", "", item.label_hi));
        li.appendChild(el("span", "val", filled ? labelValue(item) : (item.status === "skipped" ? "छोड़ा गया" : "—")));
      }
      container.appendChild(li);
    });
  }
  function listenAfter() {                     // after a spoken prompt, start listening by itself
    if (S.handsFree && S.hfActive) setTimeout(handsFreeListen, HF.startDelayMs);
  }
  function renderWelcome(v) {
    $("welcomeText").textContent = v.reply;
    show("S1"); speak(v.reply, listenAfter);
  }
  function renderQuestion(v) {
    $("question").textContent = v.reply;
    $("progress").textContent = v.step === "await_answer" && v.asked_count
      ? "सवाल " + v.asked_count + " / " + v.max_followups : "";
    $("typedBox").hidden = true; $("typedAnswer").value = "";
    renderChecklist(v.checklist, $("miniChecklist"), true);
    show("S5"); speak(v.reply, listenAfter);
  }
  function renderConfirm(v) {
    $("summary").textContent = v.reply;
    show("S6"); speak(v.speech || v.reply, listenAfter);
  }
  function addCard(parent, title, cite, text, url, linkText, collapse) {
    var c = el("div", "card");
    c.appendChild(el("h4", "", title));
    if (cite) c.appendChild(el("p", "cite", cite));
    if (text && collapse) {
      var d = el("details");
      d.appendChild(el("summary", "", "पाठ देखें"));
      d.appendChild(el("p", "excerpt", text));
      c.appendChild(d);
    } else if (text) c.appendChild(el("p", "", text));
    if (url) {
      var a = el("a", "", linkText || "खोलें");
      a.href = url; a.target = "_blank"; a.rel = "noopener";
      c.appendChild(a);
    }
    parent.appendChild(c);
  }
  function renderLaw(v) {
    var law = $("lawList"), ch = $("channelList"), pr = $("procList");
    clear(law); clear(ch); clear(pr);
    if (!v.law.length) law.appendChild(el("p", "hint", "पक्की जानकारी नहीं मिली।"));
    v.law.forEach(function (h) {
      addCard(law, h.title, h.source + (h.section ? ", धारा " + h.section : ""), h.text, h.url, "आधिकारिक स्रोत", true);
    });
    v.channels.forEach(function (c) { addCard(ch, c.name_hi, "", c.why_hi, c.url, "वेबसाइट खोलें"); });
    v.procedure.forEach(function (h) {
      addCard(pr, h.title, h.source + ", धारा " + h.section, h.text, h.url, "आधिकारिक स्रोत", true);
    });
    show("S7");
    speak(v.law.length
      ? "आपकी जानकारी पूरी हो गई। मुझे आपकी समस्या पर लागू प्रावधान मिले। नीचे शिकायत की जगह भी बताई गई है।"
      : "आपकी जानकारी पूरी हो गई। इस समस्या के लिए पक्का प्रावधान नहीं मिला। नीचे शिकायत की जगह देखें।");
  }
  async function loadDraft() {
    S.lastAction = loadDraft;
    setStatus("ड्राफ्ट बन रहा है…");
    var r = await postJSON("/draft", {
      session_id: S.sessionId, name: $("dName").value.trim(), address: $("dAddress").value.trim(),
      phone: $("dPhone").value.trim(), place: $("dPlace").value.trim()
    });
    if (r.status !== 200 || !r.body.ok) {
      return banner(r.body.reply || "ड्राफ्ट नहीं बन पाया। दोबारा कोशिश कीजिए।", loadDraft);
    }
    clearBanner();
    $("draftHi").value = r.body.draft.hindi;
    $("draftEn").value = r.body.draft.english;
    show("S8");
    if (!r.body.hindi_translated && r.body.draft.hindi) {
      banner("हिंदी अनुवाद नहीं हो पाया, इसलिए कुछ पंक्तियाँ अंग्रेज़ी में हैं। आप उन्हें बदल सकते हैं।", null, true);
    }
  }
  async function downloadPdf() {
    setStatus("PDF बन रही है…");
    try {
      var r = await fetch("/pdf", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ hindi: $("draftHi").value, english: $("draftEn").value }) });
      if (!r.ok) {
        var j = {};
        try { j = await r.json(); } catch (e) { j = {}; }
        return banner(j.reply || "PDF नहीं बन पाई।", downloadPdf);
      }
      var blob = await r.blob();
      var url = window.URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url; a.download = "dastavezvani-complaint.pdf";
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { window.URL.revokeObjectURL(url); }, 10000);
    } catch (e) {
      banner("इंटरनेट की दिक्कत। दोबारा कोशिश करें।", downloadPdf);
    } finally { setStatus(""); }
  }
  function toggleListen() {
    if (S.reading) { stopSpeaking(); S.reading = false; $("listen").textContent = "🔊 सुनाओ"; return; }
    var text = $("draftHi").value.replace(/_{2,}/g, " खाली स्थान ").replace(/\n+/g, "। ");
    S.reading = true; $("listen").textContent = "⏹ रोकें";
    speak(text, function () { S.reading = false; $("listen").textContent = "🔊 सुनाओ"; });
  }
  function renderGuide(v) {
    stopSpeaking(); S.reading = false; $("listen").textContent = "🔊 सुनाओ";
    var ol = $("guideSteps");
    clear(ol);
    (v.channels || []).forEach(function (c) { ol.appendChild(el("li", "", c.name_hi + ": " + c.why_hi)); });
    ol.appendChild(el("li", "", "बिल, रसीद, स्क्रीनशॉट और ऑर्डर की जानकारी साथ रखें।"));
    show("S9");
  }

  // ---------- routing: which screen for which agent step ----------
  function route(v) {
    var prev = S.prevStep;
    S.view = v; S.prevStep = v.step; S.sessionId = v.session_id;
    try { sessionStorage.setItem("dv_session", v.session_id); } catch (e) { /* private mode */ }
    clearTimeout(S.checklistTimer);
    clearBanner();

    var next;
    if (v.step === "await_story") return renderWelcome(v);
    if (v.step === "await_answer" || v.step === "await_wrong_field") next = function () { renderQuestion(v); };
    else if (v.step === "await_confirm") next = function () { renderConfirm(v); };
    else if (v.step === "done") return renderLaw(v);
    else if (v.step === "done_out_of_scope") {
      $("oosMsg").textContent = v.reply; show("SX"); return speak(v.reply);
    } else return renderWelcome(v);

    if (prev === "await_story") {           // first story just understood: show what we caught
      renderChecklist(v.checklist, $("checklist"), false);
      show("S4");
      S.next = next;
      S.checklistTimer = setTimeout(next, 2500);
    } else next();
  }

  async function checkHealth() {
    var r = await api("/health");
    if (r.status !== 200 || !r.body) return;
    S.serverTTS = !!r.body.tts_available;
    if (r.body.gemini_key_set === false) {
      var n = $("keyNotice");
      n.textContent = "Gemini API key सेट नहीं है, इसलिए बोलकर समझने की सुविधा बंद है। "
        + "Gemini API key is not set: add GEMINI_API_KEY to .env and restart (see README).";
      n.hidden = false;
    }
  }
  async function newSession() {
    var r = await api("/session", { method: "POST" });
    if (r.status !== 200 || !r.body.ok) return banner("सर्वर से जुड़ नहीं पाए।", newSession);
    S.prevStep = "await_story";
    route(r.body);
  }

  // ---------- sending to the agent ----------
  function handleTurn(r) {
    if (r.status === 404) {
      banner("सत्र समाप्त हो गया। नई शिकायत शुरू करें।", null);
      return newSession();
    }
    if (r.status !== 200 || !r.body.ok) {
      return banner(r.body.reply || "इंटरनेट या सर्वर की दिक्कत। थोड़ा रुकिए।",
                    r.body.error === "key_not_set" ? null : S.lastAction);
    }
    route(r.body);
  }
  function stopAll() {                        // user acted: stop talking and listening
    stopSpeaking();
    if (S.hf && S.hf.cancel) S.hf.cancel();
  }
  async function submitText(text) {
    stopAll();
    S.lastAction = function () { submitText(text); };
    setStatus("समझ रहा हूँ…");
    S.busy = true;
    try { handleTurn(await postJSON("/answer", { session_id: S.sessionId, text: text })); }
    finally { S.busy = false; }
  }

  // ---------- microphone ----------
  function pickMime() {
    if (typeof MediaRecorder === "undefined" || !MediaRecorder.isTypeSupported) return "";
    var c = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"];
    for (var i = 0; i < c.length; i++) if (MediaRecorder.isTypeSupported(c[i])) return c[i];
    return "";
  }
  function extFor(mime) { return /mp4/.test(mime) ? "m4a" : /ogg/.test(mime) ? "ogg" : "webm"; }
  function getMic() {
    return navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  }
  function makeAnalyser(rec, stream) {
    try {
      var AC = window.AudioContext || window.webkitAudioContext;
      rec.ctx = new AC();
      rec.analyser = rec.ctx.createAnalyser();
      rec.analyser.fftSize = 1024;
      rec.ctx.createMediaStreamSource(stream).connect(rec.analyser);
    } catch (e) { rec.analyser = null; }
  }
  function releaseStream(rec) {
    clearInterval(rec.tick); clearInterval(rec.timer);
    if (rec.raf) cancelAnimationFrame(rec.raf);
    rec.stream.getTracks().forEach(function (t) { t.stop(); });
    if (rec.ctx && rec.ctx.close) { try { rec.ctx.close(); } catch (e) { /* ignore */ } }
  }

  // ---- hands-free: listen, detect speech and silence, send ----
  function setListening(on) {
    S.listening = on;
    $("listenBar").hidden = !on;
    ["micStart", "micAnswer"].forEach(function (id) { $(id).classList.toggle("listening", on); });
    if (!on) $("level").style.width = "0";
  }
  function hfRecord(maxSec) {
    return new Promise(async function (resolve) {
      var stream;
      try { stream = await getMic(); } catch (e) { return resolve({ error: "mic" }); }
      var mime = pickMime(), recorder;
      try { recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined); }
      catch (e) { stream.getTracks().forEach(function (t) { t.stop(); }); return resolve({ error: "recorder" }); }

      var rec = { stream: stream, recorder: recorder, chunks: [], mime: recorder.mimeType || mime,
                  heard: false, cancelled: false };
      S.hf = rec;
      setListening(true);
      recorder.ondataavailable = function (e) { if (e.data && e.data.size) rec.chunks.push(e.data); };
      makeAnalyser(rec, stream);

      var data = rec.analyser ? new Uint8Array(rec.analyser.fftSize) : null;
      var frames = 0, noise = 0, threshold = 0.03, speechFrames = 0, lastLoud = 0, startedAt = Date.now(), done = false;

      function finish() {
        if (done) return;
        done = true;
        clearInterval(rec.timer);
        recorder.onstop = function () {
          releaseStream(rec);
          if (S.hf === rec) S.hf = null;
          setListening(false);
          resolve({ blob: new Blob(rec.chunks, { type: rec.mime || "audio/webm" }), mime: rec.mime,
                    heard: rec.heard, cancelled: rec.cancelled });
        };
        if (recorder.state !== "inactive") recorder.stop(); else recorder.onstop();
      }
      rec.cancel = function () { rec.cancelled = true; finish(); };
      rec.finishNow = finish;

      recorder.start();
      rec.timer = setInterval(function () {
        var rms = 0;
        if (data) {
          rec.analyser.getByteTimeDomainData(data);
          var sum = 0;
          for (var i = 0; i < data.length; i++) { var d = (data[i] - 128) / 128; sum += d * d; }
          rms = Math.sqrt(sum / data.length);
        } else rms = 1;                          // no analyser: cannot detect, so rely on the time limit
        $("level").style.width = Math.min(100, rms * 400) + "%";
        frames++;
        if (data && frames <= HF.calibrateFrames) {         // measure the room's background noise
          noise += rms;
          if (frames === HF.calibrateFrames) threshold = Math.min(0.08, Math.max(0.03, (noise / frames) * 3));
          return;
        }
        var now = Date.now();
        if (rms > threshold) { speechFrames++; lastLoud = now; if (speechFrames >= HF.minSpeechFrames) rec.heard = true; }
        else if (!rec.heard) speechFrames = 0;
        if (rec.heard && now - lastLoud > HF.silenceMs) return finish();
        if (!rec.heard && now - startedAt > HF.noSpeechMs) return finish();
        if (now - startedAt > maxSec * 1000) finish();
      }, HF.frameMs);
    });
  }

  async function handsFreeListen() {
    if (!S.handsFree || !S.hfActive || S.listening || S.busy || !S.view) return;
    var step = S.view.step;
    if (["await_story", "await_answer", "await_wrong_field", "await_confirm"].indexOf(step) < 0) return;
    var res = await hfRecord(step === "await_story" ? HF.storyMax : HF.followMax);
    if (res.error) {
      S.hfActive = false;
      banner("माइक की अनुमति दें, या टाइप करके बताइए।", null);
      return;
    }
    if (res.cancelled) return;
    if (!res.heard) {                         // nothing said
      S.hfMisses++;
      if (S.hfMisses >= 2) {
        S.hfMisses = 0;
        return banner("आवाज़ नहीं आई। 🎤 दबाकर बोलिए, या टाइप कीजिए।", null, true);
      }
      return handsFreeListen();
    }
    S.hfMisses = 0;
    sendHandsFree(res);
  }

  async function sendHandsFree(res) {
    S.busy = true;
    S.lastAction = function () { sendHandsFree(res); };
    setStatus("समझ रहा हूँ…");
    try {
      var fd = new FormData();
      fd.append("file", res.blob, "clip." + extFor(res.mime || ""));
      var r = await api("/audio?session_id=" + encodeURIComponent(S.sessionId), { method: "POST", body: fd });
      if (r.status === 404) { banner("सत्र समाप्त हो गया। नई शिकायत शुरू करें।", null); return newSession(); }
      if (r.body && r.body.error === "no_speech") {
        banner(r.body.reply, null, true);
        if (r.body.offer_typed_input) return openTyped(S.recordFrom, "आप चाहें तो टाइप करके बताइए।");
        S.busy = false;
        return setTimeout(handsFreeListen, 500);
      }
      if (r.status !== 200 || !r.body.ok) {
        return banner(r.body.reply || "इंटरनेट या सर्वर की दिक्कत। थोड़ा रुकिए।",
                      r.body.error === "key_not_set" ? null : S.lastAction);
      }
      showHeard(r.body.transcript || "", r.body.low_confidence);
      route(r.body);
    } finally { S.busy = false; }
  }

  // mic buttons: hands-free listening, or the manual tap-to-talk screen
  function startVoice(from) {
    S.recordFrom = from;
    clearBanner();
    if (S.handsFree) {
      if (S.listening && S.hf && S.hf.finishNow) return S.hf.finishNow();   // tap again = I'm done
      S.hfActive = true; S.hfMisses = 0;
      stopSpeaking();
      return handsFreeListen();
    }
    startRecording(from);
  }

  // ---- manual tap-to-talk (hands-free off) ----
  function drawWave() {
    var r = S.rec;
    if (!r) return;
    var canvas = $("wave"), ctx = canvas.getContext && canvas.getContext("2d");
    if (ctx && r.analyser) {
      var data = new Uint8Array(r.analyser.fftSize);
      r.analyser.getByteTimeDomainData(data);
      var w = canvas.width, h = canvas.height, bars = 48, step = Math.floor(data.length / bars);
      ctx.clearRect(0, 0, w, h);
      ctx.fillStyle = "#0b5d3b";
      for (var i = 0; i < bars; i++) {
        var peak = 0;
        for (var j = 0; j < step; j++) peak = Math.max(peak, Math.abs(data[i * step + j] - 128));
        var bh = Math.max(4, (peak / 128) * h);
        ctx.fillRect(i * (w / bars) + 2, (h - bh) / 2, w / bars - 4, bh);
      }
    }
    r.raf = requestAnimationFrame(drawWave);
  }
  async function startRecording(from) {
    S.recordFrom = from;
    stopSpeaking();
    clearBanner();
    var stream;
    try { stream = await getMic(); }
    catch (e) { banner("माइक की अनुमति दें, या टाइप करके बताइए।", null); return openTyped(from); }
    var mime = pickMime(), recorder;
    try { recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined); }
    catch (e) { stream.getTracks().forEach(function (t) { t.stop(); }); banner("इस फ़ोन पर रिकॉर्डिंग नहीं चल रही। टाइप करके बताइए।", null); return openTyped(from); }

    var rec = { stream: stream, recorder: recorder, chunks: [], mime: recorder.mimeType || mime, cancelled: false, left: MAX_SECONDS };
    S.rec = rec;
    recorder.ondataavailable = function (e) { if (e.data && e.data.size) rec.chunks.push(e.data); };
    recorder.onstop = function () { finishRecording(rec); };
    makeAnalyser(rec, stream);
    recorder.start();
    $("timer").textContent = String(rec.left);
    rec.tick = setInterval(function () {
      rec.left -= 1;
      $("timer").textContent = String(Math.max(rec.left, 0));
      if (rec.left <= 0) stopRecording();
    }, 1000);
    show("S2");
    drawWave();
  }
  function stopRecording() {
    var rec = S.rec;
    if (rec && rec.recorder.state !== "inactive") rec.recorder.stop();
  }
  function cancelRecording() {
    var rec = S.rec;
    if (!rec) return show(S.recordFrom);
    rec.cancelled = true;
    if (rec.recorder.state !== "inactive") rec.recorder.stop();
    show(S.recordFrom);
  }
  async function finishRecording(rec) {
    releaseStream(rec);
    if (S.rec === rec) S.rec = null;
    if (rec.cancelled) return;
    var blob = new Blob(rec.chunks, { type: rec.mime || "audio/webm" });
    S.lastAction = function () { uploadAudio(blob, rec.mime); };
    uploadAudio(blob, rec.mime);
  }
  async function uploadAudio(blob, mime) {
    setStatus("समझ रहा हूँ…");
    var fd = new FormData();
    fd.append("file", blob, "clip." + extFor(mime || ""));
    var r = await api("/audio?session_id=" + encodeURIComponent(S.sessionId) + "&transcribe_only=true",
                      { method: "POST", body: fd });
    if (r.status === 404) { banner("सत्र समाप्त हो गया। नई शिकायत शुरू करें।", null); return newSession(); }
    if (r.body && r.body.error === "no_speech") {
      show(S.recordFrom);
      banner(r.body.reply, null);
      if (r.body.offer_typed_input) openTyped(S.recordFrom, "आप चाहें तो टाइप करके बताइए।");
      return;
    }
    if (r.status !== 200 || !r.body.ok) {
      show(S.recordFrom);
      return banner(r.body.reply || "इंटरनेट या सर्वर की दिक्कत। थोड़ा रुकिए।",
                    r.body.error === "key_not_set" ? null : S.lastAction);
    }
    openTranscript(r.body.transcript, r.body.low_confidence);
  }

  // ---------- transcript / typed input (S3) ----------
  function openTranscript(text, lowConf) {
    stopAll();
    $("transcriptBox").value = text || "";
    $("lowConf").hidden = !lowConf;
    show("S3");
  }
  function openTyped(from, note) {
    S.recordFrom = from;
    S.hfActive = false;
    if (note) banner(note, null, true);
    openTranscript("", false);
  }

  // ---------- buttons ----------
  function setHandsFree(on) {
    S.handsFree = on;
    if (!on) { S.hfActive = false; stopAll(); }
    var b = $("hfToggle");
    b.setAttribute("aria-pressed", on ? "true" : "false");
    b.textContent = on ? "🎙 हैंड्स-फ्री: चालू" : "🎙 हैंड्स-फ्री: बंद";
  }
  function bind() {
    $("hfToggle").onclick = function () { setHandsFree(!S.handsFree); };
    $("stopListen").onclick = function () { S.hfActive = false; stopAll(); };
    $("micStart").onclick = function () { startVoice("S1"); };
    $("micAnswer").onclick = function () { startVoice("S5"); };
    $("micConfirm").onclick = function () { startVoice("S6"); };
    $("typeStart").onclick = function () { openTyped("S1"); };
    $("stopRec").onclick = stopRecording;
    $("cancelRec").onclick = cancelRecording;
    $("reRecord").onclick = function () { startRecording(S.recordFrom); };
    $("sendTranscript").onclick = function () {
      var t = $("transcriptBox").value.trim();
      if (!t) return banner("कुछ बोलिए या लिखिए।", null, true);
      clearBanner(); submitText(t);
    };
    $("toNext").onclick = function () { clearTimeout(S.checklistTimer); if (S.next) S.next(); };
    $("typeAnswer").onclick = function () { S.hfActive = false; stopAll(); $("typedBox").hidden = false; $("typedAnswer").focus(); };
    $("sendTyped").onclick = function () {
      var t = $("typedAnswer").value.trim();
      if (t) { clearBanner(); submitText(t); }
    };
    $("skip").onclick = function () { clearBanner(); submitText("chhodein"); };
    $("replay").onclick = function () { stopAll(); speak($("question").textContent, listenAfter); };
    $("yes").onclick = function () { clearBanner(); submitText("haan"); };
    $("no").onclick = function () { clearBanner(); submitText("nahi"); };
    $("replay2").onclick = function () { stopAll(); speak((S.view && S.view.speech) || $("summary").textContent, listenAfter); };
    $("toDraft").onclick = loadDraft;
    $("updateDraft").onclick = loadDraft;
    $("pdfBtn").onclick = downloadPdf;
    $("listen").onclick = toggleListen;
    $("toGuide").onclick = function () { renderGuide(S.view); };
    $("newComplaint").onclick = resetAll;
    $("newComplaint2").onclick = resetAll;
  }

  function resetAll() {
    stopAll();
    try { sessionStorage.removeItem("dv_session"); } catch (e) { /* ignore */ }
    clearBanner();
    $("heard").hidden = true;
    return newSession();
  }

  // ---------- start ----------
  async function init() {
    bind();
    if ("speechSynthesis" in window) {
      pickVoice();
      window.speechSynthesis.onvoiceschanged = pickVoice;
    }
    await checkHealth();
    var id = null;
    try { id = sessionStorage.getItem("dv_session"); } catch (e) { /* ignore */ }
    if (id) {                                   // resume where the user left off
      var r = await api("/session/" + encodeURIComponent(id));
      if (r.status === 200 && r.body.ok) { S.prevStep = r.body.step; return route(r.body); }
    }
    await newSession();
  }

  window.addEventListener("DOMContentLoaded", init);
  window.__dv = { S: S, HF: HF, route: route };      // handy for debugging in the browser console
})();
