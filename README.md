# Harness Híbrido 3.3.1

Adjunta el ZIP al chat arquitecto y escribe **OK**. [Inicio](START-HERE.md) explica cómo partir incluso sin repositorio. No inicialices el maestro como aplicación.

| Si necesitas | Abre |
| --- | --- |
| Crear un proyecto o retomar uno | [Inicio](START-HERE.md) |
| Entender el trabajo de OpenCode | [Ejecución](docs/harness/EXECUTION.md) |
| Especificar vistas y dirección UX/UI | [Diseño ARCH](docs/harness/ARCH-UX.md), [Ejecución OC](docs/harness/FRONTEND-EXECUTION.md) y [Plantilla de vista](templates/view-spec.md) |
| Preparar modelos, CI y datos | [Onboarding](docs/harness/ONBOARDING.md) y [Adaptadores](docs/harness/ADAPTERS.md) |
| Revisar cambios, pruebas o migración | [Cambios](RELEASE.md) y [actualización de proyectos existentes](docs/harness/BOOTSTRAP.md#updating-an-existing-project) |
| Diagnosticar | [Comandos](docs/harness/CLI.md) |

FRONTEND presenta estados preparados y controles usables. ARCH entrega una vista lista para revisar. Para reutilizar una ayuda basta instanciarla, añadir el texto y comprobarla en una pantalla representativa. BACKEND demuestra las reglas del servidor e INTEGRATION verifica la conexión real.

La [guía interna de UX](docs/harness/ARCH-UX.md) resuelve los controles, la composición y la recuperación de cada tarea. Cada proyecto conserva sus decisiones aprobadas.

Consulta [la auditoría de 3.3.0 y la comparación reproducible](docs/harness/AUDIT-3.3.md). El perfil nuevo activa `frontend_mode` en `VISUAL`. En instalaciones existentes, [adopta el cambio entre tareas](docs/harness/BOOTSTRAP.md#updating-an-existing-project) y conserva las regresiones vigentes.

El núcleo usa Python 3.11+ y Git. La entrega remota utiliza GitHub con Issues, Actions, PR y gh autenticado. Un proyecto nuevo comienza en borrador. Debe completar el onboarding y ejecutar pruebas reales de su tecnología antes de desarrollar.

Para comprobar el núcleo en un clon limpio usa `python -m unittest discover -s tests/harness -v`. No requiere OpenCode, bases productivas ni acceso a GitHub.
