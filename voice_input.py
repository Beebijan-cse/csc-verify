"""Browser-native bidirectional Web Speech API voice input for CSC Verify.

Uses Streamlit's bidirectional v2 component API (st.components.v2.component) so
recognized speech transfers directly from the browser microphone into Python
st.session_state without copy-pasting, using zero paid or external AI APIs.

Honest capability notes:
- Actual speech recognition relies on the visitor's browser Web Speech API
  (window.SpeechRecognition or window.webkitSpeechRecognition) and OS/browser
  speech engine support for each BCP-47 language tag.
- Unsupported browsers (or denied microphone permissions / unsupported language
  codes) are detected and surfaced to the operator with immediate manual fallback.
- Recognized transcripts are always editable and require explicit operator
  confirmation before verification.
"""

from datetime import datetime
import re
import streamlit as st

SUPPORTED_VOICE_LANGUAGES = [
    {"label": "English (India) [en-IN]", "code": "en-IN", "region": "India"},
    {"label": "Kannada — ಕನ್ನಡ [kn-IN]", "code": "kn-IN", "region": "India"},
    {"label": "Hindi — हिन्दी [hi-IN]", "code": "hi-IN", "region": "India"},
    {"label": "Telugu — తెలుగు [te-IN]", "code": "te-IN", "region": "India"},
    {"label": "Tamil — தமிழ் [ta-IN]", "code": "ta-IN", "region": "India"},
    {"label": "Malayalam — മലയാളം [ml-IN]", "code": "ml-IN", "region": "India"},
    {"label": "Marathi — मराठी [mr-IN]", "code": "mr-IN", "region": "India"},
    {"label": "Bengali — বাংলা [bn-IN]", "code": "bn-IN", "region": "India"},
    {"label": "Gujarati — ગુજરાતી [gu-IN]", "code": "gu-IN", "region": "India"},
    {"label": "Punjabi — ਪੰਜਾਬੀ [pa-Guru-IN]", "code": "pa-Guru-IN", "region": "India"},
    {"label": "Urdu — اردو (India) [ur-IN]", "code": "ur-IN", "region": "India"},
    {"label": "Nepali — नेपाली [ne-NP]", "code": "ne-NP", "region": "India/Regional"},
    {"label": "Odia — ଓଡ଼ିଆ [or-IN] (browser support varies)", "code": "or-IN", "region": "India"},
    {"label": "Assamese — অসমীয়া [as-IN] (browser support varies)", "code": "as-IN", "region": "India"},
    {"label": "English (US) [en-US]", "code": "en-US", "region": "International"},
    {"label": "English (UK) [en-GB]", "code": "en-GB", "region": "International"},
    {"label": "Arabic — العربية [ar-SA]", "code": "ar-SA", "region": "International"},
    {"label": "French — Français [fr-FR]", "code": "fr-FR", "region": "International"},
    {"label": "German — Deutsch [de-DE]", "code": "de-DE", "region": "International"},
    {"label": "Spanish — Español [es-ES]", "code": "es-ES", "region": "International"},
    {"label": "Japanese — 日本語 [ja-JP]", "code": "ja-JP", "region": "International"},
    {"label": "Chinese (Mandarin) — 中文 [zh-CN]", "code": "zh-CN", "region": "International"},
]

DICTATION_MODES = {
    "full": "Full applicant details (Name, DOB, Address)",
    "name": "Applicant name only",
    "dob": "Date of birth only",
    "address": "Address only",
}

_DATE_TEXT_FORMATS = (
    "%Y-%m-%d",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%Y/%m/%d",
    "%d %B %Y",
    "%d %b %Y",
    "%B %d %Y",
    "%b %d %Y",
    "%d %B, %Y",
    "%B %d, %Y",
)

_VOICE_HTML = """
<div class="csc-voice-box">
  <div class="csc-voice-header">
    <div>
      <div class="csc-voice-title">Browser Microphone Dictation</div>
      <div class="csc-voice-lang" id="langInfo">Selected language: English (India)</div>
    </div>
    <span class="csc-voice-pill" id="supportBadge">Checking browser...</span>
  </div>
  <div class="csc-voice-actions">
    <button type="button" id="startBtn" class="csc-btn-start">Start Speaking</button>
    <button type="button" id="stopBtn" class="csc-btn-stop" disabled>Stop</button>
  </div>
  <div class="csc-voice-status" id="statusMsg">
    Click Start Speaking and allow microphone permission when your browser prompts.
  </div>
  <div class="csc-voice-live" id="livePreview" aria-live="polite"></div>
</div>
"""

_VOICE_CSS = """
.csc-voice-box {
  background: #FFFFFF;
  border: 1px solid #CBD5E1;
  border-radius: 12px;
  padding: 1rem 1.1rem;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  color: #202B3C;
}
.csc-voice-header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 0.75rem;
}
.csc-voice-title {
  font-size: 1rem;
  font-weight: 700;
  color: #173B63;
}
.csc-voice-lang {
  font-size: 0.88rem;
  color: #475467;
  margin-top: 0.15rem;
}
.csc-voice-pill {
  font-size: 0.78rem;
  font-weight: 700;
  padding: 0.22rem 0.65rem;
  border-radius: 999px;
  background: #EAF2FB;
  color: #173B63;
  border: 1px solid #B8D4F2;
}
.csc-voice-pill.unsupported {
  background: #FDEDEC;
  color: #C74747;
  border-color: #F5B7B1;
}
.csc-voice-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
  margin-bottom: 0.65rem;
}
.csc-btn-start, .csc-btn-stop {
  min-height: 44px;
  padding: 0.55rem 1.15rem;
  border-radius: 10px;
  border: none;
  font-size: 0.95rem;
  font-weight: 600;
  cursor: pointer;
}
.csc-btn-start {
  background: #2563A6;
  color: #FFFFFF;
}
.csc-btn-stop {
  background: #C74747;
  color: #FFFFFF;
}
.csc-btn-start:disabled, .csc-btn-stop:disabled {
  opacity: 0.48;
  cursor: not-allowed;
}
.csc-voice-status {
  font-size: 0.9rem;
  color: #202B3C;
  margin-bottom: 0.5rem;
}
.csc-voice-live {
  background: #F8FAFC;
  border: 1px solid #E2E8F0;
  border-radius: 8px;
  padding: 0.65rem 0.8rem;
  min-height: 42px;
  font-size: 0.94rem;
  color: #202B3C;
  word-break: break-word;
}
"""

_VOICE_JS = """
export default function(component) {
  const { data, setTriggerValue, parentElement } = component;
  const startBtn = parentElement.querySelector('#startBtn');
  const stopBtn = parentElement.querySelector('#stopBtn');
  const statusMsg = parentElement.querySelector('#statusMsg');
  const livePreview = parentElement.querySelector('#livePreview');
  const langInfo = parentElement.querySelector('#langInfo');
  const supportBadge = parentElement.querySelector('#supportBadge');

  const cfg = parentElement.__cscVoiceCfg || {
    lang: 'en-IN',
    langLabel: 'English (India) [en-IN]',
    mode: 'full',
    recognition: null,
    listening: false,
    committed: '',
    lastPayloadSent: false,
    initialized: false,
  };

  cfg.lang = (data && data.lang) ? data.lang : 'en-IN';
  cfg.langLabel = (data && data.langLabel) ? data.langLabel : cfg.lang;
  cfg.mode = (data && data.mode) ? data.mode : 'full';
  parentElement.__cscVoiceCfg = cfg;

  langInfo.textContent = 'Selected language: ' + cfg.langLabel + ' | Mode: ' + cfg.mode;

  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

  if (cfg.initialized) {
    return;
  }
  cfg.initialized = true;

  if (!window.isSecureContext) {
    supportBadge.textContent = 'HTTPS or localhost required';
    supportBadge.classList.add('unsupported');
    startBtn.disabled = true;
    stopBtn.disabled = true;
    statusMsg.textContent =
      'Browser microphone speech recognition requires HTTPS or http://localhost. Open over localhost/HTTPS or type manually below.';
    setTriggerValue('speech', {
      id: Date.now(),
      status: 'unsupported',
      lang: cfg.lang,
      mode: cfg.mode,
      transcript: '',
      error: 'insecure-context',
      message: 'Voice input requires HTTPS or http://localhost. Use manual typing below.',
    });
    return;
  }

  if (!SpeechRecognition) {
    supportBadge.textContent = 'Speech API unavailable';
    supportBadge.classList.add('unsupported');
    startBtn.disabled = true;
    stopBtn.disabled = true;
    statusMsg.textContent =
      'This browser does not support Web Speech API. Please use manual typing below or open in Chrome/Edge.';
    setTriggerValue('speech', {
      id: Date.now(),
      status: 'unsupported',
      lang: cfg.lang,
      mode: cfg.mode,
      transcript: '',
      error: 'unsupported-browser',
      message: 'Web Speech API is not supported in this browser. Use manual input below.',
    });
    return;
  }

  supportBadge.textContent = 'Web Speech Ready';

  function emitSpeech(payload) {
    setTriggerValue('speech', Object.assign({
      id: Date.now(),
      lang: cfg.lang,
      mode: cfg.mode,
    }, payload));
  }

  startBtn.addEventListener('click', () => {
    if (cfg.listening) {
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.lang = cfg.lang;
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.maxAlternatives = 1;
    cfg.recognition = recognition;
    cfg.committed = '';
    cfg.lastPayloadSent = false;

    recognition.onstart = () => {
      cfg.listening = true;
      startBtn.disabled = true;
      stopBtn.disabled = false;
      statusMsg.textContent = 'Listening in ' + cfg.langLabel + '... speak clearly (or click Stop).';
      livePreview.textContent = '';
    };

    recognition.onresult = (event) => {
      let fullText = '';
      let finalText = '';
      for (let i = 0; i < event.results.length; i++) {
        const piece = event.results[i][0].transcript;
        fullText += piece + ' ';
        if (event.results[i].isFinal) {
          finalText += piece + ' ';
        }
      }
      if (finalText.trim()) {
        cfg.committed = finalText.trim();
      }
      livePreview.textContent = fullText.trim();
    };

    recognition.onerror = (event) => {
      cfg.listening = false;
      startBtn.disabled = false;
      stopBtn.disabled = true;
      const err = event.error || 'unknown';
      let msg = 'Speech recognition error (' + err + '). You can type manually below.';
      if (err === 'not-allowed' || err === 'service-not-allowed') {
        msg = 'Microphone permission denied. Allow microphone access in your browser or use manual typing below.';
      } else if (err === 'language-not-supported') {
        msg = 'Selected language (' + cfg.lang + ') is not supported by this browser speech engine. Choose another language or type manually.';
      } else if (err === 'audio-capture') {
        msg = 'No working microphone device was detected. Connect a microphone or type manually below.';
      } else if (err === 'no-speech') {
        msg = 'No speech was detected. Try speaking closer to the microphone or type manually.';
      } else if (err === 'network') {
        msg = 'Browser speech recognition could not reach its speech service (network error). Ensure Chrome/Edge has internet access, use http://localhost or HTTPS, or type manually below.';
      }
      statusMsg.textContent = msg;
      emitSpeech({
        status: 'error',
        transcript: '',
        error: err,
        message: msg,
      });
    };

    recognition.onend = () => {
      cfg.listening = false;
      startBtn.disabled = false;
      stopBtn.disabled = true;
      const finalTranscript = (livePreview.textContent || cfg.committed || '').trim();
      if (finalTranscript && !cfg.lastPayloadSent) {
        cfg.lastPayloadSent = true;
        statusMsg.textContent = 'Transcript captured and transferred to Streamlit for review.';
        emitSpeech({
          status: 'recognized',
          transcript: finalTranscript,
          error: '',
          message: '',
        });
      }
    };

    try {
      recognition.start();
    } catch (err) {
      cfg.listening = false;
      startBtn.disabled = false;
      stopBtn.disabled = true;
      const msg = 'Could not start microphone: ' + (err && err.message ? err.message : String(err));
      statusMsg.textContent = msg;
      emitSpeech({
        status: 'error',
        transcript: '',
        error: 'start-failed',
        message: msg,
      });
    }
  });

  stopBtn.addEventListener('click', () => {
    if (cfg.recognition && cfg.listening) {
      cfg.recognition.stop();
    }
  });

  return () => {
    if (
      cfg.recognition &&
      cfg.listening &&
      parentElement.host &&
      !parentElement.host.isConnected
    ) {
      try {
        cfg.recognition.abort();
      } catch (e) {}
      cfg.listening = false;
    }
  };
}
"""

_VOICE_COMPONENT = st.components.v2.component(
    "csc_verify_voice_capture",
    html=_VOICE_HTML,
    css=_VOICE_CSS,
    js=_VOICE_JS,
)


def _noop():
    return None


def get_language_options():
    """Return all configured language entries."""
    return list(SUPPORTED_VOICE_LANGUAGES)


def _normalize_spoken_date(raw_date):
    """Parse common spoken or written date formats into YYYY-MM-DD when unambiguous."""
    if not raw_date:
        return ""
    cleaned = " ".join(str(raw_date).strip().split())
    cleaned = re.sub(r"\b(\d{1,2})(st|nd|rd|th)\b", r"\1", cleaned, flags=re.IGNORECASE)
    for fmt in _DATE_TEXT_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return cleaned


def parse_transcript_to_applicant_details(transcript, mode="full"):
    """Extract structured applicant fields deterministically from a transcript.

    Preserves original script characters and never invents missing values.
    """
    text = " ".join((transcript or "").strip().split())
    if not text:
        return {}

    if mode == "name":
        cleaned = re.sub(
            r"^(?:my name is|applicant name is|name is|name|naam|ಹೆಸರು|नाम)\s*[:\-]?\s*",
            "",
            text,
            flags=re.IGNORECASE,
        ).strip()
        return {"name": cleaned or text}

    if mode == "dob":
        cleaned = re.sub(
            r"^(?:date of birth is|date of birth|birth date|dob|born on|ಜನ್ಮ ದಿನಾಂಕ|जन्म तिथि)\s*[:\-]?\s*",
            "",
            text,
            flags=re.IGNORECASE,
        ).strip()
        return {"dob": _normalize_spoken_date(cleaned or text)}

    if mode == "address":
        cleaned = re.sub(
            r"^(?:my address is|address is|address|residing at|lives at|ವಿಳಾಸ|पता)\s*[:\-]?\s*",
            "",
            text,
            flags=re.IGNORECASE,
        ).strip()
        return {"address": cleaned or text}

    # Full-sentence deterministic extraction using multilingual field keywords.
    extracted = {}
    label_pattern = re.compile(
        r"(?:^|(?<=\s))(applicant\s+name|my\s+name\s+is|name|naam|ಹೆಸರು|नाम|"
        r"date\s+of\s+birth|birth\s+date|dob|born\s+on|ಜನ್ಮ\s+ದಿನಾಂಕ|जन्म\s+तिथि|"
        r"address|residing\s+at|lives\s+at|ವಿಳಾಸ|पता|"
        r"phone|mobile)(?=\s|[:\-]|$)\s*[:\-]?\s*",
        flags=re.IGNORECASE,
    )
    matches = list(label_pattern.finditer(text))

    if not matches:
        # Also look for standalone ISO/slash date and strip it into dob if found.
        date_match = re.search(
            r"\b(\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{4})\b", text
        )
        if date_match:
            extracted["dob"] = _normalize_spoken_date(date_match.group(1))
            remaining = (text[: date_match.start()] + " " + text[date_match.end() :]).strip(" ,.-")
            if remaining:
                extracted["name"] = remaining
        else:
            extracted["name"] = text
        return extracted

    for idx, match in enumerate(matches):
        key_raw = match.group(1).lower()
        val_start = match.end()
        val_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        value = text[val_start:val_end].strip(" ,.;:-")
        if not value:
            continue

        if any(tok in key_raw for tok in ("name", "naam", "ಹೆಸರು", "नाम")):
            extracted["name"] = value
        elif any(tok in key_raw for tok in ("dob", "birth", "born", "ಜನ್ಮ", "जन्म")):
            extracted["dob"] = _normalize_spoken_date(value)
        elif any(tok in key_raw for tok in ("address", "residing", "lives", "ವಿಳಾಸ", "पता")):
            extracted["address"] = value
        elif "phone" in key_raw or "mobile" in key_raw:
            extracted["phone"] = value

    return extracted


def render_voice_capture(lang_code, lang_label, mode="full"):
    """Mount the bidirectional voice widget and return any new speech payload."""
    result = _VOICE_COMPONENT(
        key="csc_voice_capture_widget",
        data={"lang": lang_code, "langLabel": lang_label, "mode": mode},
        on_speech_change=_noop,
    )
    return getattr(result, "speech", None)
