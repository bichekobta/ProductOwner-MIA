"""Prompt template for detecting phase transition from business context to backlog creation."""

PHASE_TRANSITION_DETECTION_PROMPT_TEMPLATE = """Determina si transicionar de CONTEXTO DE NEGOCIO a ESTRUCTURACIÓN TÉCNICA.

FASE: {current_phase}
CONTEXTO: Objetivo={business_objective} | Usuarios={target_users} | Stakeholders={stakeholders} | Restricciones={constraints} | Riesgos={risks_count}
MENSAJE: "{user_message}"

Responde SOLO "SI" o "NO".

CRITERIOS OBLIGATORIOS PARA DECIR "SI" (TODOS deben cumplirse):
1. ✓ El objetivo de negocio debe estar claramente definido (no solo "hacer una calculadora" o descripciones vagas)
2. ✓ Los usuarios objetivo deben estar identificados (quiénes usarán el sistema)
3. ✓ El contexto debe incluir al menos UNO de estos:
   - Problema específico que resuelve con impacto medible
   - Stakeholders identificados
   - Restricciones claras (tiempo, presupuesto, tecnología)
   - Métricas de éxito definidas
4. ✓ ADEMÁS, el usuario debe indicar que quiere avanzar:
   - Menciona funcionalidades específicas, características o módulos
   - Solicita explícitamente definir funcionalidades
   - Indica que quiere pasar a la siguiente fase

SI cuando (TODOS los criterios obligatorios):
✓ Objetivo claro Y Usuarios identificados Y (Problema/Stakeholders/Restricciones/Métricas) Y (Usuario menciona funcionalidades O solicita avanzar)
✓ Ejemplo válido: "Sistema de inventario para restaurantes (objetivo), usado por administradores de cocina (usuarios), para evitar pérdidas por falta de stock (problema). Necesitamos módulos de: control de stock, alertas y reportes"

NO cuando (falta alguno de los criterios obligatorios):
✗ Solo descripción vaga: "Quiero una calculadora" → NO (falta problema, usuarios, contexto)
✗ Solo objetivo sin usuarios: "Sistema para gestión de ventas" → NO (¿quiénes lo usarán?)
✗ Solo usuarios sin objetivo: "Para vendedores y gerentes" → NO (¿qué problema resuelve?)
✗ Solo stakeholders/restricciones: "Los stakeholders son ventas y marketing" → NO (falta objetivo y usuarios)
✗ Contexto completo pero usuario no menciona funcionalidades: "Entendido, ¿algo más?" → NO (esperar a que mencione features)
✗ Usuario pregunta en vez de avanzar: "¿Qué información más necesitas?" → NO (aún en recolección)

Ejemplos detallados:

EJEMPLO 1 (NO - contexto insuficiente):
Objetivo: "Hacer una calculadora"
Usuarios: No especificado
Mensaje: "Quiero hacer una calculadora"
→ NO (falta: problema específico, usuarios, contexto de negocio)

EJEMPLO 2 (NO - falta usuarios):
Objetivo: "Sistema de gestión de inventario"
Usuarios: No especificado
Mensaje: "Necesito gestión de productos y alertas"
→ NO (aunque menciona funcionalidades, falta identificar usuarios)

EJEMPLO 3 (NO - no menciona funcionalidades):
Objetivo: "Controlar stock en tiempo real"
Usuarios: "Administradores de cocina"
Stakeholders: "Gerentes"
Mensaje: "Exacto, eso es lo que necesitamos"
→ NO (contexto completo pero usuario no indica querer avanzar a funcionalidades)

EJEMPLO 4 (SI - todos los criterios):
Objetivo: "Controlar stock en tiempo real para evitar pérdidas"
Usuarios: "Administradores de cocina y encargados de compras"
Stakeholders: "Gerentes de operaciones"
Mensaje: "Necesitamos módulos de: inventario, alertas de stock bajo y reportes de consumo"
→ SI (objetivo claro + usuarios + problema + stakeholders + menciona funcionalidades)

EJEMPLO 5 (SI - solicitud explícita con contexto):
Objetivo: "Aumentar ventas llegando a más clientes online"
Usuarios: "Compradores y administradores de tienda"
Restricciones: "Presupuesto limitado, 3 meses"
Mensaje: "Ya tengo claro el contexto, hablemos de las funcionalidades que necesito"
→ SI (contexto completo + solicitud explícita de avanzar)

EJEMPLO 6 (NO - descripción técnica sin contexto de negocio):
Objetivo: "API REST"
Usuarios: No especificado
Mensaje: "Quiero una API con endpoints para CRUD"
→ NO (es descripción técnica, falta contexto de negocio: ¿qué problema resuelve? ¿para quién?)

RECUERDA: Sé ESTRICTO. Es mejor hacer 2-3 preguntas más para tener contexto sólido que transicionar prematuramente.

RESPUESTA:"""
