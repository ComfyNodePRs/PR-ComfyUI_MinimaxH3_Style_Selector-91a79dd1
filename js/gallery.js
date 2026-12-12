import { app } from "/scripts/app.js";

const DATA_URL = new URL("./data.json", import.meta.url);
const GALLERY_URL = new URL("./gallery.html", import.meta.url);
let stylesPromise;

function loadStyles() {
    if (!stylesPromise) {
        stylesPromise = fetch(DATA_URL).then((response) => {
            if (!response.ok) throw new Error(`MiniMax H3 data request failed: ${response.status}`);
            return response.json();
        }).then((styles) => {
            if (!Array.isArray(styles) || !styles.length) throw new Error("MiniMax H3 data is empty");
            return styles;
        }).catch((error) => {
            stylesPromise = undefined;
            throw error;
        });
    }
    return stylesPromise;
}

function openGallery(onSelect) {
    const previousFocus = document.activeElement;
    const modal = document.createElement("div");
    modal.setAttribute("role", "dialog");
    modal.setAttribute("aria-modal", "true");
    modal.setAttribute("aria-label", "MiniMax H3 style gallery");
    modal.style.cssText = "position:fixed;inset:0;background:#09090dcc;z-index:10000;display:flex";
    const iframe = document.createElement("iframe");
    iframe.src = GALLERY_URL.href;
    iframe.title = "MiniMax H3 style gallery";
    iframe.style.cssText = "width:100%;height:100%;border:0";
    const close = document.createElement("button");
    close.type = "button";
    close.textContent = "Close";
    close.title = "Close gallery";
    close.style.cssText = "position:fixed;right:18px;top:15px;z-index:10001;padding:9px 14px;border:1px solid #ffffff44;border-radius:8px;background:#174c47;color:white;font-weight:700;cursor:pointer";
    modal.append(iframe, close);
    document.body.append(modal);
    close.focus();
    const cleanup = () => {
        window.removeEventListener("message", handleMessage);
        window.removeEventListener("keydown", handleKey);
        modal.remove();
        previousFocus?.focus();
    };
    const handleMessage = (event) => {
        if (event.source !== iframe.contentWindow || event.origin !== GALLERY_URL.origin) return;
        if (event.data?.type === "minimaxH3CloseGallery") cleanup();
        if (event.data?.type !== "minimaxH3StyleSelection") return;
        if (typeof event.data.id !== "string") return;
        onSelect(event.data.id);
        cleanup();
    };
    const handleKey = (event) => {
        if (event.key === "Escape") cleanup();
    };
    close.addEventListener("click", cleanup, { once: true });
    window.addEventListener("message", handleMessage);
    window.addEventListener("keydown", handleKey);
}

app.registerExtension({
    name: "MiniMaxH3.StyleSelector",
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.name !== "MiniMaxH3StyleSelector") return;
        const originalCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            originalCreated?.apply(this, arguments);
            const node = this;
            const styleWidget = node.widgets?.find((widget) => widget.name === "style_id");
            if (!styleWidget) {
                console.error("[MiniMax H3 Style Selector] style_id widget was not created");
                return;
            }
            node.minimaxImage = new Image();
            node.minimaxImage.decoding = "async";
            const redraw = () => node.graph?.setDirtyCanvas(true, true);
            node.minimaxImage.onload = redraw;
            node.minimaxImage.onerror = redraw;
            node.minimaxState = { styles: [], byId: new Map(), index: -1, warning: "Loading styles..." };
            const originalCallback = styleWidget.callback;

            const selectId = (id, warnIfMissing = false) => {
                const state = node.minimaxState;
                let index = state.styles.findIndex((style) => style.id === id);
                if (index < 0 && state.styles.length) {
                    index = 0;
                    if (warnIfMissing) {
                        state.warning = `Saved style '${id}' no longer exists; using the first style.`;
                        console.warn(`[MiniMax H3 Style Selector] ${state.warning}`);
                    }
                } else {
                    state.warning = "";
                }
                const style = state.styles[index];
                if (!style) return;
                state.index = index;
                const changed = styleWidget.value !== style.id;
                styleWidget.value = style.id;
                if (changed) originalCallback?.call(styleWidget, style.id);
                const url = new URL(style.image, import.meta.url).href;
                if (node.minimaxImage.src !== url) node.minimaxImage.src = url;
                redraw();
            };
            const move = (delta) => {
                const count = node.minimaxState.styles.length;
                if (!count) return;
                selectId(node.minimaxState.styles[(node.minimaxState.index + delta + count) % count].id);
            };
            node.addWidget("button", "Previous style", null, () => move(-1));
            node.addWidget("button", "Next style", null, () => move(1));
            node.addWidget("button", "Random style", null, () => {
                const styles = node.minimaxState.styles;
                if (styles.length) selectId(styles[Math.floor(Math.random() * styles.length)].id);
            });
            node.addWidget("button", "Open style gallery", null, () => openGallery((id) => selectId(id)));
            node.addCustomWidget({
                name: "style_preview",
                type: "custom_canvas",
                serialize: false,
                draw(ctx, owner, width, y) {
                    const state = owner.minimaxState;
                    const style = state.styles[state.index];
                    const margin = 10;
                    const imageWidth = width - margin * 2;
                    const imageHeight = imageWidth;
                    ctx.fillStyle = "#111217";
                    ctx.fillRect(margin, y, imageWidth, imageHeight);
                    if (owner.minimaxImage.complete && owner.minimaxImage.naturalWidth) {
                        const scale = Math.min(
                            imageWidth / owner.minimaxImage.naturalWidth,
                            imageHeight / owner.minimaxImage.naturalHeight,
                        );
                        const drawWidth = owner.minimaxImage.naturalWidth * scale;
                        const drawHeight = owner.minimaxImage.naturalHeight * scale;
                        const drawX = margin + (imageWidth - drawWidth) / 2;
                        const drawY = y + (imageHeight - drawHeight) / 2;
                        ctx.drawImage(owner.minimaxImage, drawX, drawY, drawWidth, drawHeight);
                    } else if (style && owner.minimaxImage.complete) {
                        ctx.fillStyle = "#a1a1aa";
                        ctx.font = "12px sans-serif";
                        ctx.fillText("Preview unavailable", margin + 12, y + imageHeight / 2, imageWidth - 24);
                    }
                    ctx.fillStyle = "#f4f4f5";
                    ctx.font = "600 14px sans-serif";
                    ctx.fillText(style?.name || "MiniMax H3 style unavailable", margin, y + imageHeight + 22, imageWidth);
                    ctx.fillStyle = "#a1a1aa";
                    ctx.font = "12px sans-serif";
                    const position = style ? `${state.index + 1} / ${state.styles.length}` : state.warning;
                    ctx.fillText(position, margin, y + imageHeight + 41, imageWidth);
                    if (state.warning && style) {
                        ctx.fillStyle = "#f59e0b";
                        ctx.fillText(state.warning, margin, y + imageHeight + 59, imageWidth);
                    }
                },
                computeSize(width = node.size[0]) {
                    return [width, width - 20 + 70];
                },
            });
            styleWidget.callback = (value) => {
                originalCallback?.call(styleWidget, value);
                if (node.minimaxState.styles.length && node.minimaxState.byId.has(value)) selectId(value);
            };
            const originalConfigure = node.onConfigure;
            node.onConfigure = function (...args) {
                originalConfigure?.apply(this, args);
                if (node.minimaxState.styles.length) selectId(styleWidget.value, true);
            };
            loadStyles().then((styles) => {
                node.minimaxState.styles = styles;
                node.minimaxState.byId = new Map(styles.map((style) => [style.id, style]));
                selectId(styleWidget.value, true);
                node.setSize([Math.max(node.size[0], 300), Math.max(node.size[1], 500)]);
            }).catch((error) => {
                node.minimaxState.warning = error.message;
                console.error("[MiniMax H3 Style Selector]", error);
                redraw();
            });
        };
    },
});
