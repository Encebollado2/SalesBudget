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
        lineas: ["Líneas de producto", "Define cómo se distribuyen las unidades proyectadas y sus precios."],
        proyecciones: ["Proyecciones", "Calcula una estimación de las ventas con tus datos históricos."],
        resultados: ["Resultados", "Consulta unidades distribuidas y ventas brutas del borrador."]
    };
    function showTab() {
        const hash = location.hash.slice(1);
        const key = Object.hasOwn(tabs, hash) ? hash : "historicos";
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
        if (mark && rows(container).length >= (container === history ? 500 : 100)) {
            report(container, ["Se alcanzó el límite de filas de la vista previa."], "");
            return;
        }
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
    function activeShares() {
        if ($("share-mode").value === "manual") return rows(lines).map(row => cents(fields(row,"participacion").value, hundred));
        const amounts = rows(lines).map(row => units(fields(row,"unidades_vendidas").value));
        if (!amounts.length || amounts.some(n => n === null)) return null;
        const total = amounts.reduce((a,b) => a+b, 0n);
        if (total === 0n) return null;
        // Misma regla de Marianela: ROUND_HALF_UP en centésimas.
        const shares = amounts.map(n => (2n*n*hundred + total)/(2n*total));
        const difference = hundred - shares.reduce((a,b) => a+b,0n);
        let largest = 0;
        amounts.forEach((n,i) => { if (n >= amounts[largest]) largest = i; });
        shares[largest] += difference;
        return shares.some(n => n < 0n || n > hundred) ? null : shares;
    }
    function lineInfo() {
        const automatic = $("share-mode").value === "automatico";
        const shares = activeShares();
        let total = 0n;
        let count = 0;
        rows(lines).forEach((row,i) => {
            row.querySelector("[data-manual]").hidden = automatic;
            row.querySelector("[data-auto]").hidden = !automatic;
            fields(row,"participacion").disabled = automatic;
            fields(row,"unidades_vendidas").disabled = !automatic;
            const share = shares ? shares[i] : null;
            const price = cents(fields(row,"precio").value,maxPrice,true);
            row.querySelector("[data-auto-share]").textContent = share !== null && automatic ? formatPercent(share) : "—";
            if (share !== null) total += share;
            if (fields(row,"nombre").value.trim() && share !== null && price !== null) count++;
        });
        $("share-column").textContent = automatic ? "Unidades vendidas / %" : "Participación (%)";
        $("share-total-label").textContent = automatic ? "Total calculado" : "Total ingresado";
        $("complete-share").hidden = automatic;
        $("share-mode-help").textContent = automatic ?
            "Ingresa las unidades de todas las líneas. La diferencia de redondeo se ajusta en la línea con más unidades (última si hay empate)." :
            "Ingresa porcentajes que sumen exactamente 100 %.";
        $("line-count").textContent = count;
        $("share-total").textContent = formatPercent(total);
        $("share-progress").value = Number(total > hundred ? hundred : total);
        $("share-balance").textContent = automatic && !shares ? "Completa todas las unidades; el total debe ser mayor a cero." :
            total === hundred ? "Participación completa" : (total < hundred ? "Faltan " + formatPercent(hundred-total) : "Exceden " + formatPercent(total-hundred));
    }
    function refresh(container) {
        invalidatePreview();
        clearValidation(container);
        if (container === history) historyInfo();
        else lineInfo();
    }
    function reset() {
        history.replaceChildren();
        lines.replaceChildren();
        $("share-mode").value = "manual";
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
        if (items.length > 500) errors.push("La vista previa admite hasta 500 períodos históricos.");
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
        return errors.length === 0;
    }
    function validateLines() {
        clearValidation(lines);
        const errors = [];
        const items = rows(lines);
        let sum = 0n;
        const names = new Set();
        const automatic = $("share-mode").value === "automatico";
        const shares = activeShares();
        if (items.length > 100) errors.push("La vista previa admite hasta 100 líneas.");
        if (items.length === 0) errors.push("Registra al menos una línea.");
        items.forEach((row,index) => {
            const n = index + 1;
            const name = fields(row,"nombre");
            const share = fields(row,automatic ? "unidades_vendidas" : "participacion");
            const price = fields(row,"precio");
            const s = shares ? shares[index] : null;
            if (!name.value.trim() || name.value.trim().length > 100) {
                name.setAttribute("aria-invalid","true");
                errors.push("Línea " + n + ": escribe un nombre de 1 a 100 caracteres.");
            } else if (names.has(name.value.trim().toLocaleLowerCase())) {
                name.setAttribute("aria-invalid","true");
                errors.push("Línea " + n + ": el nombre está repetido.");
            }
            names.add(name.value.trim().toLocaleLowerCase());
            if (automatic) {
                if (units(share.value) === null) {
                    share.setAttribute("aria-invalid","true");
                    errors.push("Línea " + n + ": indica unidades enteras no negativas.");
                }
            } else if (s === null) {
                share.setAttribute("aria-invalid","true");
                errors.push("Línea " + n + ": participación de 0 a 100, hasta dos decimales.");
            }
            if (s !== null) sum += s;
            if (cents(price.value,maxPrice,true) === null) {
                price.setAttribute("aria-invalid","true");
                errors.push("Línea " + n + ": precio positivo, hasta dos decimales y dentro del límite admitido.");
            }
        });
        if (automatic && !shares) errors.push("Todas las líneas necesitan unidades válidas y la suma debe ser mayor a cero.");
        if (sum !== hundred) errors.push("La suma válida de participaciones debe ser exactamente 100 %.");
        report(lines, errors, "Líneas válidas");
        return errors.length === 0;
    }

    const decimalText = (value, digits) => {
        if (value === null) return "No definido";
        const raw = String(value);
        const negative = raw.startsWith("-");
        const [whole, frac = ""] = raw.replace(/^-/, "").split(".");
        const scale = 10n ** BigInt(digits);
        let scaled = BigInt(whole) * scale + BigInt(frac.padEnd(digits, "0").slice(0, digits) || "0");
        if (Number(frac[digits] || "0") >= 5) scaled++;
        return (negative && scaled !== 0n ? "-" : "") + formatInteger.format(scaled / scale) +
            (digits ? "," + String(scaled % scale).padStart(digits, "0") : "");
    };
    const exactDecimal = n => String(n / 100n) + "." + String(n % 100n).padStart(2, "0");
    let previewVersion = 0;
    let pendingRequest = null;

    function previewStatus(message, state = "") {
        const status = $("preview-status");
        status.className = "preview-status" + (state ? " " + state : "");
        status.textContent = message;
    }
    function invalidatePreview() {
        previewVersion++;
        if (pendingRequest) pendingRequest.abort();
        pendingRequest = null;
        $("generate-preview").disabled = false;
        $("projection-content").hidden = true;
        $("results-content").hidden = true;
        $("results-empty").hidden = false;
        previewStatus("Completa los históricos y las líneas, luego genera la vista previa.");
    }
    function tableRows(id, data) {
        const body = $(id);
        body.replaceChildren();
        data.forEach(values => {
            const row = document.createElement("tr");
            values.forEach((value, index) => {
                const cell = document.createElement("td");
                cell.textContent = value.text;
                if (value.numeric) cell.className = "numeric";
                row.append(cell);
            });
            body.append(row);
        });
    }
    const cell = (text, numeric = false) => ({text, numeric});
    const integer = value => formatInteger.format(BigInt(value));
    const money = (value, currency) => currency + " " + decimalText(value, 2);
    const node = (tag, cls, content) => {
        const el = document.createElement(tag);
        if (cls) el.className = cls;
        if (content !== undefined) el.textContent = content;
        return el;
    };
    function renderPreview({detalle, resumen}) {
        const periods = detalle.periodos;
        const currency = resumen.moneda;
        $("projected-total").textContent = integer(detalle.total_proyectado);
        $("projected-unit").textContent = resumen.unidad_medida + " · " + periods.length + " períodos";
        $("coefficient-a").textContent = decimalText(detalle.a, 4);
        $("coefficient-b").textContent = decimalText(detalle.b, 4);
        $("coefficient-r2").textContent = decimalText(detalle.r2, 4);
        const b = String(detalle.b);
        $("preview-equation").textContent = "Y = " + decimalText(detalle.a, 4) +
            (b.startsWith("-") ? " − " : " + ") + decimalText(b.replace(/^-/, ""), 4) + " × X · coeficientes mostrados a 4 decimales";
        const entries = [
            ...detalle.tabla_historica.map(p => ({date: p.periodo_inicio, units: p.y, projected: false})),
            ...periods.map(p => ({date: p.periodo_inicio, units: p.unidades, projected: true})),
        ];
        const peak = Math.max(1, ...entries.map(e => Number(e.units)));
        const chart = $("preview-chart");
        chart.replaceChildren();
        entries.forEach(e => {
            const col = node("div", "chart-column");
            col.append(node("span", "chart-value", integer(e.units)));
            const track = node("div", "chart-track");
            const bar = node("div", "chart-bar" + (e.projected ? " forecast" : ""));
            bar.style.height = (100 * Number(e.units) / peak) + "%";
            bar.title = e.date + ": " + integer(e.units) + " " + resumen.unidad_medida;
            track.append(bar);
            col.append(track, node("span", "chart-date", e.date));
            chart.append(col);
        });
        tableRows("projected-table", periods.map(p => [cell(p.x), cell(p.periodo_inicio), cell(decimalText(p.valor_proyectado, 4), true), cell(integer(p.unidades), true)]));
        const sums = $("sumatorias");
        sums.replaceChildren();
        Object.entries({n:"n", suma_x:"ΣX", suma_y:"ΣY", suma_x2:"ΣX²", suma_y2:"ΣY²", suma_xy:"ΣXY"}).forEach(([key,label]) => {
            const item = node("div");
            item.append(node("dt","",label), node("dd","",integer(detalle.sumatorias[key])));
            sums.append(item);
        });
        tableRows("least-squares-table", detalle.tabla_historica.map(p => [cell(p.periodo_inicio),cell(p.x),cell(integer(p.y),true),cell(integer(p.x2),true),cell(integer(p.xy),true),cell(decimalText(p.y_estimada,4),true)]));
        $("gross-total").textContent = money(resumen.total_ventas_brutas,currency);
        $("gross-currency").textContent = "Moneda: " + currency;
        $("result-unit-total").textContent = integer(resumen.total_unidades);
        $("result-unit").textContent = resumen.unidad_medida;
        $("result-period-count").textContent = periods.length;
        $("result-line-count").textContent = resumen.lineas.length + " líneas de producto";
        const gross = $("gross-chart");
        gross.replaceChildren();
        const high = Math.max(1, ...resumen.periodos.map(p => Number(p.ventas_brutas)));
        resumen.periodos.forEach(p => {
            const row = node("div","gross-row");
            const track = node("div","gross-track");
            const bar = node("div","gross-bar");
            bar.style.width = (100*Number(p.ventas_brutas)/high) + "%";
            track.append(bar);
            row.append(node("span","",p.periodo_inicio),track,node("span","gross-value",money(p.ventas_brutas,currency)));
            gross.append(row);
        });
        tableRows("gross-periods", resumen.periodos.map(p => [cell(p.periodo_inicio),cell(integer(p.unidades),true),cell(money(p.ventas_brutas,currency),true)]));
        tableRows("gross-lines", resumen.lineas.map(l => [cell(l.nombre),cell(decimalText(l.participacion,2)+" %",true),cell(money(l.precio,currency),true),cell(integer(l.unidades),true),cell(money(l.ventas_brutas,currency),true)]));
        tableRows("distribution-table", periods.flatMap(p => p.distribucion.map(l => [cell(p.periodo_inicio),cell(l.nombre),cell(integer(l.unidades),true),cell(money(l.ventas_brutas,currency),true)])));
        $("projection-content").hidden = false;
        $("results-content").hidden = false;
        $("results-empty").hidden = true;
    }
    async function generatePreview() {
        invalidatePreview();
        const validHistory = validateHistory();
        const validLines = validateLines();
        if (!validHistory || !validLines) {
            previewStatus("Revisa " + (!validHistory && !validLines ? "los históricos y las líneas" : !validHistory ? "los históricos" : "las líneas") + " antes de calcular. Los errores están indicados en sus pestañas.", "error");
            return;
        }
        const shares = activeShares();
        const payload = {
            escenario: select.value, tipo_periodo: scenario().periodo, horizonte: scenario().horizonte,
            historicos: rows(history).map(r => ({periodo_inicio: fields(r,"fecha").value, unidades: String(units(fields(r,"unidades").value))})),
            // Transporte temporal: participaciones normalizadas, sin duplicar el futuro contrato PUT.
            lineas: rows(lines).map((r,i) => ({nombre: fields(r,"nombre").value.trim(), participacion: exactDecimal(shares[i]), precio: exactDecimal(cents(fields(r,"precio").value,maxPrice,true))})),
        };
        const version = previewVersion;
        const controller = new AbortController();
        pendingRequest = controller;
        $("generate-preview").disabled = true;
        previewStatus("Calculando con el motor de SalesBudget…");
        try {
            const response = await fetch(app.dataset.previewUrl, {
                method: "POST",
                credentials: "same-origin",
                headers: {"Content-Type":"application/json", "X-CSRFToken":$("preview-csrf").querySelector("input").value},
                body: JSON.stringify(payload), signal: controller.signal,
            });
            if (version !== previewVersion) return;
            if (response.redirected || response.status === 403) throw new Error("Sesión o permisos no válidos. Vuelve a iniciar sesión.");
            if (!response.headers.get("Content-Type")?.includes("application/json")) throw new Error("No se pudo consultar el motor. Inténtalo nuevamente.");
            const result = await response.json();
            if (version !== previewVersion) return;
            if (!response.ok || !result.exito) throw new Error(result.mensaje || "No se pudo calcular la vista previa.");
            renderPreview(result.datos);
            previewStatus("Vista previa calculada correctamente. No se ha guardado ningún presupuesto.", "success");
        } catch (error) {
            if (version === previewVersion) {
                $("projection-content").hidden = true;
                $("results-content").hidden = true;
                $("results-empty").hidden = false;
                previewStatus(error.message || "No se pudo calcular la vista previa.", "error");
            }
        } finally {
            if (version === previewVersion) {
                pendingRequest = null;
                $("generate-preview").disabled = false;
            }
        }
    }
    $("share-mode").addEventListener("change", () => { dirty = true; refresh(lines); });
    $("generate-preview").addEventListener("click", generatePreview);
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
