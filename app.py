from __future__ import annotations

import base64
import hashlib
import html
import importlib.util
import os
import uuid
from pathlib import Path
from typing import Any

from PIL import Image
import streamlit as st
import streamlit.components.v1 as components

# Import custom engine and database helpers
from src.assistant_engine import build_reply, get_api_key
from src.database import (
    create_session,
    delete_session,
    get_all_sessions,
    get_messages,
    save_message,
    update_session_title,
)
from src.image_tools import (
    analyze_image,
    annotated_image,
    read_image,
)
from src.voice_tools import browser_speech_html, transcribe_audio

# Set page configuration
st.set_page_config(
    page_title="Multimodal AI Assistant",
    page_icon="🌌",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Helper to read base64 image for CSS injection
def get_base64_image(image_path: str) -> str:
    with open(image_path, "rb") as f:
        data = f.read()
    return base64.b64encode(data).decode()

# Try loading the custom 4K space background image
bg_css = ""
try:
    bg_path = Path(__file__).resolve().parent / "src" / "deep_space_tech_bg.png"
    if bg_path.exists():
        bg_base64 = get_base64_image(str(bg_path))
        bg_css = f"""
        .stApp {{
            background-image: url("data:image/png;base64,{bg_base64}");
            background-size: cover;
            background-position: center;
            background-attachment: fixed;
        }}
        """
except Exception:
    pass

# Custom Premium CSS Injection
st.markdown(
    f"""
    <style>
      :root {{
        --background: #090d16;
        --surface: rgba(15, 23, 42, 0.45);
        --surface-strong: rgba(10, 15, 30, 0.75);
        --border: rgba(255, 255, 255, 0.08);
        --border-hover: rgba(59, 130, 246, 0.35);
        --ink: #f8fafc;
        --muted: #94a3b8;
        --primary: #3b82f6;
        --accent: #8b5cf6;
        --teal: #10b981;
        --coral: #f43f5e;
        --gold: #f59e0b;
      }}
      
      {bg_css}
      
      .stApp {{
        color: var(--ink);
        font-family: 'Inter', -apple-system, sans-serif;
      }}
      
      /* Glassmorphic Sidebar styling */
      [data-testid="stSidebar"] {{
        background: rgba(8, 12, 24, 0.9) !important;
        border-right: 1px solid var(--border) !important;
        backdrop-filter: blur(20px);
      }}
      
      /* Custom glass containers */
      .glass-card {{
        background: var(--surface-strong);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 1.2rem;
        backdrop-filter: blur(16px);
        margin-bottom: 1.2rem;
        box-shadow: 0 12px 40px rgba(0, 0, 0, 0.6);
        transition: border-color 0.3s ease, box-shadow 0.3s ease;
      }}
      
      .glass-card:hover {{
        border-color: var(--border-hover);
        box-shadow: 0 12px 40px rgba(59, 130, 246, 0.12);
      }}

      /* Chat input styling */
      div[data-testid="stChatInput"] {{
        background-color: var(--surface) !important;
        border: 1px solid var(--border) !important;
        border-radius: 24px !important;
        backdrop-filter: blur(12px) !important;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3) !important;
      }}
      
      /* Active session layout */
      .session-active {{
        border-left: 3px solid var(--primary) !important;
        background: rgba(59, 130, 246, 0.15) !important;
      }}
      
      .app-header {{
        padding: 0.2rem 0;
        margin-bottom: 0.35rem;
      }}
      
      h1, h2, h3, h4 {{
        color: #ffffff;
      }}
    </style>
    """,
    unsafe_allow_html=True,
)

# Three.js Background Header Scene HTML
NEURAL_SCENE_HTML = """
<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <style>
    html, body, #scene {
      margin: 0;
      width: 100%;
      height: 260px;
      overflow: hidden;
      background: transparent;
      font-family: Inter, system-ui, -apple-system, sans-serif;
    }
    #scene {
      position: relative;
      border-radius: 12px;
      isolation: isolate;
      border: 1px solid rgba(255, 255, 255, 0.08);
      box-shadow: 0 8px 32px rgba(0, 0, 0, 0.4);
    }
    #copy {
      position: absolute;
      inset: 0;
      display: flex;
      flex-direction: column;
      justify-content: flex-end;
      padding: 24px 28px;
      color: #fffaf2;
      background: linear-gradient(90deg, rgba(9, 13, 22, 0.85), rgba(9, 13, 22, 0.2) 68%, transparent);
      pointer-events: none;
      z-index: 2;
    }
    h1 {
      margin: 0;
      font-size: clamp(30px, 5vw, 52px);
      line-height: 0.96;
      font-weight: 800;
      letter-spacing: -0.02em;
    }
    p {
      margin: 8px 0 0;
      max-width: 640px;
      color: #94a3b8;
      font-size: 15px;
      line-height: 1.45;
    }
    canvas {
      display: block;
      width: 100%;
      height: 100%;
    }
  </style>
</head>
<body>
  <div id="scene">
    <div id="copy">
      <h1>Multimodal AI Assistant</h1>
      <p>Clean conversational flow with Catty, featuring automated image analysis and visual annotations.</p>
    </div>
  </div>
  <script>
    const root = document.getElementById("scene");
    let sceneStarted = false;

    function fallbackCanvas() {
      const canvas = document.createElement("canvas");
      const ctx = canvas.getContext("2d");
      root.prepend(canvas);

      function size() {
        canvas.width = root.clientWidth * devicePixelRatio;
        canvas.height = root.clientHeight * devicePixelRatio;
      }

      function draw(time) {
        size();
        const w = canvas.width;
        const h = canvas.height;
        ctx.clearRect(0, 0, w, h);
        const horizon = h * 0.58;
        ctx.strokeStyle = "rgba(59, 130, 246, 0.4)";
        ctx.lineWidth = 1 * devicePixelRatio;
        for (let i = -18; i <= 18; i++) {
          const x = w / 2 + i * w * 0.045 + Math.sin(time * 0.001 + i) * 8;
          ctx.beginPath();
          ctx.moveTo(w / 2, horizon);
          ctx.lineTo(x, h);
          ctx.stroke();
        }
        for (let row = 0; row < 22; row++) {
          const y = horizon + Math.pow(row / 22, 1.8) * h * 0.48;
          ctx.strokeStyle = row % 3 === 0 ? "rgba(139, 92, 246, 0.4)" : "rgba(16, 185, 129, 0.25)";
          ctx.beginPath();
          ctx.moveTo(0, y + Math.sin(time * 0.002 + row) * 3);
          ctx.lineTo(w, y + Math.cos(time * 0.002 + row) * 3);
          ctx.stroke();
        }
        requestAnimationFrame(draw);
      }
      requestAnimationFrame(draw);
    }

    function boot() {
      if (!window.THREE) {
        fallbackCanvas();
        return;
      }

      const scene = new THREE.Scene();
      scene.fog = new THREE.Fog(0x090d16, 12, 38);
      const camera = new THREE.PerspectiveCamera(52, root.clientWidth / root.clientHeight, 0.1, 100);
      camera.position.set(0, 7.2, 17);
      camera.lookAt(0, 0, 0);

      const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.setSize(root.clientWidth, root.clientHeight);
      renderer.setClearColor(0x000000, 0);
      root.prepend(renderer.domElement);

      const group = new THREE.Group();
      scene.add(group);

      const plane = new THREE.PlaneGeometry(36, 18, 72, 32);
      plane.rotateX(-Math.PI / 2);
      const position = plane.attributes.position;
      for (let i = 0; i < position.count; i++) {
        const x = position.getX(i);
        const z = position.getZ(i);
        position.setY(i, Math.sin(x * 0.42) * 0.24 + Math.cos(z * 0.56) * 0.18);
      }
      position.needsUpdate = true;
      const floor = new THREE.Mesh(
        plane,
        new THREE.MeshBasicMaterial({ color: 0x3b82f6, wireframe: true, transparent: true, opacity: 0.35 })
      );
      floor.position.y = -2.1;
      group.add(floor);

      const bars = new THREE.Group();
      const colors = [0xf43f5e, 0xf59e0b, 0x10b981, 0x8b5cf6];
      for (let i = 0; i < 48; i++) {
        const height = 0.45 + (i % 9) * 0.18;
        const geometry = new THREE.BoxGeometry(0.055, height, 0.055);
        const material = new THREE.MeshBasicMaterial({ color: colors[i % colors.length], transparent: true, opacity: 0.7 });
        const bar = new THREE.Mesh(geometry, material);
        const ring = 4.8 + (i % 4) * 1.3;
        const angle = i * 0.72;
        bar.position.set(Math.cos(angle) * ring, -1.65 + height / 2, Math.sin(angle) * ring - 1.2);
        bars.add(bar);
      }
      group.add(bars);

      const ringGeometry = new THREE.TorusGeometry(5.2, 0.018, 8, 160);
      const ring = new THREE.Mesh(
        ringGeometry,
        new THREE.MeshBasicMaterial({ color: 0xfffaf2, transparent: true, opacity: 0.3 })
      );
      ring.rotation.x = Math.PI / 2;
      ring.position.y = -0.8;
      group.add(ring);

      function resize() {
        camera.aspect = root.clientWidth / root.clientHeight;
        camera.updateProjectionMatrix();
        renderer.setSize(root.clientWidth, root.clientHeight);
      }
      window.addEventListener("resize", resize);

      function animate(time) {
        const seconds = time * 0.001;
        group.rotation.y = Math.sin(seconds * 0.22) * 0.16;
        bars.rotation.y = seconds * 0.12;
        ring.rotation.z = seconds * 0.18;

        for (let i = 0; i < position.count; i++) {
          const x = position.getX(i);
          const z = position.getZ(i);
          position.setY(i, Math.sin(x * 0.42 + seconds * 1.2) * 0.24 + Math.cos(z * 0.56 + seconds) * 0.18);
        }
        position.needsUpdate = true;
        renderer.render(scene, camera);
        requestAnimationFrame(animate);
      }

      animate(0);
    }

    function startWithThree() {
      if (sceneStarted) return;
      sceneStarted = true;
      boot();
    }

    function startFallback() {
      if (sceneStarted) return;
      sceneStarted = true;
      fallbackCanvas();
    }

    const threeScript = document.createElement("script");
    threeScript.src = "https://unpkg.com/three@0.161.0/build/three.min.js";
    threeScript.onload = startWithThree;
    threeScript.onerror = startFallback;
    document.head.appendChild(threeScript);
    setTimeout(startFallback, 2200);
  </script>
</body>
</html>
"""

def load_session_data(session_id: str) -> None:
    """Loads session history and active images from the SQLite database."""
    st.session_state.messages = get_messages(session_id)
    st.session_state.image = None
    st.session_state.image_key = None
    st.session_state.analysis = None
    
    # Traverse backwards to find the last message with an attached image
    for msg in reversed(st.session_state.messages):
        img_path = msg.get("image_path")
        if img_path and os.path.exists(img_path):
            try:
                st.session_state.image = Image.open(img_path).convert("RGB")
                st.session_state.image_key = Path(img_path).stem
                
                # Re-run OpenCV and YOLO analysis in background silently
                st.session_state.analysis = analyze_image(
                    st.session_state.image,
                    model_name=st.session_state.yolo_model,
                    confidence=st.session_state.yolo_confidence,
                    run_detection=st.session_state.run_detection,
                )
                break
            except Exception:
                pass


def init_state() -> None:
    """Initialize Streamlit session state properties."""
    saved_api_key = get_api_key() or ""
    
    defaults = {
        "messages": [],
        "image": None,
        "image_key": None,
        "analysis": None,
        "last_reply": "",
        "last_spoken_reply": "",
        "run_detection": True,
        "yolo_confidence": 0.25,
        "yolo_model": "yolov8n.pt",
        "api_key": saved_api_key,
        "auto_speak": False,
        "last_transcribed_audio_hash": "",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)
        
    # Ensure current chat session is active
    if "current_session_id" not in st.session_state:
        sessions = get_all_sessions()
        if sessions:
            st.session_state.current_session_id = sessions[0]["session_id"]
            load_session_data(st.session_state.current_session_id)
        else:
            new_id = str(uuid.uuid4())
            create_session(new_id, "New Chat")
            st.session_state.current_session_id = new_id
            st.session_state.messages = []


def render_header() -> None:
    components.html(NEURAL_SCENE_HTML, height=260)
    st.markdown('<div class="app-header"></div>', unsafe_allow_html=True)


def package_status() -> dict[str, str]:
    packages = {
        "YOLO": "ultralytics",
        "OpenCV": "cv2",
        "Voice STT": "speech_recognition",
        "Google GenAI": "google.genai",
    }
    return {
        label: "Ready" if importlib.util.find_spec(module) else "Missing"
        for label, module in packages.items()
    }


def render_capabilities() -> None:
    statuses = package_status()
    items = "".join(
        f'<div style="background:rgba(255,255,255,0.02); border:1px solid rgba(255,255,255,0.05); '
        f'border-radius:6px; padding:4px 8px; margin-bottom:4px; font-size:0.75rem;">'
        f'<span style="color:#94a3b8;">{html.escape(label)}:</span> '
        f'<span style="color:#3b82f6; font-weight:bold;">{html.escape(status)}</span></div>'
        for label, status in statuses.items()
    )
    st.markdown(items, unsafe_allow_html=True)


def render_analysis_panel() -> None:
    """Renders the simplified Visual Analysis panel in the right column, free of technical noise."""
    image = st.session_state.image
    analysis = st.session_state.analysis

    st.markdown('<div class="glass-card">', unsafe_allow_html=True)
    st.subheader("🛰️ Visual Analysis")
    
    if image is None:
        st.info("Upload an image from the sidebar to begin analysis.")
        st.markdown('</div>', unsafe_allow_html=True)
        return

    # Show visual result (annotated view if analysis is complete, otherwise raw image)
    if analysis is not None:
        st.image(annotated_image(image, analysis), caption="Identified objects & bounding boxes", use_container_width=True)
        
        # Display the explanation from Catty
        latest_assistant_msg = ""
        for msg in reversed(st.session_state.messages):
            if msg["role"] == "assistant":
                latest_assistant_msg = msg["content"]
                break
        
        if latest_assistant_msg:
            st.markdown("### Assistant Analysis")
            st.write(latest_assistant_msg)
    else:
        st.image(image, caption="Uploading image...", use_container_width=True)
        st.info("Catty is analyzing the image. Please wait...")

    st.markdown('</div>', unsafe_allow_html=True)


def run_chat_turn(prompt: str) -> None:
    """Executes a chat interaction, persisting content to SQLite, and generating a response."""
    # Ensure current image is saved in the database history
    active_img_path = None
    if st.session_state.image is not None and st.session_state.image_key is not None:
        active_img_path = f"uploads/{st.session_state.image_key}.png"

    # Save user message
    save_message(
        session_id=st.session_state.current_session_id,
        role="user",
        content=prompt,
        image_path=active_img_path,
    )

    # Lazily execute image analysis if visual question is asked but not yet analyzed
    image = st.session_state.image
    analysis = st.session_state.analysis
    if image is not None and analysis is None:
        st.session_state.analysis = analyze_image(
            image,
            model_name=st.session_state.yolo_model,
            confidence=st.session_state.yolo_confidence,
            run_detection=st.session_state.run_detection,
        )
        analysis = st.session_state.analysis

    # Retrieve all messages for context-aware response building
    history = get_messages(st.session_state.current_session_id)

    with st.spinner("Catty is thinking..."):
        reply = build_reply(
            messages=history,
            api_key=st.session_state.api_key,
            active_image=image,
            analysis=analysis,
        )

    # Save AI assistant reply
    save_message(
        session_id=st.session_state.current_session_id,
        role="assistant",
        content=reply,
    )

    # Automatically set chat title on first message
    user_msgs = [m for m in history if m["role"] == "user"]
    if len(user_msgs) == 1:
        clean_title = prompt.strip()[:20]
        if len(prompt) > 20:
            clean_title += "..."
        update_session_title(st.session_state.current_session_id, clean_title)

    st.session_state.last_reply = reply
    st.session_state.messages = get_messages(st.session_state.current_session_id)


def sidebar_controls() -> None:
    st.sidebar.header("📁 Session Manager")

    # Button to start new chat
    if st.sidebar.button("➕ New Chat", use_container_width=True):
        new_id = str(uuid.uuid4())
        create_session(new_id, "New Chat")
        st.session_state.current_session_id = new_id
        st.session_state.messages = []
        st.session_state.image = None
        st.session_state.image_key = None
        st.session_state.analysis = None
        st.rerun()

    # List all historic sessions
    sessions = get_all_sessions()
    for s in sessions:
        col_select, col_delete = st.sidebar.columns([0.8, 0.2])
        is_active = s["session_id"] == st.session_state.current_session_id
        
        btn_label = f"💬 {s['title']}"
        if is_active:
            btn_label = f"👉 {s['title']}"
            
        if col_select.button(btn_label, key=f"sess_{s['session_id']}", use_container_width=True):
            st.session_state.current_session_id = s["session_id"]
            load_session_data(s["session_id"])
            st.rerun()

        if col_delete.button("🗑️", key=f"del_{s['session_id']}", help="Delete chat history"):
            delete_session(s["session_id"])
            if s["session_id"] == st.session_state.current_session_id:
                st.session_state.pop("current_session_id", None)
            st.rerun()

    st.sidebar.divider()
    st.sidebar.header("🌌 Multimodal Inputs")
    
    # Image uploader
    uploaded = st.sidebar.file_uploader("Upload Image", type=["png", "jpg", "jpeg", "webp"])
    
    # Voice Recorder or Audio File uploader
    audio_input = None
    if hasattr(st, "audio_input"):
        audio_input = st.sidebar.audio_input("Record Voice")
    else:
        audio_input = st.sidebar.file_uploader("Upload audio file", type=["wav", "aiff", "flac"])

    # Clear image option
    if st.session_state.image is not None:
        if st.sidebar.button("❌ Clear Active Image", use_container_width=True):
            st.session_state.image = None
            st.session_state.image_key = None
            st.session_state.analysis = None
            st.rerun()

    # Auto-process image uploads and trigger Catty analysis
    if uploaded is not None:
        try:
            image_bytes = uploaded.getvalue()
            image_key = hashlib.sha256(image_bytes).hexdigest()
            if image_key != st.session_state.image_key:
                st.session_state.image = read_image(uploaded)
                
                # Save locally
                UPLOAD_DIR = Path(__file__).resolve().parent / "uploads"
                UPLOAD_DIR.mkdir(exist_ok=True)
                image_path = UPLOAD_DIR / f"{image_key}.png"
                if not image_path.exists():
                    st.session_state.image.save(image_path)
                
                st.session_state.image_key = image_key
                
                # Execute YOLO analysis in the background automatically
                st.session_state.analysis = analyze_image(
                    st.session_state.image,
                    model_name=st.session_state.yolo_model,
                    confidence=st.session_state.yolo_confidence,
                    run_detection=st.session_state.run_detection,
                )
                
                # Automatically trigger visual analysis conversation turn
                run_chat_turn("Analyze the uploaded image and identify the object.")
                st.rerun()
        except Exception as exc:
            st.sidebar.error(f"Image could not be parsed: {exc}")

    # Handle automatic voice recording transcription
    if audio_input is not None:
        audio_bytes = audio_input.getvalue()
        audio_hash = hashlib.sha256(audio_bytes).hexdigest()
        
        if audio_hash != st.session_state.last_transcribed_audio_hash:
            with st.spinner("Transcribing recording..."):
                voice_text, status = transcribe_audio(audio_input)
            if voice_text:
                st.sidebar.success("Success!")
                st.session_state.last_transcribed_audio_hash = audio_hash
                run_chat_turn(voice_text)
                st.rerun()
            else:
                st.sidebar.error(status)

    st.sidebar.divider()
    
    # ⚙️ Hidden Advanced Settings Expander
    with st.sidebar.expander("⚙️ Advanced Settings"):
        st.subheader("API Configuration")
        api_key_input = st.text_input(
            "Gemini API Key", 
            type="password", 
            value=st.session_state.api_key,
        )
        if api_key_input != st.session_state.api_key:
            st.session_state.api_key = api_key_input

        if st.button("Save Key to .env", use_container_width=True):
            try:
                env_path = Path(__file__).resolve().parent / ".env"
                with open(env_path, "w", encoding="utf-8") as f:
                    f.write(f"GEMINI_API_KEY={st.session_state.api_key}\n")
                st.success("API Key saved to .env!")
            except Exception as e:
                st.error(f"Failed to save key: {e}")
                
        st.divider()
        st.subheader("YOLO Object Detection")
        run_detection = st.toggle("Run YOLO detection", value=st.session_state.run_detection)
        confidence = st.slider("Confidence Threshold", 0.05, 0.95, st.session_state.yolo_confidence, 0.05)
        model_name = st.selectbox("YOLO model", ["yolov8n.pt", "yolov8s.pt", "yolov8m.pt"], index=0)
        
        st.session_state.run_detection = run_detection
        st.session_state.yolo_confidence = confidence
        st.session_state.yolo_model = model_name
        
        st.divider()
        st.subheader("Audio settings")
        auto_speak = st.toggle("Auto-speak reply (TTS)", value=st.session_state.auto_speak)
        st.session_state.auto_speak = auto_speak
        
        if st.button("🔊 Replay latest reply", use_container_width=True):
            if st.session_state.last_reply:
                components.html(browser_speech_html(st.session_state.last_reply), height=0)
                
        st.divider()
        st.subheader("Package Status")
        render_capabilities()


def render_quick_actions() -> None:
    if st.session_state.image is None:
        return

    actions = [
        ("Describe Image", "Describe this image in detail."),
        ("Identify Objects", "Identify the main object in this image and its specific properties."),
        ("Quality Context", "What is the lighting, exposure, and context of this image?"),
    ]
    cols = st.columns(len(actions))
    for col, (label, prompt) in zip(cols, actions):
        if col.button(label, use_container_width=True):
            run_chat_turn(prompt)
            st.rerun()


def main() -> None:
    init_state()
    render_header()

    # Render sidebar
    sidebar_controls()

    # Split page into responsive columns: Chat and Visual Intelligence
    chat_col, image_col = st.columns([1.15, 0.85], gap="large")

    with chat_col:
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)
        st.subheader("💬 Conversation Chat")
        
        if not st.session_state.messages:
            save_message(
                st.session_state.current_session_id,
                "assistant",
                "Hello! I am Catty, your AI assistant. How can I help you today?"
            )
            st.session_state.messages = get_messages(st.session_state.current_session_id)

        render_quick_actions()

        # Display history bubble-by-bubble
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                if message.get("image_path") and os.path.exists(message["image_path"]):
                    st.image(message["image_path"], use_container_width=True)
                st.markdown(message["content"])

        prompt = st.chat_input("Message Catty...")
        if prompt:
            run_chat_turn(prompt)
            st.rerun()
            
        st.markdown('</div>', unsafe_allow_html=True)

    with image_col:
        render_analysis_panel()

    # Trigger automatic text-to-speech if new reply was generated
    if st.session_state.auto_speak and st.session_state.last_reply:
        if st.session_state.last_spoken_reply != st.session_state.last_reply:
            components.html(browser_speech_html(st.session_state.last_reply), height=0)
            st.session_state.last_spoken_reply = st.session_state.last_reply


if __name__ == "__main__":
    main()
