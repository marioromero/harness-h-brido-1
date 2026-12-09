# Harness Híbrido

Plantilla agnóstica de proyecto: Chat IA (arquitecto) + OpenCode (ejecutor) + GitHub (estado, handoff y CI). Front-first, aceptación visual humana y QA independiente.

**Para empezar un proyecto:** copia el contenido de este repositorio a un repositorio nuevo (no desarrolles tu producto en este repositorio base). Abre un chat IA con acceso al repositorio del proyecto y pega la instrucción de `START-HERE.md`. No necesitas elegir stack ni completar plantillas por tu cuenta: el arquitecto dirige el onboarding, pregunta lo que falte y crea los archivos dinámicos.

El núcleo usa Python estándar y Git; no presupone framework, lenguaje, motor de base de datos, proveedor de IA ni modelo de pago. Cada proyecto define y valida sus adaptadores, dependencias, CI, contratos y kit visual durante onboarding.

No se permite iniciar funcionalidad de producto hasta superar el onboarding. Los proyectos con UI requieren un sistema de diseño maestro aprobado y una primera fase de frontend con datos sintéticos. El backend se desbloquea después de la aceptación visual de los flujos planificados.

Documentación de operación: `AGENTS.md` y `docs/harness/READING-MAP.md`. La base es reutilizable; las decisiones y evidencias de cada proyecto se conservan en su propio repositorio.
