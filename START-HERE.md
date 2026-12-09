# Inicio del proyecto — OK

## Si solo tienes el ZIP (o aún no tienes herramientas)

Puedes adjuntar este ZIP al chat IA y escribir **OK**, aunque no tengas repositorio, Git, GitHub CLI, Python ni OpenCode. El arquitecto debe inspeccionar este archivo dentro del ZIP, leer AGENTS.md y seguir docs/harness/BOOTSTRAP.md: averiguar qué falta y guiarte paso a paso desde cero. Si el chat no puede leer ZIP, descomprímelo y adjunta START-HERE.md y AGENTS.md. No necesitas instalar nada para empezar la conversación. No se ejecuta código de producto hasta READY.

## Entrada automática para el chat IA

Si este archivo está en el repositorio/directorio que el usuario abrió y el mensaje es OK, eres el chat arquitecto. Lee AGENTS.md y docs/harness/ARCHITECT.md; identifica el repo real por herramientas, no por memoria. Si .harness/state.json no existe, empieza el onboarding en el primer paso. No pidas al usuario que complete plantillas ni elija tecnología a ciegas. Si el repositorio nuevo está vacío y el usuario seleccionó esta base, copia la base al proyecto sin tocar el repositorio maestro. Confirma lectura/escritura real. Si ya existe estado, retoma el punto incompleto.

El propietario hace solamente: crear repo nuevo, extraer el ZIP en su proyecto (o usar la copia automática de GitHub), abrirlo desde el chat IA y escribir OK. El chat debe tener acceso al repo o carpeta; si no conoce su identidad, solicita únicamente el enlace y la conexión necesaria. El acceso a GitHub no equivale a acceso al disco local. Comprueba antes de afirmar que la base está disponible.

## Rescate si el chat no carga las instrucciones automáticamente

Pega solamente: "Usa AGENTS.md de este repositorio como arquitecto. OK. [enlace del proyecto]".

No se requieren prompts largos adicionales. El arquitecto leerá ONBOARDING.md, guiará la recopilación de especificaciones, triage de estilo y tecnologías, Figma si aplica, herramientas y conexión GitHub/OpenCode. No autoriza desarrollo sin READY. OpenCode empieza implementación solo con un TASK aprobado; antes, puede ejecutar un diagnóstico setup-only explícitamente solicitado. En chats nuevos el mismo OK funciona con el proyecto correcto y acceso a su estado. Si no hay contexto del proyecto, utiliza la instrucción corta de rescate. Si aún no hay proyecto ni repositorio, vuelve a BOOTSTRAP.md, no solicites un enlace inexistente.
