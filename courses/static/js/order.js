// Читаем CSRF-токен из формы Django и ниже передаём его в заголовке запроса.
const token = document.querySelector("#order-token input[name=csrfmiddlewaretoken]").value;
const error = document.querySelector("#order-error");
const activePosition = document.querySelector("[data-current-position]");
let saving = false;

for (const list of document.querySelectorAll("[data-order-url]")) {
    let dragged;
    let original;

    list.addEventListener("dragstart", (event) => {
        const row = event.target.closest("li[data-id]");
        if (saving || !row || row.parentElement !== list) {
            event.preventDefault();
            return;
        }
        // Запоминаем порядок строк до перетаскивания, чтобы восстановить его при ошибке.
        original = Array.from(list.children);
        dragged = row;
        event.dataTransfer.effectAllowed = "move";
        event.dataTransfer.setData("text/plain", row.dataset.id);
    });

    list.addEventListener("dragover", (event) => {
        if (!dragged) return;
        event.preventDefault();
        event.dataTransfer.dropEffect = "move";
    });

    list.addEventListener("drop", async (event) => {
        if (!dragged) return;
        event.preventDefault();
        const target = event.target.closest("li[data-id]");
        const row = dragged;
        dragged = null;
        if (!target || target === row) return;
        const bounds = target.getBoundingClientRect();
        // Половина строки, на которую указывает курсор, определяет место вставки.
        const after = event.clientY > bounds.top + bounds.height / 2;
        list.insertBefore(row, after ? target.nextElementSibling : target);
        const reordered = Array.from(list.children);
        // Преобразуем порядок элементов DOM в пары «ID → позиция» с нумерацией от нуля.
        const positions = Object.fromEntries(reordered.map((element, index) => [element.dataset.id, index]));
        saving = true;
        error.hidden = true;
        try {
            // Адрес берём из data-order-url. Django получает позиции в JSON-теле POST.
            const response = await fetch(list.dataset.orderUrl, {
                method: "POST",
                mode: "same-origin",
                headers: {"Content-Type": "application/json", "X-CSRFToken": token},
                body: JSON.stringify(positions),
            });
            if (!response.ok || (await response.json()).saved !== "OK") throw new Error();
            // После подтверждения сервера обновляем номера, которые видит преподаватель.
            reordered.forEach((element, index) => {
                element.querySelector("[data-position]").textContent = index + 1;
                if (list.classList.contains("side-list") && activePosition.dataset.currentPosition === element.dataset.id) {
                    activePosition.textContent = index + 1;
                }
            });
        } catch {
            // При ошибке восстанавливаем прежний порядок и показываем сообщение.
            list.append(...original);
            error.textContent = "Не удалось сохранить порядок. Прежний порядок восстановлен.";
            error.hidden = false;
        } finally {
            saving = false;
        }
    });

    list.addEventListener("dragend", () => { dragged = null; });
}
