(() => {
    "use strict";
    const app = document.getElementById("entrada-app");
    if (!app) return;
    const $ = id => document.getElementById(id);
    const select = $("entry-scenario");
    const maxUnits = 9223372036854775807n;
    const maxPrice = 999999999999n;
    const hundred = 10000n;
    const formatInteger = new Intl.NumberFormat("es-EC", { maximumFractionDigits: 0 });
    const formatPercent = value => {
        const negative = value < 0n;
        const abs = negative ? -value : value;
        return (negative ? "-" : "") + formatInteger.format(abs / 100n) + "," +
            String(abs % 100n).padStart(2, "0") + " %";
    };
    const tabs = {
        historicos: ["Ventas históricas", "Prepara las unidades vendidas por período para proyectar las ventas."],
        lineas: ["Líneas de producto", "Define cómo se distribuyen las unidades proyectadas y sus precios."]
    };
    function showTab() {
        const key = location.hash === "#lineas" ? "lineas" : "historicos";
        $("entry-title").textContent = tabs[key][0];
        $("entry-description").textContent = tabs[key][1];
        document.title = tabs[key][0] + " | SalesBudget";
        document.querySelectorAll("[data-entry-section]").forEach(el => {
            el.hidden = el.dataset.entrySection !== key;
        });
        document.querySelectorAll("[data-entry-link]").forEach(link => {
            const active = link.dataset.entryLink === key;
            link.classList.toggle("active", active);
            if (active) link.setAttribute("aria-current", "page");
            else link.removeAttribute("aria-current");
        });
    }
    window.addEventListener("hashchange", showTab);
    showTab();
    if (!select) return;

    const history = $("history-rows");
    const lines = $("line-rows");
    const fields = (row, name) => row.querySelector("[data-field='" + name + "']");
    const rows = container => Array.from(container.children);
    let current = select.value;
    let dirty = false;
    let counter = 0;

    function parseDate(value) {
        if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
        const parts = value.split("-").map(Number);
        if (parts[0] < 1 || parts[0] > 9999) return null;
        const date = new Date(0);
        date.setUTCFullYear(parts[0], parts[1] - 1, parts[2]);
        if (date.getUTCFullYear() !== parts[0] || date.getUTCMonth() !== parts[1] - 1 ||
            date.getUTCDate() !== parts[2]) return null;
        return date;
    }
    function dateString(date) {
        if (!date || date.getUTCFullYear() < 1 || date.getUTCFullYear() > 9999) return "";
        return date.toISOString().slice(0, 10);
    }
    function startsPeriod(date, type) {
        if (!date) return false;
        if (type === "semanal") return date.getUTCDay() === 1;
        if (date.getUTCDate() !== 1) return false;
        if (type === "mensual") return true;
        if (type === "trimestral") return date.getUTCMonth() % 3 === 0;
        return type === "anual" && date.getUTCMonth() === 0;
    }
    function nextDate(value, type) {
        const date = parseDate(value);
        if (!startsPeriod(date, type)) return "";
        if (type === "semanal") date.setUTCDate(date.getUTCDate() + 7);
        else date.setUTCMonth(date.getUTCMonth() + ({ mensual: 1, trimestral: 3, anual: 12 }[type]));
        return dateString(date);
    }
    function units(value) {
        if (!/^\d{1,19}$/.test(value.trim())) return null;
        const n = BigInt(value.trim());
        return n <= maxUnits ? n : null;
    }
    function cents(value, max, positive = false) {
        const match = /^(\d{1,12})(?:[.,](\d{1,2}))?$/.exec(value.trim());
        if (!match) return null;
        const n = BigInt(match[1]) * 100n + BigInt((match[2] || "").padEnd(2, "0"));
        return n <= max && (!positive || n > 0n) ? n : null;
    }
    function scenario() { return select.selectedOptions[0].dataset; }
    function setContext() {
        const data = scenario();
        $("entry-period").textContent = data.periodoLabel;
        $("entry-unit").textContent = data.unidad;
        $("entry-horizon").textContent = data.horizonte;
        $("entry-currency").textContent = data.moneda;
        $("history-unit").textContent = data.unidad;
        $("date-rule").textContent = ({
            semanal: "Cada período comienza un lunes.",
            mensual: "Cada período comienza el primer día del mes.",
            trimestral: "Los trimestres empiezan en enero, abril, julio u octubre.",
            anual: "Cada período comienza el 1 de enero."
        })[data.periodo] || "Comprueba el tipo de período del escenario.";
    }

    function renumber(container) {
        rows(container).forEach((row, index) => {
            row.querySelector(".row-index").textContent = index + 1;
            row.querySelectorAll("input").forEach(input => {
                input.setAttribute("aria-label", input.parentElement.querySelector("span").textContent + ", fila " + (index + 1));
            });
            row.querySelector("[data-remove]").setAttribute("aria-label", "Quitar fila " + (index + 1));
        });
    }
    function insertRow(container, initial = "", mark = false) {
        const template = $(container === history ? "history-template" : "line-template");
        const row = template.content.firstElementChild.cloneNode(true);
        counter++;
        row.querySelectorAll("input").forEach(input => {
            // No name, form submission, or persistent client storage.
            input.id = "entry-" + input.dataset.field + "-" + counter;
            input.autocomplete = "off";
        });
        if (container === history) fields(row, "fecha").value = initial;
        container.append(row);
        renumber(container);
        if (mark) {
            dirty = true;
            refresh(container);
            row.querySelector("input").focus();
        }
    }
    function clearValidation(container) {
        const box = $(container === history ? "history-validation" : "line-validation");
        box.hidden = true;
        container.querySelectorAll("[aria-invalid]").forEach(input => input.removeAttribute("aria-invalid"));
    }
    function historyInfo() {
        let count = 0;
        let total = 0n;
        rows(history).forEach(row => {
            const date = parseDate(fields(row,"fecha").value);
            const n = units(fields(row,"unidades").value);
            if (n !== null) total += n;
            if (startsPeriod(date, scenario().periodo) && n !== null) count++;
        });
        $("history-count").textContent = count + " / 5 mínimo";
        $("history-progress").value = Math.min(count, 5);
        $("history-total").textContent = formatInteger.format(total);
    }
    function lineInfo() {
        let total = 0n;
        let count = 0;
        rows(lines).forEach(row => {
            const share = cents(fields(row,"participacion").value, hundred);
            const price = cents(fields(row,"precio").value, maxPrice, true);
            if (share !== null) total += share;
            if (fields(row,"nombre").value.trim() && share !== null && price !== null) count++;
        });
        $("line-count").textContent = count;
        $("share-total").textContent = formatPercent(total);
        $("share-progress").value = Number(total > hundred ? hundred : total);
        $("share-balance").textContent = total === hundred ? "Participación completa" :
            (total < hundred ? "Faltan " + formatPercent(hundred-total) : "Exceden " + formatPercent(total-hundred));
    }
    function refresh(container) {
        clearValidation(container);
        if (container === history) historyInfo();
        else lineInfo();
    }
    function reset() {
        history.replaceChildren();
        lines.replaceChildren();
        for (let i = 0; i < 5; i++) insertRow(history);
        insertRow(lines);
        setContext();
        refresh(history);
        refresh(lines);
        dirty = false;
    }
    function report(container, errors, success) {
        const box = $(container === history ? "history-validation" : "line-validation");
        box.replaceChildren();
        box.classList.toggle("valid", errors.length === 0);
        const headline = document.createElement("strong");
        headline.textContent = errors.length ? "Revisa los datos del borrador" : success;
        box.append(headline);
        if (errors.length) {
            const list = document.createElement("ul");
            errors.forEach(message => {
                const li = document.createElement("li");
                li.textContent = message;
                list.append(li);
            });
            box.append(list);
        } else {
            const message = document.createElement("div");
            message.textContent = "Validación local. Los datos todavía no están guardados ni se ha generado un presupuesto.";
            box.append(message);
        }
        box.hidden = false;
    }
    function validateHistory() {
        clearValidation(history);
        const errors = [];
        const items = rows(history);
        const seen = new Set();
        const type = scenario().periodo;
        if (items.length < 5) errors.push("Registra al menos cinco períodos.");
        let previous = "";
        items.forEach((row, index) => {
            const date = fields(row,"fecha");
            const amount = fields(row,"unidades");
            const n = index + 1;
            if (!startsPeriod(parseDate(date.value), type)) {
                date.setAttribute("aria-invalid","true");
                errors.push("Fila " + n + ": fecha no válida para el tipo de período.");
            } else if (seen.has(date.value)) {
                date.setAttribute("aria-invalid","true");
                errors.push("Fila " + n + ": período duplicado.");
            } else if (previous && nextDate(previous, type) !== date.value) {
                date.setAttribute("aria-invalid","true");
                errors.push("Fila " + n + ": debe seguir consecutivamente a la fila anterior.");
            }
            if (date.value) seen.add(date.value);
            previous = date.value;
            if (units(amount.value) === null) {
                amount.setAttribute("aria-invalid","true");
                errors.push("Fila " + n + ": indica unidades enteras no negativas, dentro del límite admitido.");
            }
        });
        report(history, errors, "Históricos válidos");
    }
    function validateLines() {
        clearValidation(lines);
        const errors = [];
        const items = rows(lines);
        let sum = 0n;
        if (items.length === 0) errors.push("Registra al menos una línea.");
        items.forEach((row,index) => {
            const n = index + 1;
            const name = fields(row,"nombre");
            const share = fields(row,"participacion");
            const price = fields(row,"precio");
            const s = cents(share.value, hundred);
            if (!name.value.trim() || name.value.trim().length > 100) {
                name.setAttribute("aria-invalid","true");
                errors.push("Línea " + n + ": escribe un nombre de 1 a 100 caracteres.");
            }
            if (s === null) {
                share.setAttribute("aria-invalid","true");
                errors.push("Línea " + n + ": participación de 0 a 100, hasta dos decimales.");
            } else sum += s;
            if (cents(price.value,maxPrice,true) === null) {
                price.setAttribute("aria-invalid","true");
                errors.push("Línea " + n + ": precio positivo, hasta dos decimales y dentro del límite admitido.");
            }
        });
        if (sum !== hundred) errors.push("La suma válida de participaciones debe ser exactamente 100 %.");
        report(lines, errors, "Líneas válidas");
    }

    [history,lines].forEach(container => {
        container.addEventListener("input", () => { dirty = true; refresh(container); });
        container.addEventListener("click", event => {
            const button = event.target.closest("[data-remove]");
            if (!button) return;
            const row = button.closest(".editor-row");
            const next = row.nextElementSibling || row.previousElementSibling;
            row.remove();
            renumber(container);
            dirty = true;
            refresh(container);
            if (next) next.querySelector("input").focus();
            else $(container === history ? "add-history" : "add-line").focus();
        });
    });
    $("add-history").addEventListener("click", () => {
        const last = history.lastElementChild;
        insertRow(history,last ? nextDate(fields(last,"fecha").value,scenario().periodo) : "",true);
    });
    $("add-line").addEventListener("click", () => insertRow(lines,"",true));
    $("complete-dates").addEventListener("click", () => {
        clearValidation(history);
        const items = rows(history);
        const first = items.length && fields(items[0],"fecha").value;
        const type = scenario().periodo;
        if (!startsPeriod(parseDate(first || ""),type)) {
            report(history,["Selecciona primero una fecha de inicio válida en la primera fila."],"");
            return;
        }
        const dates = [first];
        for (let i = 1; i < items.length; i++) {
            const next = nextDate(dates[i-1],type);
            if (!next || (fields(items[i],"fecha").value && fields(items[i],"fecha").value !== next)) {
                report(history,["Hay fechas ya ingresadas incompatibles o fuera del rango. Revísalas; no se sobrescribieron."],"");
                return;
            }
            dates.push(next);
        }
        items.forEach((row,i) => { fields(row,"fecha").value = dates[i]; });
        dirty = true;
        refresh(history);
    });
    $("complete-share").addEventListener("click", () => {
        clearValidation(lines);
        const items = rows(lines);
        let total = 0n;
        if (!items.length) {
            report(lines,["Añade al menos una línea."],"");
            return;
        }
        for (const row of items.slice(0,-1)) {
            const s = cents(fields(row,"participacion").value,hundred);
            if (s === null) {
                report(lines,["Completa las participaciones anteriores con valores válidos."],"");
                return;
            }
            total += s;
        }
        if (total > hundred) {
            report(lines,["Las líneas anteriores ya exceden 100 %. Corrige sus porcentajes."],"");
            return;
        }
        const remaining = hundred-total;
        const input = fields(items[items.length-1],"participacion");
        const existing = input.value.trim();
        if (existing && cents(existing,hundred) !== remaining &&
            !window.confirm("¿Reemplazar la participación de la última línea por el porcentaje restante?")) return;
        input.value = String(remaining / 100n) + "," + String(remaining % 100n).padStart(2,"0");
        dirty = true;
        refresh(lines);
    });
    $("validate-history").addEventListener("click",validateHistory);
    $("validate-lines").addEventListener("click",validateLines);
    select.addEventListener("change", () => {
        if (dirty && !window.confirm("Cambiar de escenario descartará los dos borradores temporales. ¿Continuar?")) {
            select.value = current;
            return;
        }
        current = select.value;
        reset();
    });
    window.addEventListener("beforeunload", event => {
        if (dirty) { event.preventDefault(); event.returnValue = ""; }
    });
    reset();
    $("entry-workspace").hidden = false;
})();
