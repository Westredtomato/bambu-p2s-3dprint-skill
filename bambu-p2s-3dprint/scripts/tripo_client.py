#!/usr/bin/env python3
"""
Zero-dependency Tripo 3D API v3 client for the bambu-p2s-3dprint skill.
Supports text-to-model, image-to-model, multiview-to-model, presigned file upload,
task polling with metadata caching, and 3D-printing-ready STL/3MF conversion.

Environment variables:
  TRIPO_API_KEY   Required. Tripo OpenAPI key (e.g. tsk_... or sk-...).
  TRIPO_API_BASE  Optional. Default: https://openapi.tripo3d.ai/v3
  TRIPO_MODEL     Optional. Default model version (default: v3.5-20261108)
"""

import argparse
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.request

DEFAULT_API_BASE = "https://openapi.tripo3d.ai/v3"
DEFAULT_MODEL = "v3.5-20261108"
USER_AGENT = "bambu-p2s-3dprint-skill/2.0"

SUPPORTED_UPLOAD_EXTS = {
    "png", "jpg", "jpeg", "webp", "bmp", "tiff",
    "glb", "gltf", "fbx", "obj", "stl", "3mf",
}


def get_api_base(override=None):
    base = override or os.environ.get("TRIPO_API_BASE") or DEFAULT_API_BASE
    return base.rstrip("/")


def get_api_key(required=True):
    key = os.environ.get("TRIPO_API_KEY", "").strip()
    if required and not key:
        sys.exit(
            "ERROR: TRIPO_API_KEY environment variable is not set.\n"
            "Get an API key from https://platform.tripo3d.ai and run:\n"
            "  export TRIPO_API_KEY='your_api_key_here'"
        )
    return key


def mask_key(key):
    if not key:
        return "(not set)"
    if len(key) <= 10:
        return "***"
    return f"{key[:6]}...{key[-4:]}"


def http_json(method, url, api_key, payload=None, timeout=60, retries=3):
    data = None
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    }
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    raw = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8")
            break
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(1.5 * attempt)
                continue
            sys.exit(f"ERROR: HTTP {e.code} from {method} {url}\n{body}")
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as e:
            if attempt < retries:
                time.sleep(1.5 * attempt)
                continue
            sys.exit(f"ERROR: Network error calling {method} {url}: {e}")

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        sys.exit(f"ERROR: Non-JSON response from {url}:\n{raw[:500]}")

    code = parsed.get("code", 0)
    if code not in (0, None):
        msg = parsed.get("message") or parsed.get("error_message") or raw
        suggestion = parsed.get("suggestion")
        extra = f"\nSuggestion: {suggestion}" if suggestion else ""
        sys.exit(f"ERROR: Tripo API returned code={code}: {msg}{extra}")

    return parsed


def download_file(url, dst_path, timeout=180, retries=3):
    dst_path = os.path.abspath(os.path.expanduser(dst_path))
    parent = os.path.dirname(dst_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp, open(dst_path, "wb") as f:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    f.write(chunk)
            return dst_path
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(1.5 * attempt)
                continue
            sys.exit(f"ERROR: Failed to download {url} (HTTP {e.code})")
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as e:
            if attempt < retries:
                time.sleep(1.5 * attempt)
                continue
            sys.exit(f"ERROR: Network error downloading {url}: {e}")
    return dst_path


def upload_local_file(file_path, api_base, api_key):
    path = os.path.abspath(os.path.expanduser(file_path))
    if not os.path.isfile(path):
        sys.exit(f"ERROR: Local file not found: {path}")

    ext = os.path.splitext(path)[1].lstrip(".").lower()
    if ext == "jpg":
        ext_norm = "jpg"
    elif ext in SUPPORTED_UPLOAD_EXTS:
        ext_norm = ext
    else:
        sys.exit(f"ERROR: Unsupported upload file extension '.{ext}' for {path}")

    presign = http_json(
        "POST",
        f"{api_base}/files/presign",
        api_key,
        payload={"format": ext_norm},
    )
    data = presign.get("data", {})
    presigned_url = data.get("presigned_url") or data.get("url")
    file_token = data.get("file_token")
    if not presigned_url or not file_token:
        sys.exit(f"ERROR: Unexpected presign response: {json.dumps(presign, ensure_ascii=False)}")

    with open(path, "rb") as f:
        blob = f.read()

    put_req = urllib.request.Request(
        presigned_url,
        data=blob,
        headers={
            "Content-Type": "application/octet-stream",
            "User-Agent": USER_AGENT,
        },
        method="PUT",
    )
    try:
        with urllib.request.urlopen(put_req, timeout=180) as resp:
            resp.read()
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        sys.exit(f"ERROR: Presigned PUT failed (HTTP {e.code}): {body[:300]}")
    except urllib.error.URLError as e:
        sys.exit(f"ERROR: Network error uploading {path}: {e.reason}")

    return file_token


def resolve_input_ref(value, api_base, api_key):
    """If value points to an existing local file, upload it and return file_token."""
    expanded = os.path.expanduser(value)
    if os.path.isfile(expanded):
        print(f"Uploading local file: {expanded} ...", file=sys.stderr)
        token = upload_local_file(expanded, api_base, api_key)
        print(f"Uploaded -> file_token={token}", file=sys.stderr)
        return token
    return value


def extract_model_url(output):
    if not isinstance(output, dict):
        return None
    for key in ("model_url", "url", "pbr_model", "model", "base_model"):
        val = output.get(key)
        if isinstance(val, str) and val.startswith("http"):
            return val
    return None


def extract_preview_url(output):
    if not isinstance(output, dict):
        return None
    for key in ("rendered_image_url", "rendered_image", "thumbnail", "preview_url"):
        val = output.get(key)
        if isinstance(val, str) and val.startswith("http"):
            return val
    return None


def poll_task(task_id, api_base, api_key, interval=3.0, timeout=600.0):
    deadline = time.monotonic() + timeout
    last_state = None
    while True:
        resp = http_json("GET", f"{api_base}/tasks/{task_id}", api_key)
        data = resp.get("data", {})
        status = data.get("status", "unknown")
        progress = data.get("progress")

        state_key = (status, progress)
        if state_key != last_state:
            prog_str = f" ({progress}%)" if progress is not None else ""
            print(f"[task {task_id}] status={status}{prog_str}", file=sys.stderr)
            last_state = state_key

        if status == "success":
            return data
        if status in ("failed", "cancelled", "banned", "expired"):
            err_code = data.get("error_code")
            err_msg = data.get("error_message") or data.get("message") or "Task did not succeed"
            sys.exit(f"ERROR: Task {task_id} ended with status={status} (code={err_code}): {err_msg}")

        if time.monotonic() >= deadline:
            sys.exit(f"ERROR: Timed out waiting for task {task_id} after {timeout:.0f}s (last status={status})")

        time.sleep(interval)


def run_convert(
    input_ref,
    out_path,
    api_base,
    api_key,
    fmt=None,
    flatten_bottom=True,
    flatten_threshold=0.01,
    pivot_to_center_bottom=True,
    face_limit=None,
    poll_interval=3.0,
    timeout=600.0,
):
    resolved_input = resolve_input_ref(input_ref, api_base, api_key)
    out_abs = os.path.abspath(os.path.expanduser(out_path))
    if not fmt:
        ext = os.path.splitext(out_abs)[1].lstrip(".").lower()
        fmt = ext if ext in ("stl", "3mf", "glb", "obj", "fbx", "usdz") else "stl"

    payload = {
        "input": resolved_input,
        "format": fmt.upper(),
        "flatten_bottom": bool(flatten_bottom),
        "pivot_to_center_bottom": bool(pivot_to_center_bottom),
    }
    if flatten_bottom and flatten_threshold is not None:
        payload["flatten_bottom_threshold"] = float(flatten_threshold)
    if face_limit is not None:
        payload["face_limit"] = int(face_limit)

    print(
        f"Submitting convert task -> format={payload['format']}, "
        f"flatten_bottom={payload['flatten_bottom']}"
        + (f", face_limit={face_limit}" if face_limit else ""),
        file=sys.stderr,
    )
    resp = http_json("POST", f"{api_base}/models/convert", api_key, payload=payload)
    task_id = resp.get("data", {}).get("task_id")
    if not task_id:
        sys.exit(f"ERROR: Missing task_id in convert response: {json.dumps(resp, ensure_ascii=False)}")

    task_data = poll_task(task_id, api_base, api_key, interval=poll_interval, timeout=timeout)
    model_url = extract_model_url(task_data.get("output", {}))
    if not model_url:
        sys.exit(f"ERROR: Convert task {task_id} succeeded but no model URL found:\n{json.dumps(task_data, indent=2)}")

    saved = download_file(model_url, out_abs)
    return task_id, task_data, saved


def cmd_check(args):
    api_base = get_api_base(args.api_base)
    key = get_api_key(required=False)
    print(f"TRIPO_API_BASE: {api_base}")
    print(f"TRIPO_API_KEY:  {mask_key(key)}")
    print(f"DEFAULT_MODEL:  {os.environ.get('TRIPO_MODEL') or DEFAULT_MODEL}")
    if not key:
        sys.exit(1)


def cmd_upload(args):
    api_base = get_api_base(args.api_base)
    api_key = get_api_key()
    token = upload_local_file(args.file, api_base, api_key)
    print(f"FILE_TOKEN: {token}")


def cmd_status(args):
    api_base = get_api_base(args.api_base)
    api_key = get_api_key()
    if args.wait:
        data = poll_task(args.task_id, api_base, api_key, interval=args.poll_interval, timeout=args.timeout)
    else:
        data = http_json("GET", f"{api_base}/tasks/{args.task_id}", api_key).get("data", {})
    print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_convert(args):
    api_base = get_api_base(args.api_base)
    api_key = get_api_key()
    task_id, task_data, saved = run_convert(
        input_ref=args.input,
        out_path=args.out,
        api_base=api_base,
        api_key=api_key,
        fmt=args.format,
        flatten_bottom=not args.no_flatten_bottom,
        flatten_threshold=args.flatten_threshold,
        pivot_to_center_bottom=not args.no_pivot_to_center_bottom,
        face_limit=args.face_limit,
        poll_interval=args.poll_interval,
        timeout=args.timeout,
    )
    print(f"CONVERT_TASK_ID: {task_id}")
    print(f"OUT_FILE:        {saved}")
    if args.save_meta:
        meta_path = os.path.abspath(os.path.expanduser(args.save_meta))
        os.makedirs(os.path.dirname(meta_path), exist_ok=True)
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(task_data, f, indent=2, ensure_ascii=False)
        print(f"META_FILE:       {meta_path}")


def cmd_generate(args):
    api_base = get_api_base(args.api_base)
    api_key = get_api_key()
    model_ver = args.model or os.environ.get("TRIPO_MODEL") or DEFAULT_MODEL

    views = {
        k: getattr(args, k)
        for k in ("front", "back", "left", "right")
        if getattr(args, k)
    }

    modes_selected = sum([bool(args.prompt), bool(args.image), bool(views)])
    if modes_selected == 0:
        sys.exit("ERROR: Provide one of --prompt, --image, or multiview flags (--front/--back/--left/--right).")
    if modes_selected > 1:
        sys.exit("ERROR: Use only one generation input mode at a time (--prompt, --image, or multiview flags).")

    payload = {"model": model_ver}
    if args.geometry_quality:
        payload["geometry_quality"] = args.geometry_quality
    if args.face_limit is not None:
        payload["face_limit"] = int(args.face_limit)
    if args.no_texture:
        payload["texture"] = False
        payload["pbr"] = False

    if args.prompt:
        endpoint = f"{api_base}/generation/text-to-model"
        payload["prompt"] = args.prompt
        mode_name = "text-to-model"
    elif args.image:
        endpoint = f"{api_base}/generation/image-to-model"
        payload["input"] = resolve_input_ref(args.image, api_base, api_key)
        mode_name = "image-to-model"
    else:
        endpoint = f"{api_base}/generation/multiview-to-model"
        payload["inputs"] = [
            {view_name: resolve_input_ref(view_val, api_base, api_key)}
            for view_name, view_val in views.items()
        ]
        mode_name = "multiview-to-model"

    print(f"Submitting {mode_name} task (model={model_ver}) ...", file=sys.stderr)
    resp = http_json("POST", endpoint, api_key, payload=payload)
    task_id = resp.get("data", {}).get("task_id")
    if not task_id:
        sys.exit(f"ERROR: Missing task_id in generation response: {json.dumps(resp, ensure_ascii=False)}")

    task_data = poll_task(task_id, api_base, api_key, interval=args.poll_interval, timeout=args.timeout)
    output = task_data.get("output", {})
    model_url = extract_model_url(output)
    preview_url = extract_preview_url(output)

    meta = {
        "mode": mode_name,
        "model": model_ver,
        "task_id": task_id,
        "task_data": task_data,
    }

    print(f"TASK_ID:         {task_id}")
    print(f"STATUS:          {task_data.get('status')}")
    if model_url:
        print(f"MODEL_URL:       {model_url}")
    if preview_url:
        print(f"PREVIEW_URL:     {preview_url}")

    if args.save_meta:
        meta_path = os.path.abspath(os.path.expanduser(args.save_meta))
        parent = os.path.dirname(meta_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)

    if args.preview_out and preview_url:
        saved_preview = download_file(preview_url, args.preview_out)
        meta["preview_file"] = saved_preview
        print(f"PREVIEW_FILE:    {saved_preview}")

    if args.download_glb and model_url:
        saved_glb = download_file(model_url, args.download_glb)
        meta["glb_file"] = saved_glb
        print(f"GLB_FILE:        {saved_glb}")

    if args.convert_out:
        conv_input = model_url or task_id
        conv_id, conv_data, saved_out = run_convert(
            input_ref=conv_input,
            out_path=args.convert_out,
            api_base=api_base,
            api_key=api_key,
            fmt=args.convert_format,
            flatten_bottom=not args.no_flatten_bottom,
            flatten_threshold=args.flatten_threshold,
            pivot_to_center_bottom=not args.no_pivot_to_center_bottom,
            face_limit=args.convert_face_limit,
            poll_interval=args.poll_interval,
            timeout=args.timeout,
        )
        meta["convert_task_id"] = conv_id
        meta["convert_data"] = conv_data
        meta["converted_file"] = saved_out
        print(f"CONVERT_TASK_ID: {conv_id}")
        print(f"OUT_FILE:        {saved_out}")

    if args.save_meta:
        meta_path = os.path.abspath(os.path.expanduser(args.save_meta))
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)
        print(f"META_FILE:       {meta_path}")


def build_parser():
    ap = argparse.ArgumentParser(
        description="Zero-dependency Tripo 3D API v3 CLI for Bambu Lab P2S 3D printing workflows."
    )
    ap.add_argument("--api-base", default=None, help=f"Override API base URL (default: {DEFAULT_API_BASE})")
    sub = ap.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Check TRIPO_API_KEY and endpoint configuration (no API credits used)")
    p_check.set_defaults(func=cmd_check)

    p_up = sub.add_parser("upload", help="Upload a local image or 3D file via presigned URL and return file_token")
    p_up.add_argument("file", help="Path to local file (png/jpg/webp/glb/stl/...)")
    p_up.set_defaults(func=cmd_upload)

    p_st = sub.add_parser("status", help="Inspect or wait on an existing Tripo task_id")
    p_st.add_argument("task_id", help="Tripo task UUID")
    p_st.add_argument("--wait", action="store_true", help="Poll until task finishes")
    p_st.add_argument("--poll-interval", type=float, default=3.0)
    p_st.add_argument("--timeout", type=float, default=600.0)
    p_st.set_defaults(func=cmd_status)

    p_conv = sub.add_parser("convert", help="Convert a generated model or task_id to print-ready STL/3MF")
    p_conv.add_argument("--input", required=True, help="Source model URL, file_token, task_id, or local file path")
    p_conv.add_argument("--out", required=True, help="Output file path (e.g. /tmp/model.stl or /tmp/model.3mf)")
    p_conv.add_argument("--format", choices=["stl", "3mf", "glb", "obj", "fbx", "usdz"], default=None,
                        help="Target format (default: inferred from --out extension)")
    p_conv.add_argument("--no-flatten-bottom", action="store_true", help="Disable automatic bottom flattening")
    p_conv.add_argument("--flatten-threshold", type=float, default=0.01,
                        help="Bottom flattening depth threshold (default: 0.01)")
    p_conv.add_argument("--no-pivot-to-center-bottom", action="store_true",
                        help="Do not move pivot to center bottom")
    p_conv.add_argument("--face-limit", type=int, default=100000,
                        help="Target triangle budget for converted mesh (default: 100000)")
    p_conv.add_argument("--save-meta", default=None, help="Optional JSON path to save task response metadata")
    p_conv.add_argument("--poll-interval", type=float, default=3.0)
    p_conv.add_argument("--timeout", type=float, default=600.0)
    p_conv.set_defaults(func=cmd_convert)

    p_gen = sub.add_parser("generate", help="Generate a 3D model from text, image, or multiview images")
    p_gen.add_argument("--prompt", default=None, help="Text prompt for text-to-model")
    p_gen.add_argument("--image", default=None, help="Local image path, URL, or file_token for image-to-model")
    p_gen.add_argument("--front", default=None, help="Front view image path/URL/token (multiview-to-model)")
    p_gen.add_argument("--back", default=None, help="Back view image path/URL/token (multiview-to-model)")
    p_gen.add_argument("--left", default=None, help="Left view image path/URL/token (multiview-to-model)")
    p_gen.add_argument("--right", default=None, help="Right view image path/URL/token (multiview-to-model)")
    p_gen.add_argument("--model", default=None, help=f"Tripo model version (default: {DEFAULT_MODEL})")
    p_gen.add_argument("--geometry-quality", choices=["standard", "detailed"], default=None,
                       help="Geometry quality preset")
    p_gen.add_argument("--no-texture", action="store_true",
                       help="Disable texture & PBR generation (geometry-only, faster for single-color printing)")
    p_gen.add_argument("--face-limit", type=int, default=None, help="Optional face limit during generation")
    p_gen.add_argument("--preview-out", default=None, help="Optional path to download rendered preview image")
    p_gen.add_argument("--download-glb", default=None, help="Optional path to download raw generated GLB")
    p_gen.add_argument("--convert-out", default=None,
                       help="If set, immediately convert to STL/3MF and save to this path")
    p_gen.add_argument("--convert-format", choices=["stl", "3mf", "glb", "obj", "fbx", "usdz"], default=None)
    p_gen.add_argument("--convert-face-limit", type=int, default=100000,
                       help="Face limit for --convert-out (default: 100000)")
    p_gen.add_argument("--no-flatten-bottom", action="store_true")
    p_gen.add_argument("--flatten-threshold", type=float, default=0.01)
    p_gen.add_argument("--no-pivot-to-center-bottom", action="store_true")
    p_gen.add_argument("--save-meta", default=None, help="Save task_id & URLs to JSON for later reuse")
    p_gen.add_argument("--poll-interval", type=float, default=3.0)
    p_gen.add_argument("--timeout", type=float, default=600.0)
    p_gen.set_defaults(func=cmd_generate)

    return ap


def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
