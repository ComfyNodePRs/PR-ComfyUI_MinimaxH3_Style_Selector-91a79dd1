"""Render style previews with the saved MiniMax H3 Image workflow."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
import uuid

from PIL import Image

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_NAME = "ComfyUI_MinimaxH3_Style_Selector"
DEFAULT_WORKFLOW = ROOT.parents[1] / "user" / "default" / "workflows" / f"{WORKFLOW_NAME}.json"
SUBJECT = (
    "A young adult woman with shoulder-length dark hair sits cross-legged on her bed in her bedroom, "
    "looking toward the viewer. She wears a loose sweater and jeans. A window on the left, a bedside "
    "lamp, a few books and a small plant frame the scene. Eye-level medium-wide view with the woman "
    "and bedroom both clearly visible."
)
TRANSIENT_HTTP = {408, 429, 500, 502, 503, 504}
IMAGE_DESCRIPTION = 270  # EXIF tag used to keep the workflow fingerprint in the WebP itself.


class InvalidPreview(RuntimeError):
    pass


def read_styles(catalog: Path, parts: list[Path]) -> dict[str, str]:
    records = []
    if parts:
        for part in parts:
            with part.open(encoding="utf-8-sig", newline="") as handle:
                for line, row in enumerate(csv.reader(handle, delimiter="\t", quoting=csv.QUOTE_NONE), 1):
                    if not row:
                        continue
                    if len(row) != 4:
                        raise ValueError(f"{part}:{line} needs four TSV fields")
                    style_id, _name, _category, prompt = row
                    records.append((style_id, prompt))
    else:
        records = [(item["id"], item["prompt"]) for item in json.loads(catalog.read_text(encoding="utf-8-sig"))]

    styles = {}
    for style_id, prompt in records:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", style_id):
            raise ValueError(f"Invalid style ID {style_id!r}")
        if style_id in styles:
            raise ValueError(f"Duplicate style ID {style_id!r}")
        if not prompt.strip():
            raise ValueError(f"Style {style_id!r} has an empty prompt")
        styles[style_id] = prompt.strip()
    return styles


def load_workflow(path: Path) -> tuple[dict, str, str]:
    workflow = json.loads(path.read_text(encoding="utf-8-sig"))
    links = {link[0]: [str(link[1]), link[2]] for link in workflow["links"]}
    graph = {}
    for node in workflow["nodes"]:
        node_id = str(node["id"])
        if node.get("mode", 0) != 0:
            raise ValueError(f"Workflow node {node_id} is bypassed or disabled")
        inputs = {
            key: value
            for key, value in node.get("widgets_values_named", {}).items()
            if key != "control_after_generate"
        }
        if node.get("widgets_values") and not inputs:
            raise ValueError(f"Workflow node {node_id} lacks named widget values")
        for slot in node.get("inputs", []):
            if slot.get("link") is not None:
                inputs[slot["name"]] = links[slot["link"]]
        graph[node_id] = {"class_type": node["type"], "inputs": inputs}

    conditioning = [key for key, node in graph.items() if node["class_type"] == "MiniMaxH3ImageConditioning"]
    save_image = [key for key, node in graph.items() if node["class_type"] == "SaveImageAdvanced"]
    if len(conditioning) != 1 or len(save_image) != 1:
        raise ValueError("The workflow needs one MiniMaxH3ImageConditioning and one SaveImageAdvanced")
    return graph, conditioning[0], save_image[0]


class ComfyUI:
    def __init__(self, base_url: str):
        url = urlsplit(base_url)
        if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Use a local ComfyUI URL such as http://127.0.0.1:8188")
        self.url = base_url.rstrip("/")

    def request(self, route: str, *, payload: dict | None = None) -> bytes:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(self.url + route, data=body, headers={"Content-Type": "application/json"})
        attempts = 3 if payload is None else 1
        for attempt in range(attempts):
            try:
                with urlopen(request, timeout=30) as response:
                    return response.read()
            except HTTPError as error:
                if error.code not in TRANSIENT_HTTP or attempt + 1 == attempts:
                    detail = error.read().decode("utf-8", errors="replace")
                    raise RuntimeError(f"ComfyUI {route} returned HTTP {error.code}: {detail}") from error
            except (URLError, TimeoutError, ConnectionError) as error:
                if attempt + 1 == attempts:
                    raise RuntimeError(f"Could not reach ComfyUI {route}: {error}") from error
            time.sleep(2 ** attempt)

    def history(self, job_id: str) -> dict | None:
        return json.loads(self.request(f"/history/{job_id}")).get(job_id)

    def queue(self) -> list:
        queue = json.loads(self.request("/queue"))
        return queue["queue_running"] + queue["queue_pending"]

    def submit(self, graph: dict, job_id: str) -> None:
        result = json.loads(self.request("/prompt", payload={"prompt": graph, "prompt_id": job_id}))
        if result.get("prompt_id") != job_id:
            raise RuntimeError(f"ComfyUI returned an unexpected job ID: {result}")


@contextmanager
def lock_output(path: Path):
    with path.open("a+b") as handle:
        try:
            if sys.platform == "win32":
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError("Another preview generator is using this output directory") from error
        yield


def wait_job(comfy: ComfyUI, job_id: str, poll: float) -> dict | None:
    job = comfy.history(job_id)
    while job is None:
        if not any(item[1] == job_id for item in comfy.queue()):
            return comfy.history(job_id)  # The job may have finished after the first lookup.
        time.sleep(poll)
        job = comfy.history(job_id)
    return job


def workflow_fingerprint(graph: dict) -> str:
    data = json.dumps(graph, sort_keys=True, separators=(",", ":")).encode()
    return "MiniMax H3 preview " + hashlib.sha256(data).hexdigest()


def job_matches(job: dict, graph: dict) -> bool:
    actual = job["prompt"][2]
    return actual.keys() == graph.keys() and all(
        actual[key]["class_type"] == node["class_type"] and actual[key]["inputs"] == node["inputs"]
        for key, node in graph.items()
    )


def preview_matches(path: Path, size: int, fingerprint: str) -> bool:
    try:
        with Image.open(path) as image:
            return (
                image.format == "WEBP"
                and image.size == (size, size)
                and image.getexif().get(IMAGE_DESCRIPTION) == fingerprint
            )
    except OSError:
        return False


def save_preview(
    comfy: ComfyUI, job: dict, save_node: str, path: Path, render_size: int, preview_size: int, fingerprint: str
) -> None:
    images = job.get("outputs", {}).get(save_node, {}).get("images", [])
    if len(images) != 1:
        raise InvalidPreview(f"Expected one preview from SaveImageAdvanced, got {len(images)}")
    image_data = comfy.request(f"/view?{urlencode(images[0])}")
    with Image.open(io.BytesIO(image_data)) as source:
        if source.size != (render_size, render_size):
            width, height = source.size
            raise InvalidPreview(f"Expected a {render_size}x{render_size} source, got {width}x{height}")
        image = source.convert("RGB")
    image.thumbnail((preview_size, preview_size), Image.Resampling.LANCZOS)
    metadata = Image.Exif()
    metadata[IMAGE_DESCRIPTION] = fingerprint
    temp = path.with_suffix(".webp.tmp")
    image.save(temp, format="WEBP", quality=86, method=6, exif=metadata)
    temp.replace(path)


def checked_status(job: dict) -> str | None:
    status = job["status"]
    if status["status_str"] == "success":
        return None
    for event, details in status.get("messages", []):
        if event == "execution_interrupted":
            return "ComfyUI interrupted the job"
        if event == "execution_error":
            return (details.get("exception_message") or "ComfyUI execution failed").strip()
    return f"ComfyUI job status: {status['status_str']}"


def run(args: argparse.Namespace) -> int:
    styles = read_styles(args.catalog, args.part)
    selected = dict.fromkeys(args.style) if args.style else styles
    for style_id in selected:
        if style_id not in styles:
            raise ValueError(f"Unknown style ID {style_id!r}")

    graph, conditioning, save_node = load_workflow(args.workflow)
    conditioning_inputs = graph[conditioning]["inputs"]
    save_inputs = graph[save_node]["inputs"]
    render_size = conditioning_inputs["width"]
    if render_size <= 0 or render_size != conditioning_inputs["height"]:
        raise ValueError("Set explicit, equal width and height on the MiniMax H3 Image Conditioning node")
    preview_size = min(render_size, args.preview_size)
    subject = args.subject or conditioning_inputs["prompt"].strip() or SUBJECT
    prefix = save_inputs["filename_prefix"].replace("\\", "/").rpartition("/")[0]

    def prepare_style(style_id: str) -> str:
        conditioning_inputs["prompt"] = f"{subject}\n\n{styles[style_id]}"
        save_inputs["filename_prefix"] = f"{prefix}/{style_id}" if prefix else style_id
        return workflow_fingerprint(graph)

    comfy = ComfyUI(args.url)
    args.output.mkdir(parents=True, exist_ok=True)

    output_digest = hashlib.sha256(str(args.output.resolve()).casefold().encode()).hexdigest()[:20]
    state_dir = Path(tempfile.gettempdir()) / f"minimax-style-previews-{output_digest}"
    state_dir.mkdir(exist_ok=True)
    state_file = state_dir / "job.json"

    with lock_output(state_dir / "worker.lock"):
        if args.import_job:
            style_id, separator, job_id = args.import_job.partition("=")
            if not separator or style_id not in styles:
                raise ValueError("Use --import-job STYLE_ID=PROMPT_UUID with a style in the catalog")
            job_id = str(uuid.UUID(job_id))
            destination = args.output / f"{style_id}.webp"
            fingerprint = prepare_style(style_id)
            job = wait_job(comfy, job_id, args.poll)
            if job is None:
                raise RuntimeError(f"Job {job_id} is absent from ComfyUI's queue and history")
            if not job_matches(job, graph):
                raise RuntimeError(f"Job {job_id} does not match the saved workflow and prompt for {style_id}")
            failure = checked_status(job)
            if failure:
                raise RuntimeError(f"{style_id}: {failure}")
            if preview_matches(destination, preview_size, fingerprint):
                print(f"{style_id}: preview already exists", flush=True)
                return 0
            save_preview(comfy, job, save_node, destination, render_size, preview_size, fingerprint)
            print(f"{style_id}: saved {destination}", flush=True)
            return 0

        saved = 0
        pending = json.loads(state_file.read_text(encoding="utf-8")) if state_file.is_file() else None
        if pending and pending["url"] != comfy.url:
            raise RuntimeError(f"Resume the active job on {pending['url']} before using another ComfyUI server")
        if pending and pending["style_id"] not in styles:
            print(f"Job {pending['job_id']} is for a style outside this catalog and remains in ComfyUI", flush=True)
            state_file.unlink()
            pending = None

        for style_id in dict.fromkeys(([pending["style_id"]] if pending else []) + list(selected)):
            destination = args.output / f"{style_id}.webp"
            fingerprint = prepare_style(style_id)
            existing_preview = preview_matches(destination, preview_size, fingerprint)
            job = None
            if pending and pending["style_id"] == style_id:
                pending_id = pending["job_id"]
                if not existing_preview and pending.get("fingerprint", fingerprint) == fingerprint:
                    print(f"{style_id}: checking job {pending_id}", flush=True)
                    job = wait_job(comfy, pending_id, args.poll)
                    if job is not None and not job_matches(job, graph):
                        job = None
                if job is None:
                    if not existing_preview:
                        print(f"{style_id}: previous job is absent or no longer matches the saved workflow", flush=True)
                    state_file.unlink()
                pending = None
            if existing_preview:
                continue
            if job is None:
                if style_id not in selected:
                    continue
                if comfy.queue():
                    print("Waiting for the ComfyUI queue to become idle", flush=True)
                    while comfy.queue():
                        time.sleep(args.poll)
                job_id = str(uuid.uuid4())
                state = {"style_id": style_id, "job_id": job_id, "url": comfy.url, "fingerprint": fingerprint}
                temp = state_file.with_suffix(".tmp")
                temp.write_text(json.dumps(state), encoding="utf-8")
                temp.replace(state_file)
                print(f"{style_id}: submitting job {job_id}", flush=True)
                comfy.submit(graph, job_id)
                job = wait_job(comfy, job_id, args.poll)
                if job is None:
                    raise RuntimeError(f"Job {job_id} disappeared from ComfyUI's queue")
                if not job_matches(job, graph):
                    raise RuntimeError(f"ComfyUI changed the saved workflow or prompt for {style_id}")
            failure = checked_status(job)
            if failure:
                state_file.unlink()
                raise RuntimeError(f"{style_id}: {failure}")
            try:
                save_preview(comfy, job, save_node, destination, render_size, preview_size, fingerprint)
            except InvalidPreview:
                state_file.unlink()
                raise
            state_file.unlink()
            saved += 1
            print(f"{style_id}: saved {destination}", flush=True)
            if args.limit is not None and saved >= args.limit:
                break

    print(f"Saved {saved} new previews", flush=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8188")
    parser.add_argument("--workflow", type=Path, default=DEFAULT_WORKFLOW)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--catalog", type=Path, default=ROOT / "js" / "data.json")
    source.add_argument("--part", action="append", type=Path, default=[], help="Read a TSV part (repeatable)")
    parser.add_argument("--output", type=Path, default=ROOT / "js" / "images" / "styles")
    parser.add_argument("--preview-size", type=int, default=1024, help="Maximum WebP width and height (default 1024)")
    parser.add_argument("--subject", help="Override the saved scene description")
    parser.add_argument("--style", action="append", help="Generate only this style ID (repeatable)")
    parser.add_argument("--limit", type=int, help="Stop after this many new previews")
    parser.add_argument("--poll", type=float, default=2.0, help="Queue polling interval in seconds")
    parser.add_argument("--import-job", help="Save a preview from an existing ComfyUI job, STYLE_ID=PROMPT_UUID")
    args = parser.parse_args()
    if args.poll <= 0 or args.preview_size <= 0 or (args.limit is not None and args.limit <= 0):
        parser.error("--poll, --preview-size and --limit must be positive")
    try:
        return run(args)
    except KeyboardInterrupt:
        print("Stopped. A submitted job can be picked up on the next run.", file=sys.stderr, flush=True)
        return 130
    except (KeyError, OSError, RuntimeError, ValueError) as error:
        print(f"Preview generation stopped: {error}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
