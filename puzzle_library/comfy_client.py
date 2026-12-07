"""Official ComfyUI API client adapted from:
https://github.com/Comfy-Org/ComfyUI/blob/master/script_examples/basic_api_example.py
https://github.com/Comfy-Org/ComfyUI/blob/master/script_examples/websockets_api_example.py

Uses API-format workflow only (File -> Export (API) in ComfyUI).
Does not invent subgraph conversion. UI workflow JSON is rejected.
"""
import json
import time
import uuid
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path
from typing import Optional

DEFAULT_SERVER = "127.0.0.1:8188"
TIMEOUT_SEC = 300
MAX_RETRIES = 2

class ComfyBlocked(Exception):
    """Raised when ComfyUI is unreachable or returns error. Not a PASS."""
    pass

def _request(url: str, data: Optional[bytes] = None, method: str = "GET", timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.URLError as e:
        raise ComfyBlocked(f"COMFYUI_UNAVAILABLE: {e}") from e
    except urllib.error.HTTPError as e:
        raise ComfyBlocked(f"COMFYUI_HTTP_{e.code}: {e.reason}") from e

def queue_prompt(prompt: dict, client_id: str, prompt_id: str, server: str = DEFAULT_SERVER) -> dict:
    """POST /prompt using official payload shape."""
    if not isinstance(prompt, dict) or not all(isinstance(v, dict) and "class_type" in v for v in prompt.values()):
        raise ValueError("Prompt must be API-format workflow (dict of node_id -> {class_type, inputs})")
    payload = {"prompt": prompt, "client_id": client_id, "prompt_id": prompt_id}
    data = json.dumps(payload).encode("utf-8")
    body = _request(f"http://{server}/prompt", data=data, method="POST", timeout=30)
    return json.loads(body.decode()) if body else {}

def get_history(prompt_id: str, server: str = DEFAULT_SERVER) -> dict:
    body = _request(f"http://{server}/history/{prompt_id}", timeout=30)
    return json.loads(body.decode())

def get_image(filename: str, subfolder: str, folder_type: str, server: str = DEFAULT_SERVER) -> bytes:
    params = urllib.parse.urlencode({"filename": filename, "subfolder": subfolder, "type": folder_type})
    return _request(f"http://{server}/view?{params}", timeout=60)

def inject_prompt_and_refs(api_workflow: dict, positive_text: str, image_paths: list[str]) -> dict:
    """Inject into known API node types. Does not convert UI format.
    Looks for CLIPTextEncode (positive) and LoadImage nodes.
    """
    wf = json.loads(json.dumps(api_workflow))  # deep copy
    text_nodes = [nid for nid, n in wf.items() if n.get("class_type") == "CLIPTextEncode"]
    load_nodes = [nid for nid, n in wf.items() if n.get("class_type") == "LoadImage"]
    if not text_nodes:
        raise ValueError("No CLIPTextEncode node found in API workflow")
    # First text node is treated as positive (official examples do the same)
    wf[text_nodes[0]]["inputs"]["text"] = positive_text
    for i, path in enumerate(image_paths):
        if i >= len(load_nodes):
            break
        wf[load_nodes[i]]["inputs"]["image"] = str(path)
    return wf

def run_and_collect(api_workflow: dict, positive_text: str, image_paths: list[str],
                    server: str = DEFAULT_SERVER, timeout: int = TIMEOUT_SEC) -> list[bytes]:
    """Full cycle: inject -> POST /prompt -> poll history -> GET /view.
    Returns list of image bytes. Raises ComfyBlocked on failure.
    Duplicate protection: unique prompt_id.
    """
    client_id = str(uuid.uuid4())
    prompt_id = str(uuid.uuid4())
    injected = inject_prompt_and_refs(api_workflow, positive_text, image_paths)
    queue_prompt(injected, client_id, prompt_id, server)
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            hist = get_history(prompt_id, server)
            if prompt_id in hist and hist[prompt_id].get("outputs"):
                images = []
                for node_out in hist[prompt_id]["outputs"].values():
                    for img in node_out.get("images", []):
                        images.append(get_image(img["filename"], img.get("subfolder", ""), img.get("type", "output"), server))
                return images
        except ComfyBlocked:
            raise
        time.sleep(2)
    raise ComfyBlocked("COMFYUI_TIMEOUT")
