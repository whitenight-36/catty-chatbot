from __future__ import annotations

from io import BytesIO
from typing import Any


def transcribe_audio(uploaded_audio: Any) -> tuple[str | None, str]:
    """Transcribes audio using SpeechRecognition."""
    try:
        import speech_recognition as sr
    except Exception as exc:
        return None, f"SpeechRecognition library is missing: {exc}"

    recognizer = sr.Recognizer()
    
    try:
        audio_bytes = BytesIO(uploaded_audio.getvalue())
        with sr.AudioFile(audio_bytes) as source:
            audio = recognizer.record(source)
    except Exception as exc:
        return None, f"Failed to parse audio file (must be WAV/AIFF/FLAC): {exc}"

    try:
        # Use Google speech recognition (free, web-based)
        text = recognizer.recognize_google(audio)
        return text, "Speech transcribed successfully."
    except sr.UnknownValueError:
        return None, "Audio was read, but no speech/words were recognized."
    except sr.RequestError as exc:
        return None, f"Speech recognition service request failed: {exc}"
    except Exception as exc:
        return None, f"Transcription error: {exc}"


def browser_speech_html(text: str) -> str:
    """Generates HTML/JS to speak text using the browser's speechSynthesis API, bypassing iframe sandboxing."""
    # Clean text to prevent Javascript injection or string termination errors
    safe_text = (
        text.replace("\\", "\\\\")
        .replace("`", "\\`")
        .replace("\n", " ")
        .replace("\r", " ")
        .replace("\"", "\\\"")
        .replace("'", "\\'")
    )
    return f"""
    <script>
      (function() {{
        const text = "{safe_text}".trim();
        if (!text) return;
        
        let synth = window.speechSynthesis;
        let UtteranceClass = window.SpeechSynthesisUtterance;
        
        // Same-origin iframe bypass: use parent window synthesis if sandboxed
        try {{
          if (window.parent && window.parent.speechSynthesis) {{
            synth = window.parent.speechSynthesis;
            UtteranceClass = window.parent.SpeechSynthesisUtterance || window.SpeechSynthesisUtterance;
          }}
        }} catch (e) {{
          console.warn("Could not access parent window speechSynthesis due to security sandbox:", e);
        }}
        
        if (synth && UtteranceClass) {{
          const utterance = new UtteranceClass(text);
          utterance.rate = 1.0;
          utterance.pitch = 1.0;
          
          // Select a natural sounding voice if available
          const voices = synth.getVoices();
          if (voices && voices.length > 0) {{
            // Look for a high-quality English voice
            const preferredVoice = voices.find(v => v.lang.includes("en-US") && v.name.includes("Google")) || 
                                  voices.find(v => v.lang.includes("en")) || 
                                  voices[0];
            utterance.voice = preferredVoice;
          }}
          
          synth.cancel();
          synth.speak(utterance);
          console.log("Audio speech started successfully.");
        }} else {{
          console.error("speechSynthesis is not supported in this browser.");
        }}
      }})();
    </script>
    """
