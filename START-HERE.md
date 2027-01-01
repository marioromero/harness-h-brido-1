# Empieza con OK

Cuando el propietario responde una pregunta pendiente, registra lo resuelto y continúa en ese turno con la siguiente acción autorizada. Respeta solicitudes de pausa o solo consulta. Indica quién debe hacer qué y qué resultado permitirá avanzar. Pide OK en OpenCode solo si está inactivo y tiene una instrucción vigente comprobada. Si ya se intentó, diagnostica antes de repetir.

Adjunta el ZIP y escribe **OK** en el chat arquitecto. Si ya tienes un proyecto, abre su carpeta o conecta su repositorio. Si el chat no reconoce el archivo, descomprímelo y comparte START-HERE.md y AGENTS.md. No compartas credenciales.

## Para el arquitecto

Identifica el proyecto y las capacidades reales. Si solo hay un ZIP, lee AGENTS.md y el paso pendiente de docs/harness/BOOTSTRAP.md. Anota en el chat un punto de reanudación breve con decisiones confirmadas, entorno observado, pendiente y siguiente responsable. Tras crear el repositorio, transfiérelo a los registros del proyecto. Si ya existe estado, usa docs/harness/ARCHITECT.md y retoma el trabajo pendiente sin repetir la instalación. Nunca inicialices la plantilla original como producto.

En ambos chats, OK significa avanzar lo autorizado hasta necesitar una acción externa. Comprueba lo realizado, resuelve las tareas internas y si queda trabajo, termina con una sola indicación concreta. Si todo está resuelto, declara el cierre. Por ejemplo, «Abre Ajustes y toca la ayuda de Recordatorios. ¿Se lee bien y te queda claro para qué sirve?» Evita pedir otro OK en el mismo chat por trabajo que puedes terminar. Las decisiones de negocio, el gasto, la aceptación visual, el acceso sensible y el despliegue necesitan confirmación específica.

## Durante el desarrollo

- Pide una corrección o varias relacionadas juntas. Una palabra se comprueba localmente con el cambio exacto. Para un flujo nuevo se revisan sus requisitos y pruebas. ARCH verifica los cambios críticos y sus pruebas. La revisión técnica adicional depende del perfil y del proyecto.
- Para pantallas nuevas o cambios de diseño, el arquitecto define la composición en una especificación de vista. OpenCode implementa lo aprobado y advierte defectos concretos.
- En modo interactivo, el arquitecto envía y comprueba el encargo. Si OpenCode está inactivo y hay trabajo pendiente confirmado, basta escribir **OK** allí. Mientras trabaja o se ejecutan las pruebas automáticas, no repitas la indicación.
- En FRONTEND el arquitecto prepara una vista con datos de ejemplo y revisa el resultado en pantalla. Te indica qué abrir, qué probar y qué decisión falta. Evalúa si se entiende y se puede usar. El equipo comprueba las reglas de negocio en BACKEND y la conexión real en INTEGRATION.
- Cuando una operación autorizada requiera acceso, comprueba el servicio en una terminal privada. Usa la opción `--ensure` para completar solo lo que falta y verifica la conexión antes de continuar. Nunca compartas valores por chat.
- Al cerrar una característica verás avance al PMV y al plan completo, junto con lo pendiente de aceptación. La publicación en producción se decide por separado.
