from .nodes import MiniMaxH3StyleSelectorExtension

WEB_DIRECTORY = "./js"


async def comfy_entrypoint():
    return MiniMaxH3StyleSelectorExtension()
