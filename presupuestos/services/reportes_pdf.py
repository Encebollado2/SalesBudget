"""Dibujo de los reportes PDF con ReportLab (S3-02 y S3-03).

Este módulo no usa Django ni la base de datos: recibe el diccionario que
arma `reportes.datos_reporte(calculo)` y devuelve los bytes del PDF.
Así se puede probar sin servidor y la API solo entrega el archivo.
"""
from datetime import date
from pathlib import Path
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# --- Letra: Bitstream Vera viene dentro de ReportLab (también en Windows) y
# tiene tildes, ñ y el ². Se incrusta en el PDF, así se ve igual en todo lado.
if "Vera" not in pdfmetrics.getRegisteredFontNames():
    pdfmetrics.registerFont(TTFont("Vera", "Vera.ttf"))
    pdfmetrics.registerFont(TTFont("VeraBd", "VeraBd.ttf"))
    pdfmetrics.registerFont(TTFont("VeraIt", "VeraIt.ttf"))
    pdfmetrics.registerFont(TTFont("VeraBI", "VeraBI.ttf"))
    registerFontFamily("Vera", normal="Vera", bold="VeraBd", italic="VeraIt", boldItalic="VeraBI")
    # Vera no tiene la letra Σ: se usa una copia mínima de DejaVu Sans que solo trae ese símbolo.
    pdfmetrics.registerFont(TTFont("Sigma", str(Path(__file__).resolve().parent.parent / "fonts" / "DejaVuSans-Sigma.ttf")))

# --- Colores y estilos (los de la interfaz de SalesBudget) -----------------

NAVY = colors.HexColor("#0f2d3d")
TEAL = colors.HexColor("#0b7a70")
GRIS = colors.HexColor("#9fb4ba")
TINTE = colors.HexColor("#e1f1ee")
LINEA = colors.HexColor("#c9d8d6")
TEXTO_SUAVE = colors.HexColor("#4f6470")
ROJO = colors.HexColor("#a3412c")
ROJO_FONDO = colors.HexColor("#fbe9e5")

E = {
    "titulo": ParagraphStyle("titulo", fontName="VeraBd", fontSize=18, leading=22, textColor=NAVY, spaceAfter=2),
    "subtitulo": ParagraphStyle("subtitulo", fontName="Vera", fontSize=10, leading=13, textColor=TEXTO_SUAVE, spaceAfter=10),
    "h2": ParagraphStyle("h2", fontName="VeraBd", fontSize=13, leading=16, textColor=NAVY, spaceBefore=12, spaceAfter=6),
    "texto": ParagraphStyle("texto", fontName="Vera", fontSize=9.5, leading=13, spaceAfter=4),
    "nota": ParagraphStyle("nota", fontName="Vera", fontSize=8, leading=10.5, textColor=TEXTO_SUAVE, spaceBefore=3),
    "celda": ParagraphStyle("celda", fontName="Vera", fontSize=8.5, leading=11),
    "celda_der": ParagraphStyle("celda_der", fontName="Vera", fontSize=8.5, leading=11, alignment=TA_RIGHT),
    "aviso": ParagraphStyle(
        "aviso", fontName="VeraBd", fontSize=9.5, leading=13, textColor=ROJO,
        backColor=ROJO_FONDO, borderColor=ROJO, borderWidth=0.8, borderPadding=7,
        spaceBefore=4, spaceAfter=12,
    ),
    "kpi_valor": ParagraphStyle("kpi_valor", fontName="VeraBd", fontSize=15, leading=18, textColor=TEAL),
    "kpi_texto": ParagraphStyle("kpi_texto", fontName="Vera", fontSize=8, leading=10, textColor=TEXTO_SUAVE),
}

AVISO_DESACTUALIZADO = (
    "CÁLCULO DESACTUALIZADO: los datos del escenario cambiaron después de este cálculo. "
    "El reporte muestra los resultados guardados en el cálculo n.º {id} (revisión {revision})."
)

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
SIGMA = '<font face="Sigma">Σ</font>'


# --- Formatos (estilo Ecuador: 1.240,50) -----------------------------------


def _dec(valor):
    return Decimal(str(valor))


def numero(valor, decimales=0):
    """1240 -> '1.240'; 152262 con 2 decimales -> '152.262,00'."""
    if valor is None:
        return "—"
    cantidad = _dec(valor).quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP)
    texto = f"{cantidad:,.{decimales}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def dinero(valor, moneda="USD"):
    return f"{moneda} {numero(valor, 2)}"


def porcentaje_texto(valor):
    if valor is None:
        return "No aplica"
    signo = "+" if valor > 0 else ""
    return f"{signo}{numero(valor, 2)} %"


def etiqueta_periodo(iso, tipo_periodo):
    """Nombre corto del período según su tipo."""
    fecha = date.fromisoformat(iso)
    if tipo_periodo == "semanal":
        return f"Sem. {fecha:%d/%m/%Y}"
    if tipo_periodo == "trimestral":
        return f"T{(fecha.month - 1) // 3 + 1} {fecha.year}"
    if tipo_periodo == "anual":
        return str(fecha.year)
    return f"{MESES[fecha.month - 1]} {fecha.year}"


def _p(texto, estilo="celda"):
    return Paragraph(texto, E[estilo])


# --- Piezas reutilizables ---------------------------------------------------


def _tabla(filas, anchos, derecha_desde=1, fila_total=False):
    """Tabla con encabezado de color y números alineados a la derecha."""
    datos = []
    for i, fila in enumerate(filas):
        celdas = []
        for j, valor in enumerate(fila):
            if i == 0:
                celdas.append(Paragraph(f"<b>{valor}</b>", ParagraphStyle(
                    "th", parent=E["celda_der" if j >= derecha_desde else "celda"], textColor=colors.white)))
            else:
                estilo = "celda_der" if j >= derecha_desde else "celda"
                negrita = fila_total and i == len(filas) - 1
                celdas.append(_p(f"<b>{valor}</b>" if negrita else valor, estilo))
        datos.append(celdas)
    tabla = Table(datos, colWidths=anchos, repeatRows=1)
    estilo = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("LINEBELOW", (0, 1), (-1, -1), 0.5, LINEA),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if fila_total:
        estilo.append(("BACKGROUND", (0, -1), (-1, -1), TINTE))
    tabla.setStyle(TableStyle(estilo))
    return tabla


def _grafico_barras(etiquetas, valores, colores_barras, titulo, ancho=17 * cm, alto=6.2 * cm):
    """Barras verticales con un color por barra y el valor encima."""
    dibujo = Drawing(ancho, alto)
    dibujo.add(String(0, alto - 12, titulo, fontName="VeraBd", fontSize=9, fillColor=NAVY))
    grafico = VerticalBarChart()
    grafico.x, grafico.y = 30, 28
    grafico.width, grafico.height = ancho - 40, alto - 60
    grafico.data = [[float(v) for v in valores]]
    grafico.categoryAxis.categoryNames = etiquetas
    grafico.categoryAxis.labels.fontName = "Vera"
    grafico.categoryAxis.labels.fontSize = 7
    grafico.valueAxis.labels.fontName = "Vera"
    grafico.valueAxis.labels.fontSize = 7
    grafico.valueAxis.valueMin = 0
    maximo = max([float(v) for v in valores] + [1])
    grafico.valueAxis.valueMax = maximo * 1.18
    grafico.valueAxis.labelTextFormat = lambda v: numero(v)
    grafico.bars.strokeColor = None
    grafico.barLabelFormat = lambda v: numero(v)
    grafico.barLabels.fontName = "VeraBd"
    grafico.barLabels.fontSize = 7
    grafico.barLabels.nudge = 7
    for i, color in enumerate(colores_barras):
        grafico.bars[(0, i)].fillColor = color
    dibujo.add(grafico)
    return dibujo


def _grafico_historico(d):
    etiquetas = [etiqueta_periodo(h["periodo_inicio"], d["tipo_periodo"]) for h in d["historicos"]]
    etiquetas += [etiqueta_periodo(p["periodo_inicio"], d["tipo_periodo"]) for p in d["periodos"]]
    valores = [h["unidades"] for h in d["historicos"]] + [p["unidades"] for p in d["periodos"]]
    colores_barras = [GRIS] * len(d["historicos"]) + [TEAL] * len(d["periodos"])
    titulo = f"Históricos (gris) y proyección (verde), en {d['unidad_medida'].lower()}"
    return _grafico_barras(etiquetas, valores, colores_barras, titulo)


def _encabezado(d, titulo, subtitulo):
    bloques = [
        _p(titulo, "titulo"),
        _p(escape(subtitulo), "subtitulo"),
    ]
    if not d["vigente"]:
        bloques.append(_p(AVISO_DESACTUALIZADO.format(id=d["calculo_id"], revision=d["revision_entradas"]), "aviso"))
    return bloques


def _datos_generales(d):
    filas = [
        ("Empresa", escape(d["empresa"])),
        ("Escenario", escape(d["escenario"])),
        ("Tipo de período · horizonte", f"{d['tipo_periodo'].capitalize()} · {d['horizonte']} períodos"),
        ("Unidad de medida · moneda", f"{escape(d['unidad_medida'])} · {d['moneda']}"),
        ("Cálculo", f"N.º {d['calculo_id']} del {d['fecha']} · revisión {d['revision_entradas']}"),
        ("Estado", "Vigente" if d["vigente"] else "<font color='#a3412c'><b>Desactualizado</b></font>"),
        ("Método", f"Mínimos cuadrados (motor {escape(d['version_motor'])})"),
    ]
    tabla = Table([[_p(f"<b>{a}</b>"), _p(b)] for a, b in filas], colWidths=[5.8 * cm, 11.2 * cm])
    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), TINTE),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINEA),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return tabla


def _documento(d, nombre_reporte, contenido):
    """Arma el PDF con encabezado y pie de página en todas las hojas."""
    salida = BytesIO()

    def marco(canvas, doc):
        canvas.saveState()
        ancho, alto = A4
        canvas.setFillColor(NAVY)
        canvas.setFont("VeraBd", 9)
        canvas.drawString(2 * cm, alto - 1.2 * cm, "SalesBudget")
        canvas.setFont("Vera", 8)
        canvas.setFillColor(TEXTO_SUAVE)
        canvas.drawRightString(ancho - 2 * cm, alto - 1.2 * cm, f"{nombre_reporte} · {d['empresa']}")
        canvas.setStrokeColor(LINEA)
        canvas.line(2 * cm, alto - 1.4 * cm, ancho - 2 * cm, alto - 1.4 * cm)
        pie = f"Generado por {d['usuario'] or 'usuario del sistema'} el {d['generado']}"
        canvas.drawString(2 * cm, 1.1 * cm, pie)
        canvas.drawRightString(ancho - 2 * cm, 1.1 * cm, f"Página {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        salida, pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=1.8 * cm,
        title=f"{nombre_reporte} - {d['empresa']} - cálculo {d['calculo_id']}",
        author="SalesBudget",
    )
    doc.build(contenido, onFirstPage=marco, onLaterPages=marco)
    return salida.getvalue()


# --- Reporte empresarial (S3-03) -------------------------------------------


def pdf_empresarial(d):
    """Reporte final del presupuesto: históricos, procedimiento, proyecciones y ventas."""
    tipo, moneda, s = d["tipo_periodo"], d["moneda"], d["sumatorias"]
    c = []
    c += _encabezado(d, "Reporte empresarial del presupuesto de ventas",
                     f"{d['empresa']} · {d['escenario']}")

    c.append(_p("1. Datos generales", "h2"))
    c.append(_datos_generales(d))

    filas = [["Período", "Inicio del período", f"Unidades ({d['unidad_medida'].lower()})"]]
    for h in d["historicos"]:
        filas.append([etiqueta_periodo(h["periodo_inicio"], tipo), h["periodo_inicio"], numero(h["unidades"])])
    filas.append(["Total", "", numero(sum(h["unidades"] for h in d["historicos"]))])
    c.append(KeepTogether([_p("2. Ventas históricas", "h2"),
                           _tabla(filas, [5 * cm, 6 * cm, 6 * cm], derecha_desde=2, fila_total=True)]))

    c.append(_p("3. Método de mínimos cuadrados", "h2"))
    c.append(_p("La tendencia se estima con la recta Y = a + bX, donde X es el número del período "
                "e Y las unidades vendidas."))
    filas = [["X", "Período", "Y", "X²", "XY", "Y estimada"]]
    for fila in d["tabla_historica"]:
        filas.append([
            str(fila["x"]), etiqueta_periodo(fila["periodo_inicio"], tipo), numero(fila["y"]),
            numero(fila["x2"]), numero(fila["xy"]), numero(fila["y_estimada"], 2),
        ])
    filas.append([f"{SIGMA}X = {numero(s['suma_x'])}", f"n = {s['n']}", numero(s["suma_y"]),
                  numero(s["suma_x2"]), numero(s["suma_xy"]), ""])
    c.append(_tabla(filas, [2.6 * cm, 3 * cm, 2.6 * cm, 2.4 * cm, 3 * cm, 3.4 * cm],
                    derecha_desde=2, fila_total=True))

    n, sx, sy, sx2, sxy = (_dec(s[k]) for k in ("n", "suma_x", "suma_y", "suma_x2", "suma_xy"))
    numerador_b = n * sxy - sx * sy
    denominador_b = n * sx2 - sx * sx
    c.append(Spacer(1, 6))
    c.append(KeepTogether([
        _p(f"<b>Pendiente:</b> b = (n·{SIGMA}XY - {SIGMA}X·{SIGMA}Y) ÷ (n·{SIGMA}X² - ({SIGMA}X)²) = "
           f"({numero(n)}·{numero(sxy)} - {numero(sx)}·{numero(sy)}) ÷ ({numero(n)}·{numero(sx2)} - {numero(sx)}²) = "
           f"{numero(numerador_b)} ÷ {numero(denominador_b)} = <b>{numero(d['b'], 4)}</b>"),
        _p(f"<b>Intercepto:</b> a = ({SIGMA}Y - b·{SIGMA}X) ÷ n = "
           f"({numero(sy)} - {numero(d['b'], 4)}·{numero(sx)}) ÷ {numero(n)} = <b>{numero(d['a'], 4)}</b>"),
        _p(f"<b>Ecuación:</b> Y = {numero(d['a'], 4)} {'+' if _dec(d['b']) >= 0 else '-'} "
           f"{numero(abs(_dec(d['b'])), 4)}X · <b>R²</b> = {numero(d['r2'], 4) if d['r2'] is not None else 'no aplica'}"),
        _p("R² indica qué parte de la variación de las ventas explica la recta (1 = explica todo).", "nota"),
    ]))

    filas = [["X", "Período", "Inicio del período", "Valor estimado", "Unidades"]]
    for p in d["periodos"]:
        filas.append([str(p["x"]), etiqueta_periodo(p["periodo_inicio"], tipo), p["periodo_inicio"],
                      numero(p["valor_proyectado"], 4), numero(p["unidades"])])
    filas.append(["Total", "", "", "", numero(d["total_unidades"])])
    c.append(KeepTogether([
        _p("4. Proyecciones", "h2"),
        _tabla(filas, [1.8 * cm, 3.4 * cm, 3.8 * cm, 4 * cm, 4 * cm], derecha_desde=3, fila_total=True),
        Spacer(1, 8),
        _grafico_historico(d),
    ]))

    filas = [["Orden", "Línea", "Participación", f"Precio ({moneda})"]]
    for linea in d["lineas"]:
        filas.append([str(linea["orden"]), escape(linea["nombre"]), f"{numero(linea['participacion'], 2)} %",
                      numero(linea["precio"], 2)])
    c.append(KeepTogether([_p("5. Líneas de producto", "h2"),
                           _tabla(filas, [2 * cm, 7 * cm, 4 * cm, 4 * cm], derecha_desde=2)]))

    c.append(_p("6. Distribución de unidades y ventas brutas", "h2"))
    c.append(_p("Ventas brutas = unidades × precio. La suma de las líneas coincide con las unidades proyectadas."))
    filas = [["Período", "Línea", "Unidades", f"Ventas brutas ({moneda})"]]
    for p in d["periodos"]:
        for fila in p["distribucion"]:
            filas.append([etiqueta_periodo(p["periodo_inicio"], tipo), escape(fila["linea"]),
                          numero(fila["unidades"]), numero(fila["ventas_brutas"], 2)])
    c.append(_tabla(filas, [4 * cm, 5 * cm, 3.5 * cm, 4.5 * cm], derecha_desde=2))

    filas = [["Período", "Unidades", f"Ventas brutas ({moneda})"]]
    for p in d["resumen_periodos"]:
        filas.append([etiqueta_periodo(p["periodo_inicio"], tipo), numero(p["unidades"]), numero(p["ventas_brutas"], 2)])
    filas.append(["Total", numero(d["total_unidades"]), numero(d["total_ventas_brutas"], 2)])
    resumen_periodos = _tabla(filas, [6 * cm, 5 * cm, 6 * cm], fila_total=True)
    filas = [["Línea", "Unidades", f"Ventas brutas ({moneda})", "Part. en ventas"]]
    for linea in d["resumen_lineas"]:
        filas.append([escape(linea["nombre"]), numero(linea["unidades"]), numero(linea["ventas_brutas"], 2),
                      porcentaje_texto(linea["participacion_ventas"]).lstrip("+")])
    filas.append(["Total", numero(d["total_unidades"]), numero(d["total_ventas_brutas"], 2),
                  "100,00 %" if _dec(d["total_ventas_brutas"]) > 0 else "No aplica"])
    c.append(KeepTogether([
        _p("7. Resumen del presupuesto", "h2"),
        resumen_periodos,
        Spacer(1, 8),
        _tabla(filas, [5 * cm, 3.5 * cm, 5 * cm, 3.5 * cm], fila_total=True),
        _p("Valores sin descuentos ni impuestos. Reporte generado desde el cálculo guardado, sin recalcular.", "nota"),
    ]))

    return _documento(d, "Reporte empresarial", c)


# --- Reporte ejecutivo (S3-02) ---------------------------------------------


def _tarjetas(indicadores):
    """Fila de indicadores grandes: cada celda tiene el valor y su explicación."""
    fila = [[_p(valor, "kpi_valor"), _p(texto, "kpi_texto")] for valor, texto in indicadores]
    tabla = Table([fila], colWidths=[17 * cm / len(fila)] * len(fila))
    tabla.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.6, LINEA),
        ("INNERGRID", (0, 0), (-1, -1), 0.6, LINEA),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return tabla


def pdf_ejecutivo(d):
    """Resumen para el gerente: indicadores, gráficos y tabla, sin procedimiento."""
    tipo, moneda, ind = d["tipo_periodo"], d["moneda"], d["indicadores"]
    c = []
    primero = etiqueta_periodo(d["periodos"][0]["periodo_inicio"], tipo) if d["periodos"] else ""
    ultimo = etiqueta_periodo(d["periodos"][-1]["periodo_inicio"], tipo) if d["periodos"] else ""
    c += _encabezado(d, "Reporte ejecutivo de ventas proyectadas",
                     f"{d['empresa']} · {d['escenario']} · {primero} a {ultimo} · cálculo n.º {d['calculo_id']} "
                     f"del {d['fecha']}")

    unidad = d["unidad_medida"].lower()
    signo_b = "+" if _dec(d["b"]) > 0 else ""
    lider = escape(ind["linea_lider"]) if ind["linea_lider"] else "—"
    c.append(_tarjetas([
        (numero(ind["total_unidades"]), f"{unidad} proyectados en {d['horizonte']} períodos"),
        (dinero(ind["total_ventas_brutas"], moneda), "ventas brutas proyectadas"),
        (f"{signo_b}{numero(d['b'], 2)}", f"{unidad} de variación por período"),
        (lider, f"línea con más ventas ({dinero(ind['ventas_linea_lider'], moneda)})" if ind["linea_lider"] else "sin ventas proyectadas"),
    ]))

    if ind["crecimiento"] is None:
        texto_crecimiento = ("El crecimiento frente al último período histórico no aplica, porque ese período "
                             "tiene 0 unidades.")
    else:
        texto_crecimiento = (f"El primer período proyectado ({numero(ind['primer_proyectado'])} {unidad}) "
                             f"representa un cambio de <b>{porcentaje_texto(ind['crecimiento'])}</b> frente al último "
                             f"período histórico ({numero(ind['ultimo_historico'])} {unidad}).")
    c.append(Spacer(1, 10))
    c.append(_p(texto_crecimiento))
    r2 = f"R² = {numero(d['r2'], 4)}" if d["r2"] is not None else "R² no aplica"
    c.append(_p(f"Tendencia estimada: Y = {numero(d['a'], 2)} {'+' if _dec(d['b']) >= 0 else '-'} "
                f"{numero(abs(_dec(d['b'])), 2)}X ({r2}).", "nota"))

    c.append(Spacer(1, 8))
    c.append(_grafico_historico(d))

    c.append(Spacer(1, 6))
    nombres = [linea["nombre"] for linea in d["resumen_lineas"]]
    ventas = [linea["ventas_brutas"] for linea in d["resumen_lineas"]]
    c.append(_grafico_barras(nombres, ventas, [TEAL] * len(ventas), f"Ventas brutas por línea ({moneda})",
                             alto=5.6 * cm))

    c.append(_p("Resumen por período", "h2"))
    filas = [["Período", f"Unidades ({unidad})", f"Ventas brutas ({moneda})"]]
    for p in d["resumen_periodos"]:
        filas.append([etiqueta_periodo(p["periodo_inicio"], tipo), numero(p["unidades"]), numero(p["ventas_brutas"], 2)])
    filas.append(["Total", numero(d["total_unidades"]), numero(d["total_ventas_brutas"], 2)])
    c.append(_tabla(filas, [6 * cm, 5 * cm, 6 * cm], fila_total=True))
    c.append(_p("Valores sin descuentos ni impuestos, tomados del cálculo guardado.", "nota"))

    return _documento(d, "Reporte ejecutivo", c)
