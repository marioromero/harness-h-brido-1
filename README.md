# Harness Híbrido 2.6.1

Adjunta el ZIP al chat arquitecto y escribe **OK**. [Inicio](START-HERE.md) explica cómo partir incluso sin repositorio. No inicialices el maestro como aplicación.

| Si necesitas | Abre |
| --- | --- |
| Crear un proyecto o retomar uno | [Inicio](START-HERE.md) |
| Entender el trabajo de OpenCode | [Ejecución](docs/harness/EXECUTION.md) |
| Especificar vistas y dirección UX/UI | [Diseño ARCH](docs/harness/ARCH-UX.md), [Ejecución OC](docs/harness/FRONTEND-EXECUTION.md) y [Plantilla de vista](templates/view-spec.md) |
| Preparar modelos, CI y datos | [Onboarding](docs/harness/ONBOARDING.md) y [Adaptadores](docs/harness/ADAPTERS.md) |
| Revisar cambios, pruebas o migración | [Cambios](RELEASE.md) y [actualización de proyectos existentes](docs/harness/BOOTSTRAP.md#updating-an-existing-project) |
| Diagnosticar | [Comandos](docs/harness/CLI.md) |

ARCH revisa el flujo completo, incluidas sus propias decisiones de diseño, antes de pedir la aceptación del propietario. La guía de UX se carga por rol y por tarea.

El núcleo usa Python 3.11+ y Git. La entrega remota utiliza GitHub con Issues, Actions, PR y gh autenticado. Un proyecto nuevo comienza en borrador. Debe completar el onboarding y ejecutar pruebas reales de su tecnología antes de desarrollar.

Para comprobar el núcleo en un clon limpio usa `python -m unittest discover -s tests/harness -v`. No requiere OpenCode, bases productivas ni acceso a GitHub.
