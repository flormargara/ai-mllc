# ADR-0013: Administración de la configuración del proyecto — asistida por el agente, catálogo de golden rules en markdown

- Estado: aceptada
- Fecha: 2026-10-13
- Decisión de origen: sesión de grill sobre adaptación de skills y administración de configuración

## Contexto

La configuración del proyecto (binding de skills, catálogo de golden rules, constitución local) hoy se edita a mano en archivos sembrados una vez. El catálogo de golden rules es un JSON sin ubicación por defecto, que se pasa con `--catalog-path` en cada llamada, cuyo `description` el núcleo ignora: el enunciado de una regla no llega al agente. Una golden rule no es un booleano de configuración sino prosa que se piensa escribiéndola, y escribir prosa larga dentro de strings JSON es justamente lo que vuelve el catálogo inmanejable. Se evaluaron un wizard bash, la UI, un CLI determinista y un token conversacional.

## Decisión

- **La UI queda de solo lectura.** Editar configuración desde el panel rompe su invariante ("nunca registra, decide ni cambia vigencia") y lo saca de su objetivo.
- **No hay wizard.** Un wizard por harness saca al Data Scientist del chat y no ayuda en la parte que requiere juicio.
- **Un token conversacional `/mllc-config` sobre un CLI determinista.** El CLI ofrece `config show`, `config validate` (incluida la existencia de las skills bindeadas) y escrituras estructuradas como `config set-binding`. La prosa —catálogo de golden rules y constitución local— la redacta el agente con el Data Scientist, muestra el diff, la edita directamente tras la confirmación y corre `config validate`.
- **La configuración no va al journal.** Es dato del proyecto, no estado canónico; las evaluaciones ya fijan la versión de la regla, así que el historial no se corrompe.
- **El catálogo de golden rules es un único markdown** en la ubicación de configuración del harness, sembrado una vez y detectado automáticamente como el binding. Una sección por regla: encabezado `## <id> (v<version>)`, una lista de metadatos `clave: valor` (fuerza, etapa, mecanismo, estado) parseable sin dependencias, y el enunciado en prosa debajo, que viaja en el contexto. Se descartó un archivo por regla (difícil de manejar en volumen) y el JSON (prosa ilegible).
- **Versionado:** cambiar el sentido de una regla sube la versión; corregir su redacción no. Una versión vieja puede borrarse, porque el journal ya guardó la fuerza con la que se evaluó.
- **Catálogo de referencia en `draft`.** MLLC siembra un set chico (3–5 reglas) de prácticas transversales que ninguna skill posee, una por mecanismo, repartidas entre etapas: sirve de ejemplo de formato y de prueba de punta a punta, sin bloquear nada.

## Consecuencias

- El núcleo pasa a parsear el catálogo en markdown y a transportar el enunciado de cada regla en el contexto ingenierizado.
- `--catalog-path` deja de ser obligatorio: el catálogo se detecta como el binding.
