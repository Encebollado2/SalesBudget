(() => {
    "use strict";
    const app = document.getElementById("entrada-app");
    if (!app) return;
    const $ = id => document.getElementById(id);
    const select = $("entry-scenario");
    const canEdit = app.dataset.editable === "true";
    const maxUnits = 9223372036854775807n;
    const maxPrice = 999999999999n;
    const hundred = 10000n;
    const formatInteger = new Intl.NumberFormat("es-EC", {maximumFractionDigits: 0});
    const formatPercent = value => {
        const negative = value < 0n;
        const abs = negative ? -value : value;
        return (negative ? "-" : "") + formatInteger.format(abs/100n) + "," + String(abs%100n).padStart(2,"0") + " %";
    };
    const tabs = {
        historicos: ["Ventas históricas", "Consulta y registra las unidades vendidas por período."],
        lineas: ["Líneas de producto", "Define la participación de cada línea y sus precios."],
        proyecciones: ["Proyecciones", "Genera y consulta los cálculos guardados del presupuesto."],
        resultados: ["Resultados", "Consulta unidades distribuidas y ventas brutas de los cálculos guardados."]
    };
    function showTab() {
        const hash = location.hash.slice(1);
        const key = Object.hasOwn(tabs,hash) ? hash : "historicos";
        $("entry-title").textContent = tabs[key][0];
        $("entry-description").textContent = tabs[key][1];
        document.title = tabs[key][0] + " | SalesBudget";
        document.querySelectorAll("[data-entry-section]").forEach(el => { el.hidden = el.dataset.entrySection !== key; });
        document.querySelectorAll("[data-entry-link]").forEach(link => {
            const active = link.dataset.entryLink === key;
            link.classList.toggle("active",active);
            if (active) link.setAttribute("aria-current","page");
            else link.removeAttribute("aria-current");
        });
        if ($("calculation-picker")) $("calculation-picker").hidden = !["proyecciones","resultados"].includes(key);
    }
    window.addEventListener("hashchange",showTab);
    showTab();
    if (!select) return;
    const history = $("history-rows"), lines = $("line-rows");
    const fields = (row,name) => row.querySelector("[data-field='" + name + "']");
    const rows = c => Array.from(c.children);
    const amountMode = () => $("share-mode").value === "automatico" ? "unidades_vendidas" : "participacion";
    const actualHistory = () => rows(history).filter(r => fields(r,"fecha").value || fields(r,"unidades").value.trim());
    const actualLines = () => rows(lines).filter(r => fields(r,"nombre").value.trim() || fields(r,amountMode()).value.trim() || fields(r,"precio").value.trim());
    let current = select.value, counter = 0;
    let revision = null, loaded = false, busy = false, conflict = false;
    let dirtyHistory = false, dirtyLines = false;
    let savedHistory = 0, savedLines = 0;
    let calculations = [];
    let currentCalculation = null;
    const dirty = () => dirtyHistory || dirtyLines;
    const editable = () => canEdit && loaded && !busy && !conflict;
    const labels = {semanal:"Semanal",mensual:"Mensual",trimestral:"Trimestral",anual:"Anual"};

    // Los enteros JSON fuera del rango seguro de Number se conservan como texto.
    // Las cadenas JSON se consumen completas: sus números no se tocan.
    function parseExactJSON(raw) {
        return JSON.parse(raw.replace(/"(?:\\[\s\S]|[^"\\])*"|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/g, token => {
            if (token.startsWith('"') || !/^-?\d+$/.test(token) || Number.isSafeInteger(Number(token))) return token;
            return JSON.stringify(token);
        }));
    }
    // BigInt se envía como número JSON entero (no como texto ni Number redondeado).
    function exactJSON(value) {
        if (typeof value === "bigint") return value.toString();
        if (Array.isArray(value)) return "[" + value.map(exactJSON).join(",") + "]";
        if (value !== null && typeof value === "object")
            return "{" + Object.entries(value).map(([key,val]) => JSON.stringify(key)+":"+exactJSON(val)).join(",") + "}";
        return JSON.stringify(value);
    }
    class APIError extends Error {
        constructor(message,status,details = []) { super(message); this.status=status; this.details=details; }
    }
    const errorsFrom = value => {
        if (typeof value === "string") return [value];
        if (Array.isArray(value)) return value.flatMap(errorsFrom);
        if (value && typeof value === "object") return Object.entries(value).flatMap(([key,val]) => errorsFrom(val).map(msg => key+": "+msg));
        return [];
    };
    async function api(url, method = "GET", payload) {
        let response;
        const headers = {Accept:"application/json"};
        if (method !== "GET") {
            headers["Content-Type"] = "application/json";
            headers["X-CSRFToken"] = $("entry-csrf").querySelector("input").value;
        }
        try {
            response = await fetch(url,{method,headers,credentials:"same-origin",cache:"no-store",
                ...(payload === undefined ? {} : {body:exactJSON(payload)})});
        } catch (_) { throw new APIError("No se pudo confirmar la conexión con el servidor.",0); }
        if (response.redirected) throw new APIError("La sesión ya no está disponible. Inicia sesión nuevamente.",401);
        let result;
        try { result=parseExactJSON(await response.text()); }
        catch (_) { throw new APIError("El servidor devolvió una respuesta no válida.",response.status >= 400 ? response.status : 0); }
        if (!response.ok || !result.exito) {
            const detail = typeof result.detail === "string" ? result.detail : "";
            const messages = errorsFrom(result.errores);
            const message = response.status===401 ? "La sesión expiró. Inicia sesión nuevamente." :
                response.status===403 ? "No tienes permiso para esta operación o la sesión debe renovarse." :
                response.status===404 ? "El recurso no está disponible para tu usuario." :
                response.status===409 ? "Otro cambio actualizó la revisión. Recarga los datos vigentes antes de volver a guardar." :
                result.mensaje || detail || "No se pudo completar la operación.";
            throw new APIError(message,response.status,messages);
        }
        return result.datos;
    }
    function status(message,state="") {
        $("entry-status").textContent = message;
        $("entry-status").parentElement.parentElement.className = "entry-sync"+(state?" "+state:"");
        $("entry-revision").textContent = "Revisión guardada: "+(revision === null ? "—" : String(revision));
    }
    function controls() {
        const edit = editable();
        select.disabled = busy;
        $("reload-entries").disabled = busy;
        $("calculation-select").disabled = busy || calculations.length===0;
        $("entry-badge").textContent = !canEdit ? "Solo lectura" : conflict ? "Revisión desactualizada" : !loaded ? "Sin sincronizar" : dirty() ? "Cambios sin guardar" : "Datos sincronizados";
        $("entry-badge").className = "draft-badge"+(!canEdit?" readonly":loaded&&!dirty()&&!conflict?" saved":"");
        app.querySelectorAll("[data-edit-only]").forEach(el => { el.hidden = !canEdit; if ("disabled" in el) el.disabled=!edit; });
        history.querySelectorAll("input").forEach(el=>el.disabled=!edit);
        lines.querySelectorAll("input").forEach(el=>el.disabled=!edit ||
            (el.dataset.field==="participacion" && amountMode()!=="participacion") ||
            (el.dataset.field==="unidades_vendidas" && amountMode()!=="unidades_vendidas"));
        $("share-mode").disabled=!edit;
        $("complete-dates").disabled=!edit;
        $("complete-share").hidden=amountMode()!=="participacion";
        $("complete-share").disabled=!edit;
        $("validate-history").disabled=!edit||!dirtyHistory;
        $("validate-lines").disabled=!edit||!dirtyLines;
        $("generate-preview").disabled=!edit||dirty();
        $("history-empty").hidden=rows(history).length>0;
        $("lines-empty").hidden=rows(lines).length>0;
    }
    function markDirty(container) {
        if (container===history) dirtyHistory=true;
        else dirtyLines=true;
        status("Hay cambios sin guardar. Los cálculos anteriores permanecen disponibles.","warning");
        refresh(container);
        controls();
    }
    function setBusy(value) { busy=value; controls(); }

    function report(container,errors,success) {
        const box=$(container===history?"history-validation":"line-validation");
        box.replaceChildren();
        box.classList.toggle("valid",errors.length===0);
        const title=document.createElement("strong");
        title.textContent=errors.length?"Revisa los datos":success;
        box.append(title);
        if (errors.length) {
            const list=document.createElement("ul");
            errors.forEach(message=>{const li=document.createElement("li");li.textContent=message;list.append(li);});
            box.append(list);
        }
        box.hidden=false;
    }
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
            markDirty(container);
            row.querySelector("input").focus();
        }
        return row;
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
    function activeShares(items = actualLines()) {
        if ($("share-mode").value === "manual") return items.map(row => cents(fields(row,"participacion").value, hundred));
        const amounts = items.map(row => units(fields(row,"unidades_vendidas").value));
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
        const items = actualLines();
        const shares = activeShares(items);
        let total = 0n;
        let count = 0;
        rows(lines).forEach((row,i) => {
            row.querySelector("[data-manual]").hidden = automatic;
            row.querySelector("[data-auto]").hidden = !automatic;
            const index = items.indexOf(row);
            const share = shares && index >= 0 ? shares[index] : null;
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
        clearValidation(container);
        if (container === history) historyInfo();
        else lineInfo();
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
    function previewStatus(message, state = "") {
        const status = $("preview-status");
        status.className = "preview-status" + (state ? " " + state : "");
        status.textContent = message;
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
    const integer = value => decimalText(value,0);
    const money = (value, currency) => currency + " " + decimalText(value, 2);
    const node = (tag, cls, content) => {
        const el = document.createElement(tag);
        if (cls) el.className = cls;
        if (content !== undefined) el.textContent = content;
        return el;
    };
    function renderCalculation({detalle, resumen}) {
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
        const peak = entries.reduce((max,e)=>Math.max(max,Number(e.units)),1);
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
        const high = resumen.periodos.reduce((max,p)=>Math.max(max,Number(p.ventas_brutas)),1);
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
        tableRows("gross-lines", resumen.lineas.map(l => { const info=detalle.lineas.find(item=>item.nombre===l.nombre); return [cell(l.nombre),cell(decimalText(info.participacion,2)+" %",true),cell(money(info.precio,currency),true),cell(integer(l.unidades),true),cell(money(l.ventas_brutas,currency),true)]; }));
        tableRows("distribution-table", periods.flatMap(p => p.distribucion.map(l => [cell(p.periodo_inicio),cell(l.linea),cell(integer(l.unidades),true),cell(money(l.ventas_brutas,currency),true)])));
        $("projection-content").hidden = false;
        $("results-content").hidden = false;
        $("results-empty").hidden = true;
    }
    function historyPayload() {
        clearValidation(history);
        const errors=[], values=[], seen=new Set();
        actualHistory().forEach((row,index)=>{
            const date=fields(row,"fecha"), amount=fields(row,"unidades"), n=units(amount.value);
            if (!startsPeriod(parseDate(date.value),scenario().periodo)) {
                date.setAttribute("aria-invalid","true");errors.push("Fila "+(index+1)+": fecha inválida para este tipo de período.");
            } else if (seen.has(date.value)) {
                date.setAttribute("aria-invalid","true");errors.push("Fila "+(index+1)+": período duplicado.");
            }
            seen.add(date.value);
            if (n===null) {
                amount.setAttribute("aria-invalid","true");errors.push("Fila "+(index+1)+": unidades enteras no negativas.");
            }
            values.push({periodo_inicio:date.value,unidades:n});
        });
        if (errors.length) {report(history,errors,"");return null;}
        return values;
    }
    function linesPayload() {
        clearValidation(lines);
        const errors=[], values=[], names=new Set(), automatic=amountMode()==="unidades_vendidas";
        let total=0n;
        actualLines().forEach((row,index)=>{
            const name=fields(row,"nombre"), share=fields(row,amountMode()), price=fields(row,"precio");
            const label=name.value.trim(), s=automatic?units(share.value):cents(share.value,hundred), p=cents(price.value,maxPrice,true);
            if (!label||label.length>100||names.has(label.toLocaleLowerCase())) {
                name.setAttribute("aria-invalid","true");errors.push("Línea "+(index+1)+": nombre requerido, máximo 100 caracteres, no repetido.");
            }
            names.add(label.toLocaleLowerCase());
            if (s===null) {
                share.setAttribute("aria-invalid","true");errors.push("Línea "+(index+1)+": "+(automatic?"unidades enteras no negativas.":"porcentaje entre 0 y 100, hasta dos decimales."));
            } else total+=s;
            if (p===null) {
                price.setAttribute("aria-invalid","true");errors.push("Línea "+(index+1)+": precio positivo, hasta dos decimales y dentro del límite admitido.");
            }
            values.push({nombre:label,orden:index+1,precio:p===null?"":exactDecimal(p),
                ...(automatic?{unidades_vendidas:s}:{participacion:s===null?"":exactDecimal(s)})});
        });
        if (automatic && values.length && total===0n) errors.push("La suma de unidades vendidas debe ser mayor a cero.");
        if (errors.length) {report(lines,errors,"");return null;}
        return values;
    }
    function fillHistory(registros) {
        history.replaceChildren();
        registros.forEach(item=>{
            const row=insertRow(history);
            fields(row,"fecha").value=item.periodo_inicio;
            fields(row,"unidades").value=String(item.unidades);
        });
        savedHistory=registros.length;
        if (canEdit && !registros.length) for(let i=0;i<5;i++) insertRow(history);
        refresh(history);controls();
    }
    function fillLines(datos) {
        lines.replaceChildren();
        $("share-mode").value=datos.modo==="automatico"?"automatico":"manual";
        datos.lineas.forEach(item=>{
            const row=insertRow(lines);
            fields(row,"nombre").value=item.nombre;
            fields(row,"participacion").value=item.participacion;
            fields(row,"precio").value=item.precio;
            fields(row,"unidades_vendidas").value=item.unidades_vendidas===null||item.unidades_vendidas===undefined?"":String(item.unidades_vendidas);
        });
        savedLines=datos.lineas.length;
        if (canEdit&&!datos.lineas.length) insertRow(lines);
        refresh(lines);controls();
    }
    function clearCalculation(message="Sin cálculos guardados") {
        currentCalculation=null;
        $("projection-content").hidden=true;
        $("results-content").hidden=true;
        $("results-empty").hidden=false;
        $("calculation-state").className="";
        $("calculation-state").textContent=message;
        $("calculation-description").textContent="";
    }
    function calculationURL(template,id) {
        if (!/^\d+$/.test(String(id))) throw new Error("Identificador de cálculo inválido.");
        return template.replace("/0/","/"+encodeURIComponent(id)+"/");
    }
    function dateDisplay(value) {
        const date=new Date(value);
        return Number.isNaN(date.valueOf())?String(value):new Intl.DateTimeFormat("es-EC",{dateStyle:"short",timeStyle:"short",timeZone:"America/Guayaquil"}).format(date);
    }
    function fillCalculationOptions(preferred) {
        const picker=$("calculation-select");
        picker.replaceChildren();
        if (!calculations.length) {
            picker.append(new Option("Sin cálculos guardados",""));
            clearCalculation();
            return;
        }
        calculations.forEach(c=>picker.append(new Option("#"+c.id+" · "+dateDisplay(c.fecha)+" · "+(c.vigente?"Vigente":"Desactualizado"),String(c.id))));
        picker.value=calculations.some(c=>String(c.id)===String(preferred))?String(preferred):String(calculations[0].id);
    }
    async function showCalculation(id) {
        clearCalculation("Consultando cálculo…");
        const [detalle,resumen]=await Promise.all([api(calculationURL(app.dataset.calculoUrl,id)),api(calculationURL(app.dataset.resumenUrl,id))]);
        if (String(detalle.escenario_id)!==String(current)||String(detalle.id)!==String(id)||String(resumen.calculo_id)!==String(id))
            throw new APIError("El cálculo no corresponde al escenario seleccionado.",400);
        renderCalculation({detalle,resumen});
        previewStatus("Mostrando el cálculo guardado.");
        currentCalculation=String(id);
        const vigente=detalle.vigente===true&&resumen.vigente===true;
        $("calculation-state").className=vigente?"current":"stale";
        $("calculation-state").textContent="#"+id+" · "+(vigente?"Vigente":"Desactualizado");
        $("calculation-description").textContent="Guardado "+dateDisplay(detalle.fecha)+" · Revisión "+detalle.revision_entradas+" · "+(labels[detalle.tipo_periodo]||detalle.tipo_periodo)+" · "+detalle.horizonte+" períodos.";
    }
    async function refreshCalculations(preferred=currentCalculation) {
        calculations=await api(scenario().calculosUrl);
        fillCalculationOptions(preferred);
        if (calculations.length) await showCalculation($("calculation-select").value);
        controls();
    }
    function updateScenario(info,company) {
        const data=scenario();
        data.periodo=info.tipo_periodo;data.periodoLabel=labels[info.tipo_periodo]||info.tipo_periodo;
        data.horizonte=String(info.horizonte);data.unidad=company.unidad_medida;
        data.moneda=company.moneda;data.empresa=company.nombre;
        select.selectedOptions[0].textContent=company.nombre+" — "+info.nombre;
        setContext();
    }
    async function loadScenario() {
        if (busy) return;
        loaded=false;conflict=false;revision=null;calculations=[];
        dirtyHistory=false;dirtyLines=false;
        $("entry-workspace").hidden=true;
        clearCalculation();fillCalculationOptions(null);
        status("Consultando los datos guardados…");
        setBusy(true);
        try {
            let info,h,l,company;
            // Las consultas independientes deben compartir la misma revisión.
            // Si otro usuario guarda entre ellas, reintenta la lectura una sola vez.
            for (let attempt=0;attempt<2;attempt++) {
                [info,h,l,company]=await Promise.all([
                    api(scenario().escenarioUrl),api(scenario().historicosUrl),
                    api(scenario().lineasUrl),api(scenario().empresaUrl)]);
                if (String(info.revision_entradas)===String(h.revision_entradas)&&String(h.revision_entradas)===String(l.revision_entradas)) break;
                if (attempt===1) throw new APIError("El escenario cambió durante la consulta. Pulsa Recargar datos.",409);
            }
            revision=String(info.revision_entradas);
            updateScenario(info,company);
            fillHistory(h.historicos);fillLines(l);
            loaded=true;
            $("entry-workspace").hidden=false;
            status(canEdit?"Datos cargados desde el servidor. Guarda los cambios de cada pestaña antes de calcular.":"Datos cargados desde el servidor. Tu rol permite consultar, no modificar.","success");
            try {
                await refreshCalculations(null);
            } catch(error) {
                clearCalculation("No se pudo consultar el cálculo");
                status("Entradas cargadas. No se pudo consultar el historial: "+error.message+" Pulsa Recargar datos.","warning");
            }
        } catch(error) {
            loaded=false;
            status(error.message||"No se pudieron consultar los datos.","error");
        } finally {setBusy(false);}
    }
    function handleWriteError(error,container) {
        const messages=[error.message,...(error.details||[])];
        if (error.status===409||error.status===0||error.status>=500||error.status===401||error.status===403) {
            conflict=true;
            messages.push("No se volverá a enviar automáticamente. Recarga los datos antes de continuar; se perderán cambios locales no guardados.");
            clearCalculation("Vuelve a consultar la vigencia del cálculo");
        }
        status(messages.join(" "),"error");
        if (container) report(container,messages,"");
        else previewStatus(messages.join(" "),"error");
    }
    async function saveEntries(container) {
        if (!editable()) return;
        const isHistory=container===history;
        if (!(isHistory?dirtyHistory:dirtyLines)) return;
        const values=isHistory?historyPayload():linesPayload();
        if (values===null) return;
        const saved=isHistory?savedHistory:savedLines;
        if (values.length<saved&&!window.confirm("Se reemplazarán los registros guardados y se eliminarán "+(saved-values.length)+" fila(s). ¿Continuar?")) return;
        const preferred=currentCalculation;
        setBusy(true);status("Guardando datos…");
        let result;
        try {
            result=await api(isHistory?scenario().historicosUrl:scenario().lineasUrl,"PUT",
                isHistory?{revision_entradas:BigInt(revision),historicos:values}:{revision_entradas:BigInt(revision),lineas:values});
        } catch(error) {handleWriteError(error,container);setBusy(false);return;}
        // El servidor ya confirmó el PUT. No informarlo como fallido si después falla un GET.
        revision=String(result.revision_entradas);
        if (isHistory) {dirtyHistory=false;fillHistory(result.historicos);}
        else {dirtyLines=false;fillLines(result);}
        const message=isHistory?"Históricos guardados correctamente.":"Líneas guardadas correctamente.";
        report(container,[],message);
        status(message+(dirty()?" Hay cambios sin guardar en la otra pestaña.":""),dirty()?"warning":"success");
        try {await refreshCalculations(preferred);}
        catch(error) {clearCalculation("No se pudo verificar la vigencia");status(message+" No se pudo actualizar el historial. Recarga para consultarlo.","warning");}
        finally {setBusy(false);}
    }
    async function generateCalculation() {
        if (!editable()||dirty()) return;
        setBusy(true);
        previewStatus("Generando y guardando el cálculo…");
        let detalle;
        try {
            detalle=await api(scenario().calculosUrl,"POST",{revision_entradas:BigInt(revision)});
        } catch(error) {handleWriteError(error,null);setBusy(false);return;}
        previewStatus("Cálculo #"+detalle.id+" guardado correctamente.","success");
        status("Cálculo #"+detalle.id+" guardado en el servidor.","success");
        try {await refreshCalculations(detalle.id);previewStatus("Cálculo #"+detalle.id+" guardado correctamente.","success");}
        catch(error) {
            clearCalculation("Cálculo guardado; falta cargar el detalle");
            previewStatus("Cálculo #"+detalle.id+" guardado. No se pudo consultar el detalle: recarga los datos; no es necesario generar otro.","warning");
            status("Cálculo #"+detalle.id+" guardado. Recarga para consultarlo.","warning");
        } finally {setBusy(false);}
    }
    $("share-mode").addEventListener("change",()=>{if(editable()) markDirty(lines);});
    $("generate-preview").addEventListener("click",generateCalculation);
    $("validate-history").addEventListener("click",()=>saveEntries(history));
    $("validate-lines").addEventListener("click",()=>saveEntries(lines));
    $("reload-entries").addEventListener("click",()=>{
        if (busy||dirty()&&!window.confirm("Se descartarán los cambios locales sin guardar. ¿Recargar los datos del servidor?")) return;
        previewStatus("Consulta un cálculo anterior o genera uno con los datos guardados.");
        loadScenario();
    });
    $("calculation-select").addEventListener("change",async event=>{
        if (busy||!event.target.value) return;
        setBusy(true);
        try {await showCalculation(event.target.value);previewStatus("Cálculo guardado seleccionado.");}
        catch(error){clearCalculation("No se pudo consultar el cálculo");previewStatus(error.message,"error");status(error.message,"error");}
        finally{setBusy(false);}
    });
    [history,lines].forEach(container=>{
        container.addEventListener("input",()=>{if(editable()) markDirty(container);});
        container.addEventListener("click",event=>{
            const button=event.target.closest("[data-remove]");
            if(!button||!editable()) return;
            const row=button.closest(".editor-row"), next=row.nextElementSibling||row.previousElementSibling;
            row.remove();renumber(container);markDirty(container);
            if(next) next.querySelector("input").focus();
            else $(container===history?"add-history":"add-line").focus();
        });
    });
    $("add-history").addEventListener("click",()=>{
        if(!editable()) return;
        const last=history.lastElementChild;
        insertRow(history,last?nextDate(fields(last,"fecha").value,scenario().periodo):"",true);
    });
    $("add-line").addEventListener("click",()=>{if(editable())insertRow(lines,"",true);});
    $("complete-dates").addEventListener("click", () => {
        if (!editable()) return;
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
        markDirty(history);
    });
    $("complete-share").addEventListener("click", () => {
        if (!editable()) return;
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
        markDirty(lines);
    });
    select.addEventListener("change",()=> {
        if (busy || dirty()&&!window.confirm("Cambiar de escenario descartará los cambios sin guardar. ¿Continuar?")) {select.value=current;return;}
        current=select.value;
        previewStatus("Consulta un cálculo anterior o genera uno con los datos guardados.");
        loadScenario();
    });
    window.addEventListener("beforeunload",event=>{
        if (dirty()||busy&&canEdit) {event.preventDefault();event.returnValue="";}
    });
    loadScenario();
})();
