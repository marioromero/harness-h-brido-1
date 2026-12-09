"""Design triage validation and personalized master-template prompt."""
from __future__ import annotations

from .common import *

TEXT_SOURCE = frozenset({".css",".scss",".sass",".less",".js",".jsx",".ts",".tsx",
                        ".vue",".svelte",".html",".htm",".svg",".json",".md",".txt",
                        ".xml",".yaml",".yml",".dart",".swift",".kt",".java",".cs",".py"})


def source_digest(path):
    data = path.read_bytes()
    if path.suffix.lower() in TEXT_SOURCE:
        data = data.replace(b"\r\n", b"\n")
    return hash_bytes(data)


def validate_triage(design):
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
    return t


def prompt(root):
    p=profile(root)
    need(p["ui"]!="none","design is not applicable to headless projects")
    t=validate_triage(read(root,".harness/design.json"))
    dependencies="\n".join("- "+d["name"]+" ("+d["version_constraint"]+"): "+d["purpose"]+
                           "; license: "+d["license"] for d in t["dependencies"])
    controls="\n".join("- "+key+": "+t["control_details"][key]["description"]+
                       "; states/variants: "+", ".join(t["control_details"][key]["states"])
                       for key in t["controls"])
    if p.get("owner_language","").lower().startswith("es"):
        return f"""Crea una PLANTILLA MAESTRA DE INTERFAZ / SISTEMA DE DISEÑO reutilizable para {p['name']}. No prototipes el producto ni generes pantallas completas de funcionalidades. Entrega solo un catálogo navegable de componentes y primitivas de layout, con ejemplos sintéticos. No implementes lógica de negocio, autenticación real, backend, base de datos ni servicios externos.

Dirección visual: {t['visual_direction']}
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

Define tokens compartidos, variantes, props/importaciones o clases reutilizables según la tecnología indicada. Usa HTML semántico cuando corresponda, etiquetas, foco, teclado, contraste y responsive. No dupliques estilos por instancia ni añadas un framework de interfaz por defecto. Si Figma no puede producir directamente el stack objetivo, conserva la galería como referencia visual y exporta tokens/estilos/componentes portables para adaptación; no sustituyas silenciosamente la tecnología. No uses datos reales ni activos sin licencia.

Entrega código exportable y ejecutable, índice de componentes/estados, fuentes de tokens, dependencias y licencias, e instrucciones breves de ejecución de la galería. Una o varias páginas según el inventario indicado, nunca pantallas funcionales del sistema."""
    return f"""Create a reusable MASTER UI TEMPLATE / DESIGN SYSTEM for {p['name']}. Deliver only a navigable component gallery and layout primitives with synthetic examples, not complete product feature pages or a business-system prototype. No business logic, real authentication, backend, database or external service integration.

Visual direction: {t['visual_direction']}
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

Use shared semantic tokens and reusable variants, props/imports or classes as appropriate. Apply semantic HTML where relevant, labels, keyboard/focus behavior, accessible contrast and responsiveness. Do not introduce a framework or library by default. If the exporter cannot match the target stack, keep the gallery as a visual reference and export portable tokens/styles/components for adaptation; do not silently replace the selected stack. No real data or unlicensed assets.

Deliver runnable exportable code, component and state index, token sources, dependency/license inventory and brief gallery run instructions. Use the specified number/structure of gallery pages, not complete product features."""
