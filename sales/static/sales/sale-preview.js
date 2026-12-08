"use strict";
const product = document.querySelector("#id_product");
const quantity = document.querySelector("#id_quantity");
const preview = document.querySelector("#sale-preview");
const money = new Intl.NumberFormat("ru-RU", {style:"currency", currency:"RUB"});
function updatePreview() {
    const choice = product.selectedOptions[0];
    document.querySelector("#id_quoted_cents").value = choice && choice.value
        ? Math.round(Number(choice.dataset.price) * 100) : "";
    preview.textContent = choice && choice.value
        ? "Остаток: " + choice.dataset.stock + " порц. · Сумма: " + money.format(Number(choice.dataset.price) * Number(quantity.value || 0))
        : "";
}
product.addEventListener("change", updatePreview);
quantity.addEventListener("input", updatePreview);
updatePreview();
