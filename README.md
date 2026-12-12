# ComfyUI_MinimaxH3_Style_Selector

[Português brasileiro](README_PTBR.md)

A visual style prompt selector for MiniMax H3 Image. The catalog includes 600 styles, preserving all 397 names and IDs from Krea2 Style Selector and adding 203 presets covering photography, animation, traditional arts, and graphic design.

<img width="1230" height="951" alt="image" src="https://github.com/user-attachments/assets/46acf814-660a-49aa-b969-bc08652db594" />


## Usage

1. Place this folder in `ComfyUI/custom_nodes` and restart ComfyUI.
2. Add **ComfyUI_MinimaxH3_Style_Selector** under **MiniMax → Style**.
3. Use the style dropdown, navigation buttons, or gallery. In the gallery, you can search, sort, save favorites, and copy prompts.
4. In **Concatenate Text**, put your scene description in `string_a` and connect `style_prompt` to `string_b`. End the scene with a period and set the delimiter to a single space. Connect the result to `prompt` on **MiniMax H3 Image Conditioning**. The `style_name` output provides the preset name.

After updating the catalog, restart ComfyUI and refresh the browser tab. To compare styles, keep the scene and seed fixed and leave art direction out of the scene description. Each preset supplies its own medium, reference and visual details.

Each prompt describes the style in English. The previews use the same description of a young adult woman in her bedroom so you can compare styles. The gallery images were generated with ImageGen and are stored locally as 1254 × 1254 WebP files. Where the generator declined a direct reference, the preview demonstrates the style's visual techniques in an original image.

## Generate previews locally with MiniMax H3 Image

With the `ComfyUI_MinimaxH3_Style_Selector` workflow saved in the ComfyUI instance on port 8188, run the script with your ComfyUI installation's Python interpreter.

```sh
python scripts/generate_previews.py
```

Use `--style ghibli-style` to generate a single preview or `--workflow PATH` to point to a workflow saved under another profile. The script waits for the queue to become idle, submits one image at a time, and skips files it has already validated. The gallery and selector use a local catalog and local previews.

## Credits

- The node controls and gallery were adapted from [Krea2 Style Selector](https://github.com/futurediffusion/Krea2-styles-Comfy-ui-Node), based on the original architecture by [XAV-Games](https://github.com/XAV-Games/comfyui-xav-anima-style-selector). See the [MIT license](LICENSE).
- The inherited style names come from [Clio Style Preview](https://github.com/lumenastrum/clio-style-preview). The Krea2 project credits the community style set compiled by `u/Dear-Spend-2865`.
- The prompts were written for MiniMax H3 Image using references for each style. Their structure follows the [MiniMax prompt guide](https://github.com/MiniMax-AI/MiniMax-H3-Image/tree/main/skills/h3-image-prompt-writing). See the [catalog references](docs/referencias.tsv).
