from __future__ import annotations

import os
from typing import Any
from pathlib import Path
from PIL import Image

from src.image_tools import ImageAnalysis

def load_env_key() -> str | None:
    """Reads GEMINI_API_KEY from .env file silently."""
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if env_path.exists():
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip().startswith("GEMINI_API_KEY="):
                        return line.strip().split("GEMINI_API_KEY=", 1)[1].strip().strip('"').strip("'")
        except Exception:
            pass
    return None


def get_api_key(provided_key: str | None = None) -> str | None:
    """Resolve the API key silently from env or .env file."""
    if provided_key and provided_key.strip():
        return provided_key.strip()
    
    env_key = os.environ.get("GEMINI_API_KEY")
    if env_key and env_key.strip():
        return env_key.strip()
        
    return load_env_key()


def build_reply(
    messages: list[dict[str, str]],
    api_key: str | None = None,
    active_image: Image.Image | None = None,
    analysis: ImageAnalysis | None = None,
) -> str:
    """
    Generates a response using Gemini API as the 'Catty' assistant.
    """
    resolved_key = get_api_key(api_key)
    latest_message = messages[-1]["content"] if messages else ""

    if not resolved_key:
        return (
            "Hello! I am Catty, your AI assistant. I am currently running in offline fallback mode. "
            "Please configure the GEMINI_API_KEY environment variable to activate my full conversational and vision capabilities."
        )

    try:
        from google import genai
        from google.genai import types
        
        client = genai.Client(api_key=resolved_key)
        
        system_instruction = (
            "You are Catty, a professional, highly capable, and friendly multimodal AI assistant.\n\n"
            "Conversational Behavior:\n"
            "- If the user is starting a new conversation or asks who you are, introduce yourself as Catty: "
            "'Hello! I am Catty, your AI assistant. How can I help you today?'\n"
            "- If no image is provided, maintain a natural, professional, and conversational flow, just like ChatGPT.\n\n"
            "Image Analysis Guidelines:\n"
            "- When an image is uploaded, perform a high-level analysis and respond ONLY with natural language.\n"
            "- Identify the main object in detail (e.g., 'This is a [Model Name] [Company] [Vehicle Type]').\n"
            "- Provide relevant, interesting context and details about the identified object.\n"
            "- CRITICAL: Completely ignore and never output any technical metadata. Do not mention image dimensions/resolution, "
            "brightness scores, contrast, sharpness, edge density, color hex codes, or raw YOLO detection boxes and confidence scores.\n"
            "- Ignore all backend debugging logs. Focus entirely on a clean, premium, and human-like description."
        )

        contents = []
        for msg in messages[:-1]:
            role = "user" if msg["role"] == "user" else "model"
            contents.append(
                types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=msg["content"])]
                )
            )

        latest_parts = []
        user_prompt = latest_message
        
        if active_image:
            latest_parts.append(active_image)
            
            # Pass YOLO results as hidden context so Catty is aware of them,
            # but she must describe them in natural language without raw metrics.
            analysis_context = ""
            if analysis:
                yolo_details = []
                for d in analysis.detections:
                    yolo_details.append(f"'{d.label}' (bounding box: {d.box})")
                
                analysis_context = (
                    f"\n\n[System Detection Context (use this to help identify but do not repeat raw coordinates or confidences)]:\n"
                    f"- YOLO Detections: {', '.join(yolo_details) if yolo_details else 'None'}"
                )
            
            user_prompt = f"{latest_message}{analysis_context}"
            
        latest_parts.append(types.Part.from_text(text=user_prompt))
        
        contents.append(
            types.Content(
                role="user",
                parts=latest_parts
            )
        )

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.7,
        )

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=contents,
            config=config,
        )

        if response.text:
            return response.text
        return "I could not analyze the image content. Please try another image."

    except Exception as exc:
        return f"Gemini API could not generate a response. Details: {exc}"
