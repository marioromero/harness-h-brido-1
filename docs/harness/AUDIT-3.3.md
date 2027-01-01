# Auditoría de Hybrid Harness 3.3.0

**Candidato del generador · 1 de enero de 2027**
Base revisada en [main, 4761b89](https://github.com/marioromero/harness-h-brido-1/tree/4761b89387f7faea7f9d8247a4e54f262f563ac7). Las rutas y líneas de diagnóstico corresponden a esa revisión. Este informe queda fuera de las lecturas normales de los agentes.

## Diagnóstico ejecutivo

El mayor ahorro potencial está en decidir qué debe demostrar la pantalla antes de empezar. La base ya separaba las reglas del servidor en su documentación, pero pedía pruebas funcionales al nivel 2 y extendía comprobaciones a otros consumidores. Además, una tarea técnicamente incompleta podía llegar a OpenCode. La versión 3.3.0 añade un modo de trabajo al perfil 2 y un solo campo de exclusión al paquete. Mantiene el esquema, el protocolo HH1, los permisos y las tres decisiones de aceptación.

1. **Prioridad alta, ARCH y OC.** Acotar la pantalla y preparar una respuesta. Una nueva instancia de ayuda comparte comportamiento con el componente aprobado. Sólo se amplía el alcance por un riesgo concreto, una obligación vigente o una diferencia observada. El coste de la primera pieza incluye comprobar su accesibilidad.
2. **Prioridad alta, núcleo.** Detectar errores en ARCH, antes de interrumpir otra sesión. Se invierte en comprobar la base remota y el presupuesto al despachar. Un rechazo local ahorra un relevo fallido. No hay datos para estimar cuántos rechazos ocurrirán.
3. **Prioridad media, núcleo y CI.** Evitar interpretar siete veces un comentario y releer recibos ya comprobados en la misma operación. Espaciar la espera cuando nada cambia. La respuesta puede tardar hasta dos minutos entre sondeos.
4. **Depende del consumidor.** Duración de compilación, dispositivos, datos locales, contratos, entornos y requisitos regulatorios dependen del perfil. Se mantienen las pruebas exigidas. El generador carece de información para recortar una suite concreta.

La referencia de unos 60 comandos, el cambio de seis archivos (+874/−107, luego +882/−109), el error de selector y los adaptadores de más de mil líneas son observaciones anónimas. No permiten atribuir demora a un modelo, probar que sobra una línea ni estimar tokens. No se consultaron consumidores, sesiones privadas ni sistemas de producto.

## Trazabilidad

| Responsabilidad y evidencia en 3.2.0 | Comportamiento y causa | Cambio, riesgo que se conserva y verificación |
| --- | --- | --- |
| ARCH y OC · `docs/harness/EXECUTION.md` 20, 25, 31, 33 y `docs/harness/FRONTEND-EXECUTION.md` 5–18 | Confirmado. El nivel 2 pedía tests funcionales. Se enumeraban interacciones y variantes sobre los consumidores. La duplicación efectiva en un proyecto sigue siendo hipótesis. | Comprobar la mecánica compartida una vez y verificar su composición en una pantalla. Buscar por región, rol y nombre exacto. Ampliar por recorte, foco o evento vecino. Ver `test_visual_focus.py`. |
| ARCH · `docs/harness/ARCH-UX.md` 112–114, `templates/view-spec.md` y `harness/project.py` 430, 458 | DESIGN ya requería especificación, escenarios y riesgo 2 o mayor. PRESERVE permitía reutilizar. La revisión amplia podía arrastrar recorridos ajenos. | Mantener la aprobación de diseño cuando cambia y el escenario visible acotado en las demás tareas. No se recorta una obligación heredada. Ver `test_view_specs.py`, `test_visual_revision.py` y `test_ux_acceptance.py`. |
| Contratos · `harness/project.py` 81–181, `docs/harness/BACKEND-HANDOFF.md`, `templates/project/DOMAIN.md` | La hoja de ruta ya comprobaba grupos por fase y las huellas de los contratos enlazados. Faltaba exigir un vínculo por requisito compartido en la fase visual. | VISUAL exige ese vínculo al validar el paquete. El responsable real y su prueba se escriben una vez en el contrato. ARCH revisa el sentido del texto. Una huella sólo prueba identidad. Ver `test_contracts_v3.py` y `test_frontend_v3.py`. |
| Núcleo y modelo · `harness/context.py` 23, 135, 200, `harness/handoff.py` 250 y `.opencode/agents/hh-orchestrator.md` | Había búsquedas por ID, anclas, intervalos y una vía literal. No había ruta específica para reutilizar. La amplitud real de una búsqueda queda a criterio del agente. | `focus` deriva tipo y comprobación. En REUSE el índice aprobado ya aporta fuente y ubicación. Se conserva cada escenario y se remite a las extensiones. No se construye otro índice ni se delega por rutina. |
| ARCH · `harness/handoff.py` 370, 440, `harness/project.py` 413 y 530, `harness/__main__.py` 270 | El marcador literal ya se validaba en reglas. La emisión omitía el plan y la comprobación de archivos en HEAD. Podía generar cabecera con actor incorrecto. | `work_packet` comparte controles entre despacho y primera reclamación. ARCH corrige formato, objetivos, base, alcance, plan o presupuesto antes de enviar. `test_dispatch_preflight.py` prueba también el rechazo sin consulta remota cuando falla el paquete. |
| Núcleo · `harness/project.py` 123, 184, 285, 334, 458 y `harness/policy.py` 196 | Se verificaban los mismos recibos por hoja de ruta, dependencia y barrera. Un recibo visual de perfil 2 volvía a cargar el paquete ya comprobado. | Usar el perfil, inventario y recibos del mismo recorrido. Mantener todas las comprobaciones independientes al cambiar de operación. En la prueba de dos grupos previos se lee una vez cada paquete y se detecta su edición posterior. |
| Relevo · `harness/handoff.py` 120, 151, 206, 370, `harness/operations.py` 142, 191 y `harness/proof.py` 168, 216 | La cadena vigente, las respuestas dirigidas y la recuperación de presupuestos ya existían. Repetir OK o detenerse en la acción propia es una decisión de sesión que el núcleo no puede observar por completo. | Analizar una vez la lectura estable. Mantener cotejo final, autor, secuencia, grupo y base. ARCH consume RESULT/BLOCK y actúa. El modo interactivo se define en OPERATIONS. Ver `test_live_routing.py`, `test_block_relay.py` y `test_resume_v3.py`. |
| CI · `harness/ci.py` 16, 175–238, 408, 460, `harness/impact.py` 12–55 y `templates/project-ci.yml.example` | FULL ya era el valor inicial. Un prefijo de control amplio podía incluir contratos o evidencia. La espera consultaba cada 15 segundos. | Excluir contratos base, reglas de arquitectura y evidencia, declarar NOT_RUN y espaciar consultas. Cambio mixto, gate o configuración requieren ejecución completa. Ver `test_ci_revision.py`. |
| Producto y CI · `harness/gates.py` 41–122, `harness/proof.py` 32–99, `harness/ci.py` 243–312 y `harness/remote.py` 39–75 | Ya se impedían comandos duplicados y pruebas filtradas como suite completa. El coste de identificar entradas y artefactos puede superar una compilación pequeña. | Mantener caché opcional y TTL máximo de dos horas. Conservar CI acumulativa y protección crítica. Integración por equivalencia sólo con árbol, entorno, PR e intento original acreditados. Probar cambios de insumos y origen en `test_adaptive.py` y `test_ci_revision.py`. |
| Recuperación · `harness/doctor.py` 148, `harness/publication.py` 36, 197, 220, `harness/delivery.py` 8–89, `docs/harness/CHECKOUT.md` | Ya se conservaban checkout, cambios locales, candidato y resumen ante interrupciones. El origen incierto requiere conciliación. | Omitir el comando adicional de recuperación sólo en una tarea nueva sobre base limpia conocida. La reclamación sigue comprobando publicación previa. Reanudar lo incierto antes de sincronizar. Ver `test_checkout.py` y `test_resume_v3.py`. |
| Configuración · `harness/project.py` 13, `harness/design.py` (`prompt`), `templates/opencode-v1.json`, `templates/opencode-v2.json` | El generador ya copia un perfil, guía el kit y protege archivos por rol. El permiso de una herramienta no demuestra que el entorno real esté bien configurado. | Cambiar roles y plantillas de trabajo, conservar permisos y exportación. El alta verifica instalación, stack, plataforma y herramientas reales. Ver `test_evolution_policy.py`, `test_credentials_v3.py` y `test_harness.py`. |

## Flujo operativo recomendado

ARCH identifica la tarea, verifica las decisiones vigentes y enlaza sólo los contratos afectados. En una vista nueva resuelve el diseño antes de enviar. En la base aprobada usa `python -m harness handoff --actor ARCH --emit ID`. Tras la comprobación estructural publica una única instrucción y confirma el relevo. Para trabajo nuevo y limpio, OC usa `python -m harness handoff --claim`, consulta las regiones relevantes y entrega el candidato completo una vez. Al recuperar cambios o una escritura dudosa, comprueba primero el estado real.

| Caso | Punto de partida en 3.2 | Trabajo inicial en 3.3 y evidencia mínima |
| --- | --- | --- |
| Texto o estilo | El literal tenía vía breve. Un estilo seguía la ruta general. | LOCAL. Objetivo y diferencia exacta o estilo visible. Ajuste y contraste si aplican. Sin fixture ni nueva prueba por defecto. |
| Otra instancia | Guía completa, localización de la pieza y comprobación imprecisa del resto. | REUSE. Texto e instancia en el archivo del consumidor. Comprobar una apertura, ubicación, nombre exacto y control vecino cuando proceda. |
| Control nuevo | DESIGN y pruebas de interacción potencialmente repetidas. | COMPONENT. Preferir el kit o una primitiva nativa. Una ubicación para comprobar mecánica, teclado y puntero. Un uso real representativo. |
| Vista o flujo | Especificación y pruebas funcionales amplias. | FLOW. Vista aprobada, ruta corta y respuestas necesarias. DOM accesible o render según el criterio. Una captura sólo resuelve una duda visual. |
| Dominio o seguridad | Reglas atribuidas al servidor, a veces sin contrato enlazado. | BACKEND acredita regla, rechazo y efecto. CRITICAL prioriza los riesgos y gates obligatorios de la fase. Nunca simular la autoridad en FRONTEND. |
| Contrato o integración | Huellas de acuerdos optativos y comprobación de dependencias. | Verificar la forma tipada en la pantalla. Ante cambio real de contrato reabrir consumidores afectados. INTEGRATION usa el adaptador verdadero y verifica recuperación y efecto. |
| Mantenimiento o transición | El generador ya diferenciaba el núcleo y los controles de proyecto. | Sin paquete de producto para mantener el núcleo. Revisar el diff y ejecutar sus regresiones. En consumidores sólo el cambio independiente autorizado puede usar CONTROL_ONLY. |

**Ejemplo de paquete mínimo.** ARCH delimita `app/settings.js`, componente `help`, modo PRESERVE, riesgo 1. En `visual_scenarios` indica «Ajustes, miembro de ejemplo, recordatorios activos. Abrir Ayuda de recordatorios». En `acceptance` pide texto completo y el interruptor intacto. En `out_of_scope` deja «Conservar administración y adaptador existentes». Adjunta los IDs, dependencias y referencias existentes. Un estado compuesto sólo necesita el borrador y la selección que permiten ver la siguiente pantalla. Si el valor depende de permisos, el adaptador devuelve un resultado preparado. La regla y la comprobación con el servicio real siguen pendientes en sus grupos.

CI verifica el SHA e intento del candidato. ARCH comprueba la diferencia y el render autorizado. OWNER recibe una indicación breve en su idioma, con la vista y el estado ya preparados. Por ejemplo, «Abre Ajustes con el perfil de ejemplo. Toca Ayuda de recordatorios. ¿Se lee el texto completo y queda activado el interruptor? ¿Aceptas esta vista?». La aceptación queda ligada a los escenarios de esa revisión. No se exige crear cuentas, gestionar tokens ni probar el servidor.

## Comparación sintética reproducible

Linux, Python 3.12.16 y Git 2.56.1. Una preparación y nueve repeticiones independientes por caso y versión. Cada muestra usa Git real en un directorio temporal y una primera reclamación con un solo comentario HH1. Las cuatro respuestas de API y dos consultas a ramas son dobles locales. El reloj sólo cubre `handoff.live` en proceso. No incluye arranque, carga de guías, modelo, red, implementación, CI real ni aceptación.

| Caso, base → candidato | Guías y roles sugeridos | Bytes de esas guías | Bytes JSON de work | Procesos Git | Mediana de reclamación en ms (mín.–máx.) |
| --- | ---: | ---: | ---: | ---: | --- |
| Texto | 2 → 2 | 3.386 → 3.081 | 410 → 644 | 14 → 13 | 72,92 (63,16–90,61) → 71,24 (57,06–82,39) |
| Ayuda nueva | 4 → 4 | 15.199 → 14.240 | 591 → 833 | 14 → 12 | 75,65 (64,53–88,76) → 61,32 (51,46–82,94) |
| Otra ayuda | 4 → 3 | 15.199 → 10.880 | 398 → 700 | 14 → 12 | 78,90 (65,34–92,47) → 70,01 (58,40–82,28) |

La muestra cuenta AGENTS, el agente principal y las guías del núcleo aplicables. Excluye archivos del proyecto y el resto del mensaje. El resumen ocupa más porque explicita límites y comprobación. Para reutilizar, la suma baja de 15.597 a 11.580 bytes (25,8 %). Las seis consultas remotas simuladas se mantienen en cada reclamación. El mismo comentario pasa de siete interpretaciones a una. Los rangos de tiempo se solapan. No se deduce una aceleración general ni ahorro de tokens.

En la ruta ideal de una base limpia ya sincronizada, las llamadas de coordinación previstas pasan de recuperar, reclamar, comprobar la diferencia y entregar a reclamar y entregar. El entregador ya comprueba la diferencia y la reclamación ya consulta la recuperación. Para texto se mantiene `literal-check` en ambas versiones. No se cuentan búsquedas, edición ni pasos internos como llamadas del modelo. Una interrupción sigue requiriendo recuperación. Se conserva un paquete, un candidato, el mismo plan obligatorio y la aceptación explícita por versión visual. El OK de activación sólo corresponde a una sesión interactiva ociosa con trabajo verificado.

En un ensayo aparte con JavaScript y nodos sintéticos en memoria se comprobó el comportamiento compartido en una sola ubicación y se usó el mismo control en Recordatorios y Resumen. La segunda incorporación añadió una línea de instancia con texto y cero pruebas nuevas de mecánica. Cambiar el texto sustituyó una línea. Se comprobó también un mensaje de éxito preparado. No hubo navegador funcional en ese ensayo, por lo que no acredita posicionamiento, accesibilidad real ni gestos físicos. La regresión portable `test_visual_focus.py` comprueba el alcance, el archivo cambiado, el contrato y el plan, sin incorporar una aplicación de ejemplo al generador.

Con reloj simulado, una CI pendiente e idéntica por 600 segundos da 41 observaciones en 3.2 y 9 en 3.3. El intervalo vuelve a 15 segundos si cambia la ejecución, el intento o el estado. Se conserva la consulta al vencer el plazo. Son rondas de observación. Cada ronda puede hacer varias peticiones.

### Repetir las mediciones desde la raíz del candidato

```sh
python -c "import sys; sys.path.insert(0,'tests/harness'); import benchmark_visual as b; b.main()"
```

Para la base, extraer `git archive 4761b89` en una carpeta temporal vacía. Desde la raíz del candidato, sustituir BASE por la ruta de esa extracción. El orden de búsqueda usa el núcleo y fixtures anteriores con el mismo medidor.

```sh
python -c "import sys; sys.path[:0]=['BASE','BASE/tests/harness','tests/harness']; import benchmark_visual as b; b.main()"
```

La telemetría sigue siendo opcional. `harness/audit.py` registra marcas monotónicas acumuladas. `harness/observations.py` agrega intervalos, reintentos, cantidades y cobertura de eventos aportados por el proveedor. Para un piloto contar lecturas, regiones, ediciones, pruebas, fallos y esperas por etapa con nombres de herramienta normalizados. Excluir argumentos, contenido, rutas privadas y credenciales. Separar datos ausentes de ceros y tiempos solapados. No se habilitó captura de sesiones.

## Adopción y límites

La versión menor corresponde al nuevo comportamiento optativo para instalaciones existentes. El cambio en el generador no actualiza copias ya creadas. Seguir [la adopción entre despachos](BOOTSTRAP.md#updating-an-existing-project). Preservar el estado, las pruebas y los recibos. Aplicar el cambio revisado una sola vez, comparar de nuevo y probar el perfil instalado. Revertir los cambios de adopción y del núcleo juntos en una rama, sin reescribir el historial.

En el generador se ejecutan `python -m harness validate`, `python -m harness candidate-check`, `python -m harness core-impact`, `git diff --check` y `python -m unittest discover -s tests/harness -v`. El workflow `.github/workflows/harness.yml` comprueba el candidato en Ubuntu y Windows con Python 3.11. El resultado válido es el del SHA de la solicitud de cambios. No se certifica OpenCode instalado, macOS, una aplicación consumidora ni su CI. Integración y publicación quedan pendientes de autorización.
