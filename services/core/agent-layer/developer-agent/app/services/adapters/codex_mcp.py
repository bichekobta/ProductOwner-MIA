from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

CODEX_BIN = os.getenv("CODEX_BIN", "/usr/local/bin/codex")
CODEX_EXEC_TIMEOUT = int(os.getenv("CODEX_EXEC_TIMEOUT", "300"))


@dataclass
class CodexSession:
    conversation_id: Optional[str]


class CodexMCPClient:
    """Minimal MCP stdio client wrapper to invoke Codex tools in the same container.

    This is a thin abstraction; in production, use an MCP SDK client. Here we shell
    the Codex CLI directly using asyncio subprocess.
    """

    def __init__(self, workspace_dir: str = "/workspace") -> None:
        self.workspace_dir = workspace_dir
        self.last_result: Optional[Dict[str, Any]] = None

    def _build_command(
        self,
        cwd: str,
        approval_policy: str,
        sandbox: str,
        model: Optional[str],
    ) -> List[str]:
        cmd = [
            CODEX_BIN,
            "exec",
            "--skip-git-repo-check",
            "--json",
            "-C",
            cwd,
        ]
        if sandbox:
            cmd.extend(["-s", sandbox])
        if approval_policy:
            cmd.extend(["-c", f'ask_for_approval="{approval_policy}"'])
        if model:
            cmd.extend(["-m", model])
        cmd.append("-")
        return cmd

    async def _run_exec(
        self,
        prompt: str,
        approval_policy: str,
        sandbox: str,
        model: Optional[str],
        base_instructions: Optional[str],
    ) -> Dict[str, Any]:
        if not os.path.exists(CODEX_BIN):
            return {
                "success": False,
                "errors": [f"Codex binary not found at {CODEX_BIN}"],
            }
        final_prompt = prompt
        if base_instructions:
            final_prompt = f"{base_instructions}\n\n{prompt}"

        cmd = self._build_command(self.workspace_dir, approval_policy, sandbox, model)
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdout_lines: List[str] = []
        stderr_lines: List[str] = []

        async def _read_stream(stream, sink: List[str]) -> None:
            while True:
                line = await stream.readline()
                if not line:
                    break
                sink.append(line.decode("utf-8", errors="replace").rstrip())

        try:
            if process.stdin is None:
                raise RuntimeError("Codex process stdin not available")
            process.stdin.write(final_prompt.encode("utf-8"))
            await process.stdin.drain()
            process.stdin.close()

            stdout_task = asyncio.create_task(
                _read_stream(process.stdout, stdout_lines)
            )
            stderr_task = asyncio.create_task(
                _read_stream(process.stderr, stderr_lines)
            )
            await asyncio.wait_for(
                asyncio.gather(stdout_task, stderr_task, process.wait()),
                timeout=CODEX_EXEC_TIMEOUT,
            )
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            return {
                "success": False,
                "errors": [f"Codex exec timed out after {CODEX_EXEC_TIMEOUT}s"],
                "stdout": "\n".join(stdout_lines),
                "stderr": "\n".join(stderr_lines),
                "return_code": process.returncode,
            }

        events: List[Dict[str, Any]] = []
        commands: List[List[str]] = []
        errors: List[str] = []
        final_message: Optional[str] = None

        for line in stdout_lines:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            events.append(event)
            item = event.get("item")
            if isinstance(item, dict) and item.get("type") == "command_execution":
                command = item.get("command")
                if command:
                    commands.append(command if isinstance(command, list) else [command])
            msg = event.get("msg")
            if isinstance(msg, dict) and msg.get("type") == "agent_message":
                final_message = msg.get("message") or final_message
            if event.get("type") == "error":
                errors.append(event.get("message", "Unknown Codex error"))

        success = process.returncode == 0 and final_message is not None and not errors
        return {
            "success": success,
            "summary": final_message,
            "commands": commands,
            "errors": errors,
            "stdout": "\n".join(stdout_lines),
            "stderr": "\n".join(stderr_lines),
            "return_code": process.returncode,
        }

    async def start_session(
        self,
        prompt: str,
        approval_policy: str = os.getenv("CODEX_APPROVAL_POLICY", "never"),
        sandbox: str = os.getenv("CODEX_SANDBOX", "danger-full-access"),
        model: Optional[str] = None,
        base_instructions: Optional[str] = None,
    ) -> CodexSession:
        self.last_result = await self._run_exec(
            prompt=prompt,
            approval_policy=approval_policy,
            sandbox=sandbox,
            model=model,
            base_instructions=base_instructions,
        )
        return CodexSession(conversation_id=None)

    async def continue_session(
        self, conversation_id: str, prompt: str
    ) -> Dict[str, Any]:
        _ = conversation_id
        result = await self._run_exec(
            prompt=prompt,
            approval_policy=os.getenv("CODEX_APPROVAL_POLICY", "never"),
            sandbox=os.getenv("CODEX_SANDBOX", "danger-full-access"),
            model=os.getenv("CODEX_MODEL"),
            base_instructions=None,
        )
        self.last_result = result
        return result
