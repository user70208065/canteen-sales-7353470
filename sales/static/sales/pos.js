"use strict";
const form = document.querySelector("#pos");
const fields = Array.from(form.querySelectorAll("[data-product]"));
const send = document.querySelector("#send");
const result = document.querySelector("#result");
const link = document.querySelector("#sale-link");
const next = document.querySelector("#new-ticket");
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
function redraw() {
    const list = document.querySelector("#ticket-items");
    list.replaceChildren();
    let cents = 0;
    for (const field of fields) {
        const quantity = Number(field.value);
        if (!Number.isInteger(quantity) || quantity <= 0) continue;
        const line = document.createElement("li");
        line.textContent = field.dataset.name + " × " + quantity;
        list.append(line);
        cents += Math.round(Number(field.dataset.price) * 100) * quantity;
    }
    if (!list.childElementCount) {
        const empty = document.createElement("li");
        empty.textContent = "Чек пуст";
        list.append(empty);
    }
    document.querySelector("#ticket-total").textContent = format.format(cents / 100);
    send.disabled = busy || (!receipt && !selection().length);
}
function lockFields() { fields.forEach(field => { field.readOnly = true; }); }
function displayPrice(field, cents) {
    field.dataset.price = (cents / 100).toFixed(2);
    field.closest(".pos-row").querySelector(".unit-price").textContent = format.format(cents / 100);
}
function savePending() { sessionStorage.setItem(storageKey, JSON.stringify(receipt)); }
try {
    receipt = JSON.parse(sessionStorage.getItem(storageKey));
    if (receipt) {
        for (const field of fields) {
            const line = receipt.items.find(item => item.product_id === Number(field.dataset.product));
            field.value = line ? line.quantity : 0;
            if (line && Number.isInteger(line.unit_price_cents)) displayPrice(field, line.unit_price_cents);
        }
        lockFields();
        result.textContent = "Сохранён отправленный чек. Повторите отправку, чтобы узнать результат.";
        send.textContent = "Повторить отправку";
    }
} catch { receipt = null; }
redraw();
form.addEventListener("input", redraw);
next.addEventListener("click", () => { sessionStorage.removeItem(storageKey); location.reload(); });
form.addEventListener("submit", async event => {
    event.preventDefault();
    if (busy) return;
    if (!receipt) {
        const items = selection();
        if (!items.length || items.length > Number(form.dataset.limit)) {
            result.textContent = "Выберите от 1 до " + form.dataset.limit + " разных блюд.";
            return;
        }
        receipt = {receipt_id: crypto.randomUUID(), items};
        try { savePending(); } catch { /* The current page retains the receipt for retries. */ }
    }
    lockFields();
    busy = true;
    redraw();
    result.textContent = "Чек отправляется…";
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
            result.textContent = (body.created ? "Продажа записана. " : "Чек уже учтён. ") + "№" + body.sale_id + " · " + format.format(Number(body.total));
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
            result.textContent = body.error;
            actionLabel = "Подтвердить новую сумму";
        } else {
            result.textContent = body.error || "Сайт вернул ошибку. Повторите отправку.";
            if ([400,403,409,413,415].includes(response.status) && !acknowledged) next.hidden = false;
        }
    } catch {
        result.textContent = "Связь прервалась. Повторите отправку этого же чека.";
    } finally {
        busy = false;
        send.textContent = actionLabel;
        redraw();
    }
});
