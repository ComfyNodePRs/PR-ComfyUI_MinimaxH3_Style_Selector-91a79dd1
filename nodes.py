import json
import logging
from functools import cache
from pathlib import Path

from comfy_api.latest import ComfyExtension, io

DATA_PATH = Path(__file__).resolve().parent / "js" / "data.json"
LOGGER = logging.getLogger(__name__)


@cache
def load_styles():
    raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise ValueError("MiniMax H3 style catalog must contain a non-empty list")
    by_id = {}
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict) or not all(
            isinstance(item.get(key), str) and item[key].strip()
            for key in ("id", "name", "prompt")
        ):
            raise ValueError(f"Missing ID, name, or prompt in style catalog record {index}")
        if item["id"] in by_id:
            raise ValueError(f"Duplicate MiniMax H3 style ID: {item['id']}")
        by_id[item["id"]] = item
    return by_id


class MiniMaxH3StyleSelector(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        ids = list(load_styles())
        return io.Schema(
            node_id="MiniMaxH3StyleSelector",
            display_name="ComfyUI_MinimaxH3_Style_Selector",
            category="MiniMax/Style",
            description="Choose a visual style and output its reusable MiniMax H3 Image prompt.",
            inputs=[io.Combo.Input(
                "style_id",
                options=ids,
                default=ids[0],
                tooltip="Stable style ID. Use the controls or gallery to browse the styles.",
            )],
            outputs=[io.String.Output("style_prompt"), io.String.Output("style_name")],
        )

    @classmethod
    def execute(cls, style_id):
        styles = load_styles()
        style = styles.get(style_id)
        if style is None:
            style = next(iter(styles.values()))
            LOGGER.warning("MiniMax H3 style %r is missing. Using %r.", style_id, style["id"])
        return io.NodeOutput(style["prompt"], style["name"])


class MiniMaxH3StyleSelectorExtension(ComfyExtension):
    async def get_node_list(self):
        return [MiniMaxH3StyleSelector]
