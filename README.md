# Harness Híbrido

Base agnóstica de proyecto: chat IA arquitecto + OpenCode ejecutor + GitHub para estado, relevos y CI. Front-first, sistema de diseño maestro, aceptación visual humana y QA independiente.

## Si partes desde cero

Adjunta el ZIP al chat IA y escribe **OK**. Si aún no tienes GitHub, repositorio, Git, Python, GitHub CLI u OpenCode, el arquitecto debe guiarte desde el primer requisito faltante según `docs/harness/BOOTSTRAP.md`. No necesitas preparar todo de antemano ni saber programar. Si el chat no puede inspeccionar el ZIP, extrae y adjunta `START-HERE.md` y `AGENTS.md`.

## Primer uso: crear, descomprimir, abrir, OK

1. Crea un repositorio vacío para el nuevo proyecto en GitHub (o usa esta base como plantilla).
2. Descarga el ZIP de la base y extrae su contenido — incluyendo directorios ocultos .opencode y .github — en la raíz del proyecto. No desarrolles tu producto en este repositorio base. Si tienes el conector GitHub habilitado, el arquitecto puede copiar la base directamente al repo nuevo vacío, previa comprobación de identidad; no necesitas hacerlo dos veces.
3. Abre un chat IA con el repositorio del proyecto seleccionado/accesible. Escribe **OK**. El arquitecto lee AGENTS.md y comienza/resume el onboarding. Si el chat no recibió la identidad del repo, comparte solo su enlace y OK. Un chat aislado que solo recibe OK no puede adivinar qué repositorio usar. Si los archivos solo están en tu equipo, permite al chat acceder al directorio o publicar la base en GitHub; el conector GitHub no lee archivos locales sin sincronizar.

No hay que completar JSON, seleccionar librerías ni copiar un prompt largo. START-HERE.md es la entrada/rescate si un chat necesita una instrucción de contexto. El arquitecto pregunta lo necesario, propone decisiones técnicas, crea archivos dinámicos y dirige comprobaciones paso a paso.

El núcleo usa Python estándar y Git; es agnóstico al stack de producto y proveedor/modelo IA. La metodología concreta utiliza GitHub, GitHub CLI, OpenCode y, para interfaces, Figma Make según lo solicitado; no pretende ser agnóstica a esas herramientas. Los adaptadores OpenCode disponibles se declaran en templates/opencode-versions.json. Cada proyecto define y valida sus adaptadores, dependencias, CI y kit visual. UI: triage de diseño, stack e identidad visual aprobada (paleta HEX, tipografía, logo/wordmark o sin logo) antes del prompt Figma, kit aprobado, frontend con datos sintéticos y aceptación de flujos completos antes de backend real. Headless: omite diseño con justificación.

No se permite iniciar funcionalidad de producto hasta superar el onboarding. Es posible generar infraestructura vacía y diagnósticos setup-only, no producto. Documentación operativa: AGENTS.md, docs/harness/READING-MAP.md. La base es reutilizable; requisitos, grupos y decisiones tienen registros individuales e índices compactos. La identidad de la plantilla está en .harness-base, no en código. No existen aprobaciones repetitivas ni hardening adicional; los permisos son reglas de operación, no aislamiento del sistema operativo. Si utilizas esta base como una nueva plantilla upstream, actualiza el marcador de identidad.

Version 1.2: executable setup, control-only CI, exact-tree PR proof, directed corrections/carry, deterministic delivery, selective component context. No extra publisher agent, monitoring or security-hardening program.
