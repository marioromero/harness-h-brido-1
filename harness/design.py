"""Design triage validation and personalized master-template prompt."""
from __future__ import annotations

from .common import *

def source_digest(path):
    data=path.read_bytes()
    # Normalize textual UTF-8 regardless of framework/suffix; preserve binary.
    try:
        data.decode("utf-8")
        if b"\x00" not in data:
            data=data.replace(b"\r\n",b"\n")
    except UnicodeDecodeError:
        pass
    return hash_bytes(data)


def validate_branding(branding, root=None):
    """Require a real identity decision before exporting a design brief."""
    need(isinstance(branding,dict),"brand identity missing; approve colors, typography and logo decision before Figma")
    for field in ("display_name","typography","identity_direction"):
        need(isinstance(branding.get(field),str) and branding[field].strip(),
             "brand identity missing "+field)
    palette=branding.get("palette")
    need(isinstance(palette,dict) and {"primary","background","text"} <= palette.keys()
         and all(isinstance(k,str) and re.fullmatch(r"[a-z][a-z0-9_-]*",k)
                 and isinstance(v,str) and re.fullmatch(r"#[0-9a-fA-F]{6}",v)
                 for k,v in palette.items()),"approved palette needs primary, background and text hex colors")
    logo=branding.get("logo")
    need(isinstance(logo,dict) and logo.get("mode") in ("ASSET","WORDMARK","NONE"),
         "explicit logo decision required")
    need(isinstance(logo.get("rationale"),str) and logo["rationale"].strip(),
         "logo decision needs a rationale")
    if logo["mode"]=="ASSET":
        need(isinstance(logo.get("assets"),list) and logo["assets"],
             "approved logo source asset required")
        need(isinstance(logo.get("usage"),str) and logo["usage"].strip(),"logo usage rules required")
        seen=set()
        for asset in logo["assets"]:
            need(isinstance(asset,dict),"invalid logo asset")
            path=relative_path(asset.get("path"))
            need(path not in seen and Path(path).suffix.lower() in {".svg",".png",".webp",".jpg",".jpeg",".ico"}
                 and HEX.fullmatch(asset.get("sha256",""))
                 and isinstance(asset.get("provenance"),str) and asset["provenance"].strip(),
                 "logo asset path, digest or provenance missing")
            seen.add(path)
            if root is not None:
                source=safe_file(root,path)
                need(source.is_file() and source_digest(source)==asset["sha256"],
                     "approved logo asset missing or changed: "+path)
    elif logo["mode"]=="WORDMARK":
        need(isinstance(logo.get("text"),str) and logo["text"].strip()
             and isinstance(logo.get("usage"),str) and logo["usage"].strip(),
             "approved text mark and usage rules required")
    return branding


def validate_triage(design, root=None):
    t = design.get("triage") or {}
    need(t.get("status") == "APPROVED" and t.get("actor") == "OWNER"
         and t.get("receipt") and t.get("observed_at"),
         "design triage not approved; determine style and compatible styling before Figma")
    for field in ("visual_direction","audience_devices","interaction_density","accessibility",
                  "styling","frontend_target","rationale","gallery_structure","export_strategy","tokens_direction"):
        need(isinstance(t.get(field),str) and t[field].strip(), "design triage missing "+field)
    controls=t.get("controls")
    need(isinstance(controls,list) and controls and all(isinstance(x,str) and x.strip() for x in controls)
         and len(set(controls))==len(controls), "design control inventory missing/duplicated")
    details=t.get("control_details")
    need(isinstance(details,dict) and set(details)==set(controls),
         "every control needs a reusable description and applicable states")
    for key in controls:
        item=details[key]
        need(isinstance(item,dict) and isinstance(item.get("description"),str) and item["description"].strip()
             and isinstance(item.get("states"),list) and item["states"]
             and all(isinstance(x,str) and x.strip() for x in item["states"]),
             "incomplete control: "+key)
    need(isinstance(t.get("dependencies"),list) and all(isinstance(dep,dict) and
         all(isinstance(dep.get(k),str) and dep[k].strip() for k in ("name","version_constraint","purpose","license"))
         for dep in t["dependencies"]), "design dependency decision incomplete")
    validate_branding(t.get("branding"),root)
    return t


def text_contrast(palette):
    """Relative luminance ratio for the validated opaque base color pair."""
    def luminance(color):
        def linear(offset):
            s = int(color[offset:offset+2], 16) / 255
            return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

        return 0.2126 * linear(1) + 0.7152 * linear(3) + 0.0722 * linear(5)

    low, high = sorted(luminance(palette[key]) for key in ("text", "background"))
    return (high + 0.05) / (low + 0.05)


def prompt(root):
    p=profile(root)
    need(p["ui"]!="none","design is not applicable to headless projects")
    t=validate_triage(read(root,".harness/design.json"),root)
    contract=""
    if p["schema"]==2:
        from .policy import stack
        contract=json.dumps(stack(t),ensure_ascii=False)+"\n"
        contract+=("Entrega componentes ejecutables con estos imports, props y build exactos. Si el export no es compatible, declara la incompatibilidad y conserva tokens y referencia visual. Día y noche obligatorios."
                   if p["owner_language"].startswith("es") else
                   "Deliver runnable components with these exact imports, props and build. Report unsupported exports and retain tokens and visual references. Day and night required.")
        contract+="\nDay / night · día / noche — semantic tokens, contrast, focus, keyboard, responsive states, icons, logos, overlays, forms, tables, controls. One shared kit, system preference, persistent theme selection.\n"
    brand=t["branding"]
    need(text_contrast(brand["palette"]) >= 4.5,
         "base text/background contrast below 4.5:1 — revise the approved pair before generating the brief")
    palette=", ".join(k+"="+v for k,v in brand["palette"].items())
    logo=brand["logo"]
    logo_files=", ".join(a["path"] for a in logo.get("assets",[]))
    dependencies="\n".join("- "+d["name"]+" ("+d["version_constraint"]+"): "+d["purpose"]+
                           "; license: "+d["license"] for d in t["dependencies"])
    controls="\n".join("- "+key+": "+t["control_details"][key]["description"]+
                       "; states/variants: "+", ".join(t["control_details"][key]["states"])
                       for key in t["controls"])
    if p.get("owner_language","").lower().startswith("es"):
        logo_instruction = (
            "Utiliza exactamente los archivos aprobados que se adjuntarán: "+logo_files+
            ". No rediseñes ni sustituyas el logotipo. Uso: "+logo["usage"]
            if logo["mode"]=="ASSET" else
            "Usa la marca tipográfica aprobada: "+logo["text"]+". Uso: "+logo["usage"]
            if logo["mode"]=="WORDMARK" else
            "No generes logotipo ni símbolo de marca: "+logo["rationale"])
        return contract+f"""Crea una PLANTILLA MAESTRA DE INTERFAZ / SISTEMA DE DISEÑO reutilizable para {p['name']}. No prototipes el producto ni generes pantallas completas de funcionalidades. Entrega solo un catálogo navegable de componentes y primitivas de layout, con ejemplos sintéticos. No implementes lógica de negocio, autenticación real, backend, base de datos ni servicios externos.

Dirección visual: {t['visual_direction']}
Identidad aprobada: {brand['display_name']} — {brand['identity_direction']}
Paleta obligatoria (roles y HEX): {palette}
Tipografía aprobada: {brand['typography']}
Logotipo: {logo_instruction}
No inventes colores de marca alternativos ni sustituyas la tipografía. Declara cualquier limitación de exportación.
Usuarios y dispositivos: {t['audience_devices']}
Densidad e interacción: {t['interaction_density']}
Accesibilidad: {t['accessibility']}
Tecnología objetivo: {t['frontend_target']}
Estilos: {t['styling']}
Tokens visuales: {t['tokens_direction']}
Estructura de la galería: {t['gallery_structure']}
Estrategia de exportación: {t['export_strategy']}

Dependencias autorizadas (no añadas otras):
{dependencies or '- Ninguna librería adicional. Usa los estilos y tecnología indicados.'}

Componentes y estados reutilizables:
{controls}

Usa solo las decisiones internas. No consultes catálogos externos de patrones. Si falta una decisión, señala la duda. Muestra las variantes aplicables de edición breve y extensa, guardado en contexto y recuperación sin avisos duplicados. Exige contraste de texto normal de 4.5:1 y de indicadores esenciales de 3:1. En web comprueba texto al 200%, ancho de 320 px CSS, foco visible y objetivos táctiles de 44 × 44 px.

Usa etiquetas claras. Omite subtítulos y ayudas redundantes. Conserva nombres accesibles, avisos obligatorios, restricciones, consecuencias y errores con solución. Para los controles aprobados, muestra cómo configurar los estados iniciales y variantes según las decisiones indicadas. Cuando corresponda, prueba ayuda al enfocar, pasar el puntero o tocar, cierre y retorno del foco. Centraliza duración y curva de apertura y cierre, respeta el movimiento reducido y excluye controles ocultos del orden de foco.

Define tokens compartidos, variantes, props/importaciones o clases reutilizables según la tecnología indicada. Usa HTML semántico cuando corresponda, etiquetas, foco, teclado, contraste y responsive. No dupliques estilos por instancia ni añadas un framework de interfaz por defecto. Si Figma no puede producir directamente el stack objetivo, conserva la galería como referencia visual y exporta tokens/estilos/componentes portables para adaptación; no sustituyas silenciosamente la tecnología. No uses datos reales ni activos sin licencia.

Entrega código exportable y ejecutable, índice de componentes/estados, fuentes de tokens, dependencias y licencias, e instrucciones breves de ejecución de la galería. Una o varias páginas según el inventario indicado, nunca pantallas funcionales del sistema."""
    logo_instruction = (
        "Use the exact approved assets to be attached: "+logo_files+
        ". Do not redesign or replace the logo. Usage: "+logo["usage"]
        if logo["mode"]=="ASSET" else
        "Use the approved wordmark: "+logo["text"]+". Usage: "+logo["usage"]
        if logo["mode"]=="WORDMARK" else
        "Do not generate a logo or brand symbol: "+logo["rationale"])
    return contract+f"""Create a reusable MASTER UI TEMPLATE / DESIGN SYSTEM for {p['name']}. Deliver only a navigable component gallery and layout primitives with synthetic examples, not complete product feature pages or a business-system prototype. No business logic, real authentication, backend, database or external service integration.

Visual direction: {t['visual_direction']}
Approved identity: {brand['display_name']} — {brand['identity_direction']}
Required palette (roles and HEX): {palette}
Approved typography: {brand['typography']}
Logo: {logo_instruction}
Do not invent alternative brand colors or substitute the typeface. Disclose export limitations.
Audience and devices: {t['audience_devices']}
Interaction density: {t['interaction_density']}
Accessibility: {t['accessibility']}
Target frontend: {t['frontend_target']}
Styling: {t['styling']}
Visual tokens: {t['tokens_direction']}
Gallery structure: {t['gallery_structure']}
Export strategy: {t['export_strategy']}

Approved dependencies only:
{dependencies or '- No additional libraries. Use the specified technology and styling.'}

Reusable controls and states:
{controls}

Use internal decisions only. Do not consult external pattern catalogs. Flag missing choices. Show applicable short and extended editing variants, in-place save feedback and recovery without duplicate notices. Require 4.5:1 ordinary text contrast and 3:1 for essential indicators. On web check 200% text, 320 CSS px width, visible focus and 44 × 44 px touch targets.

Use clear labels. Omit redundant subtitles and hints. Keep accessible names, required disclosures, constraints, consequences and actionable errors. Show configurable initial states and variants as specified for approved controls. Where applicable exercise help on focus, hover and tap, dismissal and return focus. Share opening and closing durations and easing, respect reduced motion and exclude hidden controls from focus order.

Use shared semantic tokens and reusable variants, props/imports or classes as appropriate. Apply semantic HTML where relevant, labels, keyboard/focus behavior, accessible contrast and responsiveness. Do not introduce a framework or library by default. If the exporter cannot match the target stack, keep the gallery as a visual reference and export portable tokens/styles/components for adaptation; do not silently replace the selected stack. No real data or unlicensed assets.

Deliver runnable exportable code, component and state index, token sources, dependency/license inventory and brief gallery run instructions. Use the specified number/structure of gallery pages, not complete product features."""
