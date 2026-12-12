const FAVORITES_KEY = "minimax-h3-style-selector-favorites-v1";
const PAGE_SIZE = 60;
const elements = {
    search: document.querySelector("#search"), sort: document.querySelector("#sort"),
    favorites: document.querySelector("#favorites"), random: document.querySelector("#random"),
    stats: document.querySelector("#stats"), status: document.querySelector("#status"),
    grid: document.querySelector("#grid"), more: document.querySelector("#more"),
    lightbox: document.querySelector("#lightbox"), image: document.querySelector("#large-image"),
    name: document.querySelector("#lightbox-name"), prompt: document.querySelector("#lightbox-prompt"),
    counter: document.querySelector("#counter"), favoriteStyle: document.querySelector("#favorite-style"),
};
let styles = [];
let filtered = [];
let visibleCount = PAGE_SIZE;
let lightboxIndex = -1;
let favoritesOnly = false;
let favorites = loadFavorites();
let debounceTimer;

function loadFavorites() {
    try {
        const value = JSON.parse(localStorage.getItem(FAVORITES_KEY) || "[]");
        return new Set(Array.isArray(value) ? value.filter((item) => typeof item === "string") : []);
    } catch {
        return new Set();
    }
}

function saveFavorites() {
    try {
        localStorage.setItem(FAVORITES_KEY, JSON.stringify([...favorites]));
    } catch (error) {
        console.warn("[MiniMax H3 Style Gallery] Could not save favorites", error);
    }
}

function imageUrl(style) {
    return new URL(style.image, location.href).href;
}

function selectStyle(style) {
    parent.postMessage({ type: "minimaxH3StyleSelection", id: style.id }, location.origin);
}

async function copyText(text, button) {
    try {
        await navigator.clipboard.writeText(text);
        const previous = button.textContent;
        button.textContent = "Copied";
        setTimeout(() => { button.textContent = previous; }, 1000);
    } catch (error) {
        console.error("[MiniMax H3 Style Gallery] Clipboard write failed", error);
        button.textContent = "Copy failed";
    }
}

function toggleFavorite(id) {
    const wasOpen = elements.lightbox.classList.contains("open");
    favorites.has(id) ? favorites.delete(id) : favorites.add(id);
    saveFavorites();
    applyFilters();
    if (wasOpen) {
        const newIndex = filtered.findIndex((style) => style.id === id);
        if (newIndex < 0) closeLightbox();
        else { lightboxIndex = newIndex; updateLightbox(); }
    }
}

function makeButton(label, className, action) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = className;
    button.textContent = label;
    button.addEventListener("click", (event) => {
        event.stopPropagation();
        action(button);
    });
    return button;
}

function makeCard(style) {
    const card = document.createElement("article");
    card.className = "card";
    const preview = document.createElement("button");
    preview.type = "button";
    preview.className = "preview-button";
    preview.setAttribute("aria-label", `View ${style.name}`);
    preview.addEventListener("click", () => openLightbox(style.id));
    const unavailable = document.createElement("span");
    unavailable.className = "preview-unavailable";
    unavailable.textContent = "Preview unavailable";
    const image = document.createElement("img");
    image.className = "preview";
    image.loading = "lazy";
    image.decoding = "async";
    image.alt = "";
    image.addEventListener("error", () => image.hidden = true);
    image.src = imageUrl(style);
    preview.append(unavailable, image);
    const body = document.createElement("div");
    body.className = "body";
    const name = document.createElement("div");
    name.className = "name";
    name.textContent = style.name;
    name.title = style.name;
    const prompt = document.createElement("div");
    prompt.className = "prompt";
    prompt.textContent = style.prompt;
    const actions = document.createElement("div");
    actions.className = "actions";
    const select = makeButton("Select", "small", () => selectStyle(style));
    const copy = makeButton("Copy prompt", "small", (button) => copyText(style.prompt, button));
    const isFavorite = favorites.has(style.id);
    const favorite = makeButton(isFavorite ? "★" : "☆", `small fav${isFavorite ? " on" : ""}`, () => toggleFavorite(style.id));
    favorite.title = isFavorite ? "Remove favorite" : "Add favorite";
    favorite.setAttribute("aria-label", favorite.title);
    favorite.setAttribute("aria-pressed", String(isFavorite));
    actions.append(select, copy, favorite);
    body.append(name, prompt, actions);
    card.append(preview, body);
    return card;
}

function render() {
    elements.grid.replaceChildren();
    const shown = filtered.slice(0, visibleCount);
    const fragment = document.createDocumentFragment();
    shown.forEach((style) => fragment.append(makeCard(style)));
    elements.grid.append(fragment);
    elements.status.hidden = filtered.length > 0;
    elements.status.textContent = styles.length ? "No styles match the current search." : "Loading local MiniMax H3 styles...";
    elements.more.hidden = visibleCount >= filtered.length;
    elements.stats.textContent = `${shown.length} of ${filtered.length} styles`;
    elements.favorites.classList.toggle("active", favoritesOnly);
    elements.favorites.setAttribute("aria-pressed", String(favoritesOnly));
    elements.random.disabled = filtered.length === 0;
}

function applyFilters() {
    const query = elements.search.value.trim().toLocaleLowerCase();
    filtered = styles.filter((style) => {
        if (favoritesOnly && !favorites.has(style.id)) return false;
        return !query || style.name.toLocaleLowerCase().includes(query) || style.prompt.toLocaleLowerCase().includes(query);
    });
    if (elements.sort.value === "az") filtered.sort((a, b) => a.name.localeCompare(b.name));
    if (elements.sort.value === "za") filtered.sort((a, b) => b.name.localeCompare(a.name));
    if (elements.sort.value === "original") filtered.sort((a, b) => a.order - b.order);
    visibleCount = PAGE_SIZE;
    render();
}

function openLightbox(id) {
    lightboxIndex = filtered.findIndex((style) => style.id === id);
    if (lightboxIndex < 0) return;
    updateLightbox();
    elements.lightbox.classList.add("open");
    document.body.style.overflow = "hidden";
    document.querySelector("#close").focus();
}

function closeLightbox() {
    elements.lightbox.classList.remove("open");
    elements.image.removeAttribute("src");
    document.body.style.overflow = "";
    elements.grid.querySelectorAll(".preview-button")[lightboxIndex]?.focus();
    lightboxIndex = -1;
}

function moveLightbox(delta) {
    if (!filtered.length) return;
    lightboxIndex = (lightboxIndex + delta + filtered.length) % filtered.length;
    updateLightbox();
}

function updateLightbox() {
    const style = filtered[lightboxIndex];
    if (!style) return;
    elements.image.hidden = false;
    elements.image.src = imageUrl(style);
    elements.image.alt = `Preview of ${style.name}`;
    elements.name.textContent = style.name;
    elements.prompt.textContent = style.prompt;
    elements.counter.textContent = `${lightboxIndex + 1} / ${filtered.length}`;
    elements.favoriteStyle.textContent = favorites.has(style.id) ? "Remove favorite" : "Add favorite";
}

elements.search.addEventListener("input", () => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(applyFilters, 180);
});
elements.sort.addEventListener("change", applyFilters);
elements.favorites.addEventListener("click", () => { favoritesOnly = !favoritesOnly; applyFilters(); });
elements.random.addEventListener("click", () => {
    if (filtered.length) openLightbox(filtered[Math.floor(Math.random() * filtered.length)].id);
});
elements.more.addEventListener("click", () => { visibleCount += PAGE_SIZE; render(); });
document.querySelector("#close").addEventListener("click", closeLightbox);
document.querySelector("#previous").addEventListener("click", () => moveLightbox(-1));
document.querySelector("#next").addEventListener("click", () => moveLightbox(1));
document.querySelector("#select-style").addEventListener("click", () => selectStyle(filtered[lightboxIndex]));
document.querySelector("#copy-prompt").addEventListener("click", (event) => copyText(filtered[lightboxIndex].prompt, event.currentTarget));
document.querySelector("#copy-name").addEventListener("click", (event) => copyText(filtered[lightboxIndex].name, event.currentTarget));
elements.favoriteStyle.addEventListener("click", () => toggleFavorite(filtered[lightboxIndex].id));
elements.image.addEventListener("error", () => elements.image.hidden = true);
elements.lightbox.addEventListener("click", (event) => { if (event.target === elements.lightbox) closeLightbox(); });
document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
        if (elements.lightbox.classList.contains("open")) closeLightbox();
        else parent.postMessage({ type: "minimaxH3CloseGallery" }, location.origin);
        return;
    }
    if (!elements.lightbox.classList.contains("open")) return;
    if (event.key === "ArrowLeft") moveLightbox(-1);
    if (event.key === "ArrowRight") moveLightbox(1);
});

fetch("data.json").then((response) => {
    if (!response.ok) throw new Error(`data.json returned ${response.status}`);
    return response.json();
}).then((value) => {
    if (!Array.isArray(value) || !value.length) throw new Error("data.json is empty");
    styles = value;
    applyFilters();
}).catch((error) => {
    elements.status.textContent = `Could not load local style data: ${error.message}`;
    console.error("[MiniMax H3 Style Gallery]", error);
});
