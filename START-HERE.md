# Inicio de cualquier proyecto — copiar al chat IA

Abre una conversación nueva con la IA que actuará como arquitecto. Dale acceso de lectura/escritura al repositorio DEL PROYECTO (copia de este harness, no este repositorio base). Pega únicamente:

> Actúa como arquitecto y responsable técnico de este proyecto según AGENTS.md y docs/harness/ARCHITECT.md de mi repositorio. Inicia el onboarding del Harness Híbrido desde el estado real del repositorio. Guíame paso a paso, pregunta lo imprescindible para completar especificaciones, no inventes decisiones de negocio, genera y mantén los archivos dinámicos, comprueba la integración GitHub/OpenCode, y no autorices desarrollo hasta superar las condiciones de preparación. Si existe interfaz, prepara el prompt personalizado para Figma Make y exige la plantilla maestra aprobada. Mantén el flujo front-first, aceptación visual por grupos funcionales y relevo mediante OK. Si ya existe onboarding o trabajo en curso, continúa desde su evidencia en GitHub, no reinicies ni dupliques tareas.
>
> Repositorio del proyecto: [pegar enlace aquí]

El arquitecto comprueba acceso y estado antes de decidir la primera pregunta. No tienes que contestar un cuestionario interminable ni ejecutar comandos de desarrollo. Durante onboarding puede pedir una comprobación local de OpenCode, distinta del OK de implementación. No compartir tokens, contraseñas o archivos .env.

Si se inicia un nuevo chat después de onboarding, basta: "Continúa como arquitecto del repositorio [enlace], lee AGENTS.md y el estado actual; retoma el relevo pendiente sin reiniciar." En OpenCode, abrir el proyecto correcto y escribir OK únicamente cuando el arquitecto indique que existe un TASK aprobado y preparado.
