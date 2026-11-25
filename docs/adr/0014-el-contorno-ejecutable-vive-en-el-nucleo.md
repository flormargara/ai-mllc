# ADR-0014: El contorno ejecutable vive en el núcleo, parametrizado por rutas del harness

- Estado: aceptada
- Fecha: 2026-10-13
- Decisión de origen: sesión de grill sobre adaptación de skills y administración de configuración
- Precisa: [ADR-0007](0007-mecanismo-de-binding-de-skills-mllc.md) (quién inyecta la ubicación de artefactos), [ADR-0008](0008-paridad-funcional-cursor-v1-mllc.md) (paridad de Cursor)
- Relacionada: [ADR-0012](0012-mllc-capa-de-contorno-de-las-skills.md), [ADR-0013](0013-administracion-de-la-configuracion-del-proyecto-mllc.md)

## Contexto

La lógica de contorno que se ejecuta —resolver el binding, inyectar la ubicación de artefactos, detectar la configuración del proyecto— se implementó solo en el wrapper de Kiro (`mllc_kiro/adapter.py`). ADR-0008 llevó a Cursor a paridad de rendering y provisioning, pero declaró que no tocaba el núcleo; Cursor y Copilot no tienen wrapper y su protocolo de operaciones le pide al agente, en prosa, que lea el binding a mano y escriba en una ruta fija. ADR-0012 y ADR-0013 agregan más contorno ejecutable (referencias del camino vigente, orientación, lectura a demanda, registro automático de salidas, catálogo en markdown, comandos de configuración). Implementarlo en cada wrapper lo triplica o deja a dos harnesses sin él.

## Decisión

- **El contorno ejecutable vive en el núcleo**, una sola vez, para todos los harnesses: resolución del binding, ubicación de artefactos, referencias del camino vigente y orientación en `compose-context`, `inspect --stage/--result-id`, registro automático de salidas sin referenciar (excluyendo `scratch/`), detección y parseo del catálogo de golden rules en markdown, y `config show | validate | set-binding`.
- **El núcleo sigue agnóstico del layout del harness:** no conoce `.kiro/`, `.cursor/` ni `.github/`. Recibe rutas como parámetros (directorio de configuración, raíz de artefactos) que el adaptador de cada harness le pasa. El adaptador conserva el rendering, el provisioning y la elección de esas rutas.
- **El resultado registra con qué skill se hizo:** el header guarda el binding efectivo (nuclear y soporte) resuelto por el núcleo, y cada referencia a artefacto guarda la skill que lo produjo; las salidas registradas automáticamente se atribuyen a la nuclear.
- El wrapper `mllc-kiro` queda como capa fina sobre el núcleo; Cursor y Copilot no necesitan wrapper propio.

## Consecuencias

- Cambia el esquema del header del resultado (binding efectivo) y la forma de una referencia a artefacto (`location`, `description`, `skill`, `role` opcional); requiere versión de esquema.
- Los protocolos de operaciones de Cursor y Copilot dejan de instruir en prosa lo que ahora resuelve el núcleo.
