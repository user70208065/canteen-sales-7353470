"use strict";

const form = document.querySelector("#pos");
const fields = Array.from(form.querySelectorAll("[data-product]"));
const addPortions = Array.from(form.querySelectorAll("[data-add-portion]"), button => ({
    button,
    field: document.getElementById(button.getAttribute("aria-controls"))
}));
const send = document.querySelector("#send");
const result = document.querySelector("#result");
const link = document.querySelector("#sale-link");
const next = document.querySelector("#new-ticket");
const ticketItems = document.querySelector("#ticket-items");
const emptyTicket = document.querySelector("#empty-ticket");
const total = document.querySelector("#ticket-total");
const categories = form.querySelector(".pos-categories");
const catalog = form.querySelector("#pos-grid");
const controls = form.querySelector(".ticket-controls");
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const ticketRows = new Map();
const format = new Intl.NumberFormat("ru-RU", {style: "currency", currency: "RUB"});
const storageKey = "canteen.receipt." + form.dataset.user;
let receipt = null;
let busy = false;
let acknowledged = false;

function selection() {
    return fields.filter(field => Number(field.value) > 0).map(field => ({
        product_id: Number(field.dataset.product), quantity: Number(field.value),
        unit_price_cents: Math.round(Number(field.dataset.price) * 100)
    }));
}

function animate(element, keyframes, duration) {
    if (reducedMotion.matches) return;
    element.getAnimations().forEach(animation => animation.cancel());
    element.animate(keyframes, {duration, easing: "ease-out"});
}

function setStatus(message, state) {
    result.dataset.state = state;
    result.textContent = message;
    if (state === "success" || state === "price" || state === "error") {
        animate(result, [
            {opacity: 0, transform: "translateY(4px)"},
            {opacity: 1, transform: "translateY(0)"}
        ], 190);
    }
}

function redraw() {
    let cents = 0;
    let cursor = ticketItems.firstElementChild;

    for (const field of fields) {
        const quantity = Number(field.value);
        let row = ticketRows.get(field);

        if (!Number.isInteger(quantity) || quantity <= 0) {
            if (row) {
                if (cursor === row) cursor = row.nextElementSibling;
                row.remove();
                ticketRows.delete(field);
            }
            continue;
        }

        const lineCents = Math.round(Number(field.dataset.price) * 100) * quantity;
        const isNew = !row;
        if (isNew) {
            row = document.createElement("li");
            row.className = "ticket-line";
            const name = document.createElement("span");
            const amount = document.createElement("span");
            amount.className = "ticket-line-amount";
            row.append(name, amount);
            ticketRows.set(field, row);
        }
        if (row !== cursor) ticketItems.insertBefore(row, cursor);
        cursor = row.nextElementSibling;

        const nameText = field.dataset.name + " × " + quantity;
        const amountText = format.format(lineCents / 100);
        const [name, amount] = row.children;
        const changed = name.textContent !== nameText || amount.textContent !== amountText;
        if (changed) {
            name.textContent = nameText;
            amount.textContent = amountText;
            if (isNew) {
                animate(row, [
                    {opacity: 0, transform: "translateY(6px)"},
                    {opacity: 1, transform: "translateY(0)"}
                ], 160);
            } else {
                animate(row, [{backgroundColor: "var(--tint)"}, {backgroundColor: "transparent"}], 220);
            }
        }
        cents += lineCents;
    }

    for (const {button, field} of addPortions) {
        button.disabled = field.disabled || field.readOnly || Number(field.value) >= Number(field.max);
    }
    emptyTicket.hidden = ticketRows.size > 0;
    total.textContent = format.format(cents / 100);
    send.disabled = busy || (!receipt && !selection().length);
}

function lockFields() {
    fields.forEach(field => { field.readOnly = true; });
}

function displayPrice(field, cents) {
    field.dataset.price = (cents / 100).toFixed(2);
    field.closest(".pos-row").querySelector(".unit-price").textContent = format.format(cents / 100);
}

function savePending() {
    sessionStorage.setItem(storageKey, JSON.stringify(receipt));
}

if (categories) {
    const categoryButtons = categories.querySelectorAll("[data-category-filter]");
    const tiles = catalog.querySelectorAll("[data-category]");
    let activeCategory = categories.querySelector('[aria-pressed="true"]');

    categoryButtons.forEach(button => {
        button.addEventListener("click", () => {
            if (button === activeCategory) return;
            activeCategory.setAttribute("aria-pressed", "false");
            button.setAttribute("aria-pressed", "true");
            activeCategory = button;
            const category = button.dataset.categoryFilter;
            tiles.forEach(tile => { tile.hidden = Boolean(category) && tile.dataset.category !== category; });
            animate(catalog, [{opacity: 0, transform: "translateY(4px)"}, {opacity: 1}], 160);
        });
    });
    categories.hidden = false;
}

new ResizeObserver(() => {
    document.documentElement.style.setProperty("--ticket-dock-height", controls.offsetHeight + "px");
}).observe(controls);

try {
    receipt = JSON.parse(sessionStorage.getItem(storageKey));
    if (receipt) {
        for (const field of fields) {
            const line = receipt.items.find(item => item.product_id === Number(field.dataset.product));
            field.value = line ? line.quantity : 0;
            if (line && Number.isInteger(line.unit_price_cents)) displayPrice(field, line.unit_price_cents);
        }
        lockFields();
        setStatus("Сохранён отправленный чек. Повторите отправку, чтобы узнать результат.", "info");
        send.textContent = "Повторить отправку";
    }
} catch {
    receipt = null;
}

redraw();
form.addEventListener("input", redraw);
addPortions.forEach(({button, field}) => {
    button.addEventListener("click", () => {
        field.stepUp();
        field.dispatchEvent(new Event("input", {bubbles: true}));
    });
});
next.addEventListener("click", () => {
    sessionStorage.removeItem(storageKey);
    location.reload();
});

form.addEventListener("submit", async event => {
    event.preventDefault();
    if (busy) return;
    if (!receipt) {
        const items = selection();
        if (!items.length || items.length > Number(form.dataset.limit)) {
            setStatus("Выберите от 1 до " + form.dataset.limit + " разных блюд.", "error");
            return;
        }
        receipt = {receipt_id: crypto.randomUUID(), items};
        try { savePending(); } catch { /* The current page retains the receipt for retries. */ }
    }

    lockFields();
    busy = true;
    redraw();
    send.textContent = "Чек отправляется…";
    setStatus("Чек отправляется…", "info");
    let actionLabel = "Повторить отправку";

    try {
        const response = await fetch(form.dataset.url, {
            method: "POST", credentials: "omit",
            headers: {"Content-Type":"application/json", "Authorization":"Bearer " + form.dataset.token},
            body: JSON.stringify(receipt)
        });
        const body = await response.json();
        if (response.ok) {
            acknowledged = true;
            setStatus((body.created ? "Продажа записана. " : "Чек уже учтён. ") + "№" + body.sale_id + " · " + format.format(Number(body.total)), "success");
            link.href = body.sale_url;
            link.hidden = false;
            next.hidden = false;
        } else if (body.code === "price_changed") {
            for (const field of fields) {
                const cents = body.unit_prices_cents[field.dataset.product];
                if (Number.isInteger(cents)) displayPrice(field, cents);
                field.readOnly = false;
            }
            receipt = null;
            try { sessionStorage.removeItem(storageKey); } catch { /* Storage may be disabled. */ }
            setStatus(body.error, "price");
            actionLabel = "Подтвердить новую сумму";
        } else {
            setStatus(body.error || "Сайт вернул ошибку. Повторите отправку.", "error");
            if ([400,403,409,413,415].includes(response.status) && !acknowledged) next.hidden = false;
        }
    } catch {
        setStatus("Связь прервалась. Повторите отправку этого же чека.", "error");
    } finally {
        busy = false;
        send.textContent = actionLabel;
        redraw();
    }
});
