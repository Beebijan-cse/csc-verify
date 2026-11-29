"""Browser-native Web Speech API helper for CSC Verify.

Provides a lightweight, zero-API-cost browser speech dictation widget using the
Web Speech API (SpeechRecognition / webkitSpeechRecognition) alongside clear
permission handling, editable transcript output, and manual typing fallback.

Limitation:
Streamlit's built-in HTML component runs inside a sandboxed iframe and does not
push live JavaScript transcripts directly into Python st.session_state without a
custom compiled bidirectional component. Operators can dictate, edit the text,
copy it, and paste or type directly into the manual application fields. Speech
never auto-submits or auto-verifies an application.
"""

import streamlit as st
import streamlit.components.v1 as components

VOICE_SUPPORT_NOTICE = (
    "Browser voice dictation uses the Web Speech API when supported by your browser "
    "(for example Chrome or Edge) and requires microphone permission. Captured text "
    "stays editable and never auto-submits or auto-verifies. Because Streamlit's "
    "built-in HTML widget cannot write directly into Python form fields without a "
    "custom frontend package, copy or type the final details into the form below."
)


def render_voice_helper():
    """Render an optional browser-native Web Speech API dictation helper."""
    st.caption(VOICE_SUPPORT_NOTICE)
    html_widget = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="utf-8" />
      <style>
        body {
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          margin: 0;
          padding: 0.75rem;
          background: #F8FAFC;
          color: #202B3C;
        }
        .box {
          background: #FFFFFF;
          border: 1px solid #D9E2EC;
          border-radius: 10px;
          padding: 0.85rem;
        }
        .row {
          display: flex;
          flex-wrap: wrap;
          gap: 0.5rem;
          align-items: center;
          margin-bottom: 0.6rem;
        }
        button {
          border: none;
          border-radius: 8px;
          padding: 0.5rem 0.9rem;
          font-size: 0.9rem;
          font-weight: 600;
          cursor: pointer;
        }
        .btn-start { background: #2563A6; color: #FFFFFF; }
        .btn-stop { background: #C74747; color: #FFFFFF; }
        .btn-copy { background: #173B63; color: #FFFFFF; }
        button:disabled { opacity: 0.5; cursor: not-allowed; }
        .status { font-size: 0.85rem; color: #475467; }
        textarea {
          width: 100%;
          box-sizing: border-box;
          min-height: 76px;
          border: 1px solid #CBD5E1;
          border-radius: 8px;
          padding: 0.55rem;
          font-size: 0.92rem;
          font-family: inherit;
          color: #202B3C;
        }
      </style>
    </head>
    <body>
      <div class="box">
        <div class="row">
          <button id="startBtn" class="btn-start" type="button">Start Microphone</button>
          <button id="stopBtn" class="btn-stop" type="button" disabled>Stop</button>
          <button id="copyBtn" class="btn-copy" type="button">Copy Text</button>
          <span id="statusText" class="status">Checking browser speech support...</span>
        </div>
        <textarea id="transcriptBox" placeholder="Recognized speech will appear here. You can edit it freely before copying into the manual form."></textarea>
      </div>
      <script>
        (function () {
          const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
          const startBtn = document.getElementById("startBtn");
          const stopBtn = document.getElementById("stopBtn");
          const copyBtn = document.getElementById("copyBtn");
          const statusText = document.getElementById("statusText");
          const box = document.getElementById("transcriptBox");

          if (!SpeechRecognition) {
            startBtn.disabled = true;
            stopBtn.disabled = true;
            statusText.textContent = "Web Speech API is not supported in this browser. Please type manually below.";
          } else {
            statusText.textContent = "Ready. Click Start Microphone and allow access when prompted.";
            const recognition = new SpeechRecognition();
            recognition.lang = "en-IN";
            recognition.interimResults = true;
            recognition.continuous = false;

            let committed = "";

            recognition.onstart = function () {
              startBtn.disabled = true;
              stopBtn.disabled = false;
              statusText.textContent = "Listening... speak clearly.";
            };

            recognition.onresult = function (event) {
              let interim = "";
              for (let i = event.resultIndex; i < event.results.length; i++) {
                const text = event.results[i][0].transcript;
                if (event.results[i].isFinal) {
                  committed += (committed ? " " : "") + text.trim();
                } else {
                  interim += text;
                }
              }
              box.value = (committed + (interim ? " " + interim : "")).trim();
            };

            recognition.onerror = function (event) {
              if (event.error === "not-allowed" || event.error === "service-not-allowed") {
                statusText.textContent = "Microphone permission was denied. Please allow access or type manually.";
              } else if (event.error === "no-speech") {
                statusText.textContent = "No speech detected. Try again or type manually.";
              } else {
                statusText.textContent = "Voice capture unavailable (" + event.error + "). Use manual typing below.";
              }
              startBtn.disabled = false;
              stopBtn.disabled = true;
            };

            recognition.onend = function () {
              startBtn.disabled = false;
              stopBtn.disabled = true;
              if (statusText.textContent.startsWith("Listening")) {
                statusText.textContent = "Stopped. Edit the text if needed, then copy into the manual form.";
              }
            };

            startBtn.addEventListener("click", function () {
              committed = box.value.trim();
              try {
                recognition.start();
              } catch (err) {
                statusText.textContent = "Unable to start microphone: " + err.message;
              }
            });

            stopBtn.addEventListener("click", function () {
              recognition.stop();
            });
          }

          copyBtn.addEventListener("click", async function () {
            if (!box.value.trim()) {
              statusText.textContent = "Nothing to copy yet.";
              return;
            }
            try {
              await navigator.clipboard.writeText(box.value);
              statusText.textContent = "Copied! Paste into the matching field below.";
            } catch (err) {
              box.select();
              statusText.textContent = "Text selected. Press Ctrl+C to copy into the form below.";
            }
          });
        })();
      </script>
    </body>
    </html>
    """
    components.html(html_widget, height=165)
