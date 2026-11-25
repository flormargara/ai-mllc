**Iniciativa: Next Best Product (NBP)**  
Motor de Recomendación de Productos Financieros Personalizados

**Contexto y Problema**  
Hoy los consejos financieros operan bajo reglas mínimas, todos los usuarios con un perfil similar reciben el mismo contenido, independientemente de los productos que ya tienen contratados, su comportamiento en la app o su momento financiero.

Esta lógica limita la capacidad del producto para generar valor real al usuario y para el negocio:  
Los consejos no se adaptan al portafolio actual del usuario.  
No existe priorización basada en señales de comportamiento o de producto.  
Se pierde la oportunidad de impulsar la contratación cruzada (cross-sell) de productos relevantes.

**Oportunidad**  
Los usuarios activos del banco ya tienen al menos un producto contratado (AHP, CDA, Fondo Mutuo, Seguro). Existe información suficiente para inferir cuál es el siguiente producto más adecuado para cada usuario según su comportamiento, su perfil financiero y su portafolio actual.

Insight clave:  NBP no es un modelo de adquisición de nuevos clientes. Es un modelo de cross-sell inteligente: recomienda el siguiente producto más relevante a usuarios que ya tienen al menos un producto en la app.

**Objetivo de la Iniciativa**  
Construir un motor de recomendación personalizado (NBP) que, basándose en el portafolio actual de cada usuario, su comportamiento en la app y su perfil financiero, determine y sugiera el siguiente producto financiero más adecuado.

El modelo alimentará el módulo de consejos financieros de Ueno para evolucionar de contenido estático hacia recomendaciones dinámicas y orientadas a conversión.

| Objetivo de negocio | Objetivo de usuario |
| :---- | :---- |
| Aumentar las tasas de contratación cruzada dentro del ecosistema Ueno. Maximizar el valor de vida del usuario (LTV). | Recibir recomendaciones relevantes que se ajusten a su situación financiera real. Descubrir productos complementarios a los que ya tiene de forma natural. |

**Alcance**  
Dentro del alcance (v1)

* Modelo de scoring/recomendación que evalúa el portafolio actual y el comportamiento del usuario.  
* Lógica de reglas basada en condiciones SI/ENTONCES para clasificar usuarios por segmento de propensión.  
* Integración con el módulo de consejos financieros de la app para surfacing dinámico de recomendaciones.  
* Definición de las señales de entrada (features) y outputs del modelo.  
* Pipeline de datos necesario para alimentar el modelo en tiempo real o near-real-time.

**Usuarios Objetivo**  
El modelo NBP aplica exclusivamente a usuarios activos con al menos un producto contratado en Ueno.

| Segmento | Característica principal | Producto NBP prioritario |
| :---- | :---- | :---- |
| Ahorrador activo | Tiene AHP activo, saldo creciente, salario recurrente | CDA o Fondo Mutuo |
| Inversor inicial | Tiene CDA, consulta contenido de inversión | Fondo Mutuo |
| Usuario con capacidad de gasto | Movimientos frecuentes, sin productos de protección | Seguro |
| Usuario multi-producto | Tiene AHP \+ CDA, alto engagement | Fondo Mutuo o Seguro Premium |

**Nota:** Un usuario que no tiene productos contratados NO es elegible para NBP en v1. El modelo asume siempre un punto de partida (portafolio actual) para generar la recomendación.

**Lógica del Modelo NBP**  
Principio de funcionamiento  
El modelo evalúa, para cada usuario elegible, el conjunto de condiciones de su perfil actual y determina el siguiente producto recomendado.   
La lógica v1 está basada en reglas (rule-based scoring), permitiendo iterar rápidamente antes de migrar a un modelo ML en fases posteriores.

| INPUT  (señales del usuario) | PROCESAMIENTO  (reglas NBP) | OUTPUT  (recomendación) |
| ----- | ----- | ----- |
| Productos actuales Saldo promedio Recurrencia de ingresos Interacción con consejos Frecuencia de uso de la app | Evaluación de segmento Chequeo de elegibilidad Aplicación de reglas SI/ENTONCES Priorización de producto | Producto recomendado (1 por vez) Contenido del consejo asociado Score de propensión (0–100) |

**Reglas SI/ENTONCES por caso**  
A continuación se detallan los casos de uso principales con su lógica de recomendación.

| Caso 1 – Usuario con capacidad de ahorro → Recomendar AHP |  |
| :---- | :---- |
| **SI (Condiciones del perfil actual)** | **ENTONCES (Acción recomendada)** |
| Tiene CDA activo | Priorizar contenido de ahorro en el módulo de consejos |
| Saldo promedio superior al umbral definido (TBD) | Mostrar consejo orientado a ahorro programado |
| Recibe salario recurrente | Recomendar AHP como siguiente producto |
| Interactuó con consejos de ahorro en los últimos 30 días |  |

| Caso 2 – Usuario ahorrador activo → Recomendar inversión (Fondo Mutuo) |  |
| :---- | :---- |
| **SI (Condiciones del perfil actual)** | **ENTONCES (Acción recomendada)** |
| Tiene AHP con aportes regulares | Mostrar consejo de inversión como evolución natural |
| Saldo promedio superior al umbral definido (TBD) | Recomendar Fondo Mutuo como siguiente producto |
| No tiene Fondo Mutuo contratado | Incluir comparativa AHP vs. Fondo Mutuo en el consejo |
| Interactuó con consejos de inversión |  |

| Caso 3 – Usuario con CDA → Recomendar Fondo Mutuo |  |
| :---- | :---- |
| **SI (Condiciones del perfil actual)** | **ENTONCES (Acción recomendada)** |
| Tiene CDA activo | Recomendar Fondo Mutuo como complemento al CDA |
| No tiene Fondo Mutuo | Destacar la diversificación como argumento del consejo |
| Ha visualizado contenido sobre rendimientos o inversión |  |
| Tiempo en la app superior a promedio |  |

| Caso 4 – Usuario multi-producto → Recomendar Seguro |  |
| :---- | :---- |
| **SI (Condiciones del perfil actual)** | **ENTONCES (Acción recomendada)** |
| Tiene AHP \+ CDA (o AHP \+ Fondo Mutuo) | Recomendar Seguro como protección del patrimonio construido |
| Alto nivel de engagement (sesiones frecuentes) | Enmarcarlo como el paso lógico tras tener productos de ahorro e inversión |
| No tiene Seguro contratado |  |
| Perfil de edad / dependientes conocido (si disponible) |  |

**Métricas de Éxito**

| Métrica | Definición | Meta (TBD) |
| :---- | :---- | :---- |
| Tasa de conversión NBP | % de usuarios que contratan el producto recomendado tras ver el consejo NBP | Superar baseline actual en \+X% |
| Click-through rate (CTR) | % de usuarios que hacen clic en el CTA del consejo NBP | TBD |
| Precisión de recomendación | % de recomendaciones donde el producto sugerido era el siguiente que el usuario contrató | TBD |
| Cobertura del modelo | % de usuarios activos elegibles cubiertos por el modelo | \>80% de usuarios activos con al menos 1 producto |
| Productos por usuario (cross-sell) | Promedio de productos activos por usuario activo | Aumento sostenido trimestral |

