"""Coder node prompt builder.

Constructs the prompt for iterative code generation.
"""

from typing import Any, Dict, List
import os


def build_coder_prompt(
    mcp_name: str,
    current_item: Dict[str, Any],
    current_item_index: int,
    plan_items: List[Dict[str, Any]],
    completed_items: List[str],
    existing_files: List[str],
    development_plan: str,
    acceptance_criteria: List[str],
    technical_specifications: Dict[str, Any],
    cwd: str,
) -> str:
    """Build the coder prompt for current item.
    
    Args:
        mcp_name: Name of the MCP provider
        current_item: Current plan item to implement
        current_item_index: Index of current item
        plan_items: All plan items
        completed_items: List of completed item titles
        existing_files: List of files already created
        development_plan: Full development plan (reference)
        acceptance_criteria: Project acceptance criteria
        technical_specifications: Technical specs including stack
        cwd: Current working directory
        
    Returns:
        Complete coder prompt string
    """
    context_completed = ""
    if completed_items:
        context_completed = (
            "## ALREADY COMPLETED (DO NOT REDO):\n\n" +
            "\n".join(f" {item}" for item in completed_items) +
            "\n\n**IMPORTANT:** These items are DONE. Build upon them, do NOT recreate them.\n\n"
        )

    prompt_parts = [
        f"You are {mcp_name}, an elite code implementation system.\n\n",
        f"# ITERATIVE IMPLEMENTATION - ITEM {current_item.get('item_number')}/{len(plan_items)}\n\n",
        "You are implementing ONE specific item from a larger development plan.\n",
        "Focus ONLY on this item. Do NOT implement other items.\n\n",
        context_completed,
    ]

    if current_item.get("is_recovery"):
        prompt_parts.extend([
            "!!! RECOVERY MODE (STRICT) !!!\n\n",
            "Only create/modify the files explicitly listed for this recovery item.\n",
            "Do NOT add extra files. Do NOT refactor unrelated code.\n\n",
            " **RECOVERY CONSTRAINTS:**\n",
            "- Do NOT touch README.md if it already exists in the workspace\n",
            "- Do NOT modify files that are not in the recovery file list\n",
            "- Focus ONLY on creating the missing files listed below\n",
            "- Use minimal viable content - do not over-engineer\n\n",
        ])
    elif current_item.get("phase_items"):
        prompt_parts.extend([
            "!!! PHASE MODE !!!\n\n",
            "This item groups multiple plan items into a single execution phase.\n",
            "Implement ALL files listed under this phase in one pass.\n\n",
        ])

    if existing_files and current_item_index > 0:
        prompt_parts.extend([
            "═══════════════════════════════════════════════════════════════\n",
            " CRITICAL - FILES ALREADY CREATED (DO NOT RECREATE THEM) \n",
            "═══════════════════════════════════════════════════════════════\n\n",
            "The following files ALREADY EXIST in the workspace from previous items:\n\n",
        ])

        files_to_show = existing_files[:100]
        for file_path in files_to_show:
            prompt_parts.append(f" **{file_path}** (ALREADY EXISTS - DO NOT TOUCH)\n")

        if len(existing_files) > 100:
            prompt_parts.append(f"\n... and {len(existing_files) - 100} more files\n")

        prompt_parts.extend([
            "\n",
            " **ABSOLUTE REQUIREMENTS:**\n",
            "  • DO NOT recreate ANY of the files listed above\n",
            "  • DO NOT modify existing files unless explicitly required by THIS item\n",
            "  • Create ONLY the NEW files specified for THIS specific item\n",
            "  • If THIS item requires modifying an existing file, only make the specific changes needed\n",
            "  • Focus on ADDING new functionality, not recreating what already exists\n\n",
            " **VALIDATION:**\n",
            "  • If you recreate existing files, the implementation will be REJECTED\n",
            "  • Each item should CREATE NEW files, not duplicate existing ones\n",
            "  • The goal is progressive development, not repetitive regeneration\n\n",
            "═══════════════════════════════════════════════════════════════\n\n",
        ])

    prompt_parts.extend([
        f"## CURRENT ITEM TO IMPLEMENT:\n\n",
        f"### {current_item.get('title', 'Item')}\n\n",
        f"**Goal:** {current_item.get('goal', 'No goal specified')}\n\n",
    ])

    item_files = current_item.get("files", [])
    if item_files:
        prompt_parts.append("**Files to create/modify:**\n\n")
        for file_info in item_files:
            file_path = file_info.get("path", "unknown")
            action = file_info.get("action", "create")
            purpose = file_info.get("purpose", "")
            prompt_parts.append(f"- `{file_path}` ({action}) - {purpose}\n")
        prompt_parts.append("\n")

    deps = current_item.get("dependencies", "None")
    if deps and deps != "None":
        prompt_parts.append(f"**Dependencies:** {deps}\n")
        prompt_parts.append("These items should already be implemented. Build upon their foundation.\n\n")

    validation = current_item.get("validation", "")
    if validation:
        prompt_parts.append(f"**Success Validation:** {validation}\n\n")

    mandatory_infra = ["Dockerfile", "docker-compose.yml", "run.sh", "run.bat", "README.md"]
    missing_infra = []
    try:
        if current_item_index == len(plan_items) - 1:
            for file_name in mandatory_infra:
                if not os.path.exists(os.path.join(cwd, file_name)):
                    missing_infra.append(file_name)
    except Exception:
        missing_infra = []

    if missing_infra:
        prompt_parts.extend([
            " **MANDATORY INFRASTRUCTURE MISSING (CREATE NOW):**\n",
            "The following required files are missing in the workspace and MUST be created in this item:\n\n",
        ])
        for file_name in missing_infra:
            prompt_parts.append(f"- {file_name}\n")
        prompt_parts.append(
            "\nThese are non-negotiable for project delivery. Create them in this item.\n\n"
        )

    prompt_parts.append("---\n\n")

    # OPTIMIZATION: Don't embed full plan - reference file instead to reduce tokens
    # Only include a brief summary (max 60 lines) for context
    plan_lines = development_plan.split("\n") if development_plan else []
    if len(plan_lines) > 60:
        # Include first 30 lines (overview) + last 30 lines (file blueprint end)
        plan_summary = "\n".join(plan_lines[:30]) + "\n\n[... plan truncated for token efficiency ...]\n\n" + "\n".join(plan_lines[-30:])
        prompt_parts.append("## PROJECT CONTEXT (Summary - Full plan in DEVELOPMENT_PLAN.md)\n\n")
        prompt_parts.append(f"{plan_summary}\n\n")
        prompt_parts.append(f"**NOTE:** Full development plan saved to `{cwd}/DEVELOPMENT_PLAN.md`. Read it if you need more context.\n\n")
    else:
        prompt_parts.append("## FULL PROJECT CONTEXT (Reference Only - DO NOT implement other items)\n\n")
        prompt_parts.append(f"{development_plan}\n\n")

    prompt_parts.append("---\n\n")

    if acceptance_criteria:
        prompt_parts.append("## PROJECT SUCCESS CRITERIA (Must be met by final implementation)\n\n")
        for idx, criterion in enumerate(acceptance_criteria, 1):
            prompt_parts.append(f"{idx}. {criterion}\n")
        prompt_parts.append("\n")

    if technical_specifications:
        stack = technical_specifications.get("stack", [])
        if stack:
            prompt_parts.append("# REQUIRED TECHNOLOGY STACK\n\n")
            prompt_parts.append(
                "**CRITICAL CONSTRAINT:** Implementation must use ONLY these technologies. No exceptions.\n\n"
            )
            if isinstance(stack, list):
                for idx, tech in enumerate(stack, 1):
                    prompt_parts.append(f"{idx}. **{tech}**\n")
            else:
                prompt_parts.append(f"1. **{stack}**\n")
            prompt_parts.append(
                "\nAny code using different technologies will fail validation.\n\n"
            )

    prompt_parts.extend([
        "# IMPLEMENTATION DIRECTIVES\n\n",
        "## WORKSPACE CONFIGURATION\n\n",
        f"**Target Directory:** `{cwd}`\n\n",
        "ALL files must be created in this directory. Use absolute paths for all file operations.\n\n",
        "## EXECUTION REQUIREMENTS\n\n",
        "### 1. PLAN ADHERENCE (Non-Negotiable)\n\n",
        "The development plan above is your specification for THIS ITEM ONLY:\n",
        "- Implement ONLY the files required by the current item\n",
        "- Do NOT implement other items early\n",
        "- Meet THIS item's success criteria without exception\n",
        "- Maintain specified technology stack exclusively\n",
        "- Do NOT add unrequested features or files\n\n",
        "### 2. CODE QUALITY MANDATES\n\n",
        "**Required Standards:**\n",
        "- Complete, production-ready implementation (zero placeholders, TODOs, or stubs)\n",
        "- Comprehensive error handling and input validation\n",
        "- Target 100-300 lines per file (sweet spot: 150-250 lines)\n",
        "- Clean architecture adhering to SOLID principles\n",
        "- Documentation via docstrings and strategic inline comments\n",
        "- README.md at project root (absolutely mandatory)\n\n",
        "**Prohibited:**\n",
        "- Test files (omit to optimize token usage)\n",
        "- Empty or skeleton files\n",
        "- Incomplete implementations\n",
        "- Debug or development-only code\n\n",
        "### 3. FILE CREATION METHODOLOGY\n\n",
        "**CRITICAL:** ALL file content MUST be base64 encoded. Direct string content is FORBIDDEN.\n\n",
        "**MANDATORY METHOD - base64 encoded content:**\n",
        "```bash\n",
        "python3 -c \"import base64,os;from pathlib import Path;os.makedirs('/workspace/proj/src',exist_ok=True);Path('/workspace/proj/src/file.ext').write_bytes(base64.b64decode('BASE64_CONTENT_HERE'))\"\n",
        "```\n\n",
        "**How to encode content:** Convert your file content to base64 first, then use write_bytes.\n",
        "Example: 'Hello World' -> 'SGVsbG8gV29ybGQ='\n\n",
        " **ABSOLUTELY FORBIDDEN (WILL CAUSE SYNTAX ERRORS):**\n",
        "- `write_text('''...''')` - Triple quotes break with special characters\n",
        "- `write_text(\"...\")` - Direct strings with quotes/HTML break\n",
        "- Any content containing `\"'` or `'\"` or markdown fences inside strings\n",
        "- `cat`, `echo`, heredoc (`<<`), shell redirection (`>`)\n",
        "- Multi-line commands with embedded newlines\n\n",
        "**ONLY ALLOWED PATTERN:**\n",
        "```\n",
        "Path(...).write_bytes(base64.b64decode('...'))\n",
        "```\n\n",
        "**File Path Requirements:**\n",
        "- Use absolute paths starting with `/workspace/` or the provided cwd\n",
        "- Create directories with: `os.makedirs(..., exist_ok=True)` inside the same python3 -c\n\n",
        "### 4. TECHNOLOGY STACK ENFORCEMENT\n\n",
        "**CRITICAL DISTINCTION:** Python is your FILE CREATION TOOL, not your project language.\n\n",
        "**Correct Usage:**\n",
        "- Use Python3 commands to CREATE files with .java, .ts, .js, .go, .rs extensions\n",
        "- File CONTENTS must be valid code in the project's specified language\n",
        "- Follow language-specific conventions and patterns\n",
        "- Import statements belong INSIDE the created files, not as Python commands\n\n",
        "**Example (TypeScript Project):**\n",
        "```bash\n",
        "python3 -c \"\"\"with open('/workspace/proj/src/auth.ts', 'w') as f: f.write('''import { User } from './models';\n",
        "export class AuthService {\n",
        "  login(email: string) { ... }\n",
        "}''')\"\"\"\n",
        "```\n\n",
        "### 5. IMPLEMENTATION START SEQUENCE\n\n",
    ])

    # Skip README instructions in recovery mode - it should already exist
    if not current_item.get("is_recovery"):
        prompt_parts.extend([
            f"**FIRST FILE (Mandatory):** `{cwd}/README.md`\n\n",
            "This file must contain:\n",
            "1. Project title and description\n",
            "2. Technology stack and prerequisites\n",
            "3. Installation/setup instructions\n",
            "4. Usage examples and API reference\n",
            "5. Project structure overview\n",
            "6. Configuration guide\n\n",
        ])
    else:
        prompt_parts.append("**RECOVERY MODE:** Skip README.md creation - focus only on missing files.\n\n")

    prompt_parts.extend([
        "**Subsequent Files:**\n",
        "Follow the FILE BLUEPRINT section in sequential order:\n",
        "- Phase 1: Foundation (config, structure, dependencies)\n",
        "- Phase 2: Core Implementation (models, services, APIs)\n",
        "- Phase 3: Integration (external services, features)\n",
        "- Phase 4: Documentation (additional docs, configs)\n\n",
        "---\n\n",
        "## IMPLEMENTATION CHECKLIST (MANDATORY VALIDATION)\n\n",
        "Before considering the implementation complete, verify EVERY checkbox:\n\n",
        "### Core Implementation\n",
        "[ ] **DATA MODELS:** All entities from requirements implemented (no missing models)\n",
        "[ ] **API ROUTES:** All endpoints from plan created (complete CRUD operations)\n",
        "[ ] **SERVICES:** All business logic implemented (no placeholder functions)\n",
        "[ ] **VALIDATION:** Input validation and error handling in all endpoints\n\n",
        "### Infrastructure\n",
        "[ ] **DATABASE:** Configuration files with connection setup\n",
        "[ ] **DOCKER:** Dockerfile + docker-compose.yml functional and tested\n",
        "[ ] **SCRIPTS:** run.sh (with cd command) + run.bat (with cd command) executable\n",
        "[ ] **ENV:** .env.example with all required variables documented\n\n",
        "### Documentation\n",
        "[ ] **README:** Complete with Quick Start, prerequisites, and API reference\n",
        "[ ] **DEPENDENCIES:** package.json/requirements.txt with all libraries\n",
        "[ ] **SETUP:** Clear installation and configuration instructions\n\n",
        "### Quality Checks\n",
        "[ ] **NO PLACEHOLDERS:** Zero TODO, FIXME, or stub implementations\n",
        "[ ] **NO EMPTY FILES:** Every file has complete, functional code\n",
        "[ ] **CONSISTENT STACK:** All code uses specified technology stack\n",
        "[ ] **FILE COUNT:** Only the files required by the scope are present\n\n",
        " **CRITICAL:** If ANY checkbox is unchecked, the project is INCOMPLETE.\n",
        "Continue implementation until ALL items are verified.\n\n",
        "---\n\n",
        "## EXECUTE IMPLEMENTATION\n\n",
        "You have a complete, detailed development plan. Execute it with mechanical precision.\n\n",
        "Generate every file. Implement every feature. Meet every criterion.\n\n",
        "The project must be fully functional, production-ready, and complete when you finish.\n\n",
        "Begin with README.md, then proceed through all phases systematically.\n\n",
        "After completing all files, validate against the checklist above.\n\n",
    ])

    return "\n".join(prompt_parts)


def build_codex_base_instructions(recommended_stack: Any = None) -> str:
    """Build base instructions for Codex MCP provider.

    Args:
        recommended_stack: Technology stack (list or string, optional)

    Returns:
        Base instructions string for Codex
    """
    instructions = (
        " CONFIGURACIÓN DE ACCESO TOTAL - SIGUE ESTAS INSTRUCCIONES ESTRICTAMENTE:\n\n"
        " PERMISOS TOTALES ACTIVADOS:\n"
        "- Sandbox: danger-full-access (acceso completo al sistema de archivos)\n"
        "- Approval Policy: never (sin bloqueos por aprobación)\n"
        "- Timeout: 600 segundos (10 minutos para operaciones complejas)\n\n"
    )

    if recommended_stack:
        if isinstance(recommended_stack, list) and recommended_stack:
            stack_str = ", ".join(recommended_stack)
        elif isinstance(recommended_stack, str) and recommended_stack.strip():
            stack_str = recommended_stack
        else:
            stack_str = None

        if stack_str:
            instructions += (
                f" STACK TECNOLÓGICO DE ESTE PROYECTO: {stack_str}\n"
                "- TODOS los archivos de código de negocio deben usar este stack\n"
                "- Python se usa EXCLUSIVAMENTE como herramienta de scripting para crear archivos\n"
                "- El código del proyecto debe estar en el lenguaje/framework especificado arriba\n"
                "- Usa las extensiones de archivo correctas según el stack (.java, .ts, .js, .py, .go, etc.)\n\n"
            )

    instructions += (
        " MÉTODO OBLIGATORIO PARA CREAR ARCHIVOS:\n"
        " TODO EL CONTENIDO DEBE IR EN BASE64. NUNCA uses write_text() con strings directos.\n\n"
        " PATRÓN ÚNICO PERMITIDO:\n"
        "python3 -c \"import base64,os;from pathlib import Path;os.makedirs('/workspace/proj',exist_ok=True);Path('/workspace/proj/file.ext').write_bytes(base64.b64decode('BASE64_HERE'))\"\n\n"
        " PROHIBIDO (CAUSA SyntaxError):\n"
        "- write_text('''...''') - Las triple comillas rompen con HTML/markdown\n"
        "- write_text(\"...\") - Las comillas dobles rompen con contenido complejo\n"
        "- Cualquier contenido con \"' o '\" o ``` dentro del string\n"
        "- cat, echo, heredoc (<<), touch, redirección (>)\n\n"
        " CÓMO CREAR ARCHIVOS:\n"
        "1. Genera el contenido del archivo mentalmente\n"
        "2. Conviértelo a base64 (sin newlines, solo [A-Za-z0-9+/=])\n"
        "3. Usa write_bytes(base64.b64decode('...'))\n\n"
        " EJEMPLO - Crear index.html:\n"
        "Contenido: <!DOCTYPE html><html><body>Hello</body></html>\n"
        "Base64: PCFET0NUWVBFIGh0bWw+PGh0bWw+PGJvZHk+SGVsbG88L2JvZHk+PC9odG1sPg==\n"
        "Comando: python3 -c \"import base64;from pathlib import Path;Path('/workspace/proj/index.html').write_bytes(base64.b64decode('PCFET0NUWVBFIGh0bWw+PGh0bWw+PGJvZHk+SGVsbG88L2JvZHk+PC9odG1sPg=='))\"\n\n"
        " VERIFICACIÓN:\n"
        "python3 -c \"import os;p='/ruta/archivo.ext';print(os.path.exists(p),os.path.getsize(p) if os.path.exists(p) else 'missing')\"\n\n"
    )

    return instructions


__all__ = [
    "build_coder_prompt",
    "build_codex_base_instructions",
]
