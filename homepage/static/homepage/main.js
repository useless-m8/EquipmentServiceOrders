// Подсказка браузеру: окончание аренды должно быть позже начала.
document.querySelectorAll('form').forEach((form) => {
    const start = form.querySelector('[name="start"]');
    const end = form.querySelector('[name="end"]');
    if (!start || !end) return;
    const date = form.querySelector('[name="date"]');
    const validate = () => {
        if (date && date.value) {
            end.min = "";
            end.setCustomValidity("");
            return;
        }
        end.min = start.value;
        end.setCustomValidity(start.value && end.value && end.value <= start.value
            ? 'Окончание должно быть позже начала.' : '');
    };
    if (date) date.addEventListener('input', validate);
    start.addEventListener('input', validate);
    end.addEventListener('input', validate);
    validate();
});
