from __future__ import annotations

import asyncio
import base64
import shlex
from dataclasses import dataclass
from time import perf_counter
from typing import BinaryIO, Protocol, cast

from app.core.config import Settings
from app.domain.drill import (
    MAX_OUTPUT_BYTES,
    SandboxResult,
    TestCase,
    encode_runner_payload,
    parse_sandbox_result,
)

MAX_WALL_SECONDS = 10
MAX_CPU_SECONDS = 5
MAX_MEMORY_MIB = 256
MAX_OUTPUT = MAX_OUTPUT_BYTES

_RUNNER = r"""
import base64
import json
import os
import resource
import sys
from contextlib import redirect_stderr, redirect_stdout

resource.setrlimit(resource.RLIMIT_CPU, (__CPU_LIMIT__, __CPU_LIMIT__))
resource.setrlimit(
    resource.RLIMIT_AS,
    (__MEMORY_LIMIT_BYTES__, __MEMORY_LIMIT_BYTES__),
)
os.environ.clear()

class CappedOutput:
    encoding = "utf-8"
    def __init__(self):
        self.parts = []
        self.size = 0
    def write(self, value):
        value = str(value)
        encoded = value.encode("utf-8", errors="replace")
        available = max(0, 32768 - self.size)
        part = encoded[:available].decode("utf-8", errors="ignore")
        self.parts.append(part)
        self.size += len(part.encode("utf-8"))
        return len(value)
    def flush(self):
        return None
    def getvalue(self):
        return "".join(self.parts)

payload = json.loads(base64.b64decode(sys.argv[1]))
code = payload["code"]
cases = payload["cases"]
include_details = payload["include_details"]
captured_stdout = CappedOutput()
captured_stderr = CappedOutput()
results = []
passed_count = 0
status = "passed"
try:
    compiled = compile(code, "<submission>", "exec")
except SyntaxError as error:
    response = {
        "status": "compile_error",
        "passed": False,
        "passed_count": 0,
        "total": len(cases),
        "output": f"Syntax error on line {error.lineno or 0}.",
        "cases": [],
    }
else:
    for case in cases:
        namespace = {"__name__": "__main__"}
        try:
            with redirect_stdout(captured_stdout), redirect_stderr(captured_stderr):
                exec(compiled, namespace)
                solve = namespace.get("solve")
                if not callable(solve):
                    raise TypeError("Define a callable solve(data) function.")
                actual = solve(case["input"])
            passed = actual == case["expected"]
            if passed:
                passed_count += 1
            if include_details:
                results.append(
                    {"passed": passed, "actual": repr(actual)[:160], "error": None}
                )
        except Exception as error:
            status = "runtime_error"
            if include_details:
                results.append(
                    {
                        "passed": False,
                        "actual": None,
                        "error": type(error).__name__[:120],
                    }
                )
    if status != "runtime_error" and passed_count != len(cases):
        status = "failed"
    response = {
        "status": status,
        "passed": passed_count == len(cases) and status == "passed",
        "passed_count": passed_count,
        "total": len(cases),
        "output": (captured_stdout.getvalue() + captured_stderr.getvalue())[:32768],
        "cases": results,
    }

print(json.dumps(response, separators=(",", ":"), ensure_ascii=False))
""".replace("__CPU_LIMIT__", str(MAX_CPU_SECONDS)).replace(
    "__MEMORY_LIMIT_BYTES__", str(MAX_MEMORY_MIB * 1024 * 1024)
)


class SandboxProviderError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 503) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class SandboxProvider(Protocol):
    async def run(
        self,
        code: str,
        cases: list[TestCase],
        *,
        include_details: bool,
    ) -> SandboxResult: ...


class _ModalProcess(Protocol):
    stdout: BinaryIO
    returncode: int | None

    def wait(self) -> object: ...


class _ModalSandbox(Protocol):
    def exec(
        self,
        *args: str,
        timeout: int,
        text: bool,
    ) -> _ModalProcess: ...

    def terminate(self, *, wait: bool) -> object: ...


@dataclass(slots=True)
class _BoundedOutput:
    value: bytearray
    exceeded: bool = False

    @classmethod
    def create(cls) -> _BoundedOutput:
        return cls(bytearray())

    def append(self, chunk: str) -> None:
        encoded = chunk.encode("utf-8", errors="replace")
        remaining = MAX_OUTPUT - len(self.value)
        self.value.extend(encoded[:remaining])
        if len(encoded) > remaining:
            self.exceeded = True


def _payload(code: str, cases: list[TestCase], include_details: bool) -> str:
    return encode_runner_payload(
        code=code,
        cases=cases,
        include_details=include_details,
    )


class ModalSandboxProvider:
    async def run(
        self,
        code: str,
        cases: list[TestCase],
        *,
        include_details: bool,
    ) -> SandboxResult:
        return await asyncio.to_thread(
            self._run_sync,
            code,
            cases,
            include_details,
        )

    @staticmethod
    def _run_sync(
        code: str,
        cases: list[TestCase],
        include_details: bool,
    ) -> SandboxResult:
        import modal

        payload = base64.b64encode(
            _payload(code, cases, include_details).encode("utf-8")
        ).decode("ascii")
        started = perf_counter()
        sandbox = None
        try:
            app = modal.App.lookup("sadhana-labs-sandbox", create_if_missing=True)
            sandbox = modal.Sandbox.create(
                app=app,
                image=modal.Image.debian_slim(python_version="3.12"),
                timeout=MAX_WALL_SECONDS,
                cpu=(0.5, 1.0),
                memory=(128, MAX_MEMORY_MIB),
                block_network=True,
                secrets=[],
            )
            modal_sandbox = cast(_ModalSandbox, sandbox)
            process = modal_sandbox.exec(
                "python",
                "-I",
                "-S",
                "-c",
                _RUNNER,
                payload,
                timeout=MAX_WALL_SECONDS,
                text=False,
            )
            output = process.stdout.read(MAX_OUTPUT + 1)
            if len(output) > MAX_OUTPUT:
                modal_sandbox.terminate(wait=True)
                raise SandboxProviderError(
                    "sandbox_output_limit",
                    "Program output exceeded the 64 KB limit.",
                    422,
                )
            process.wait()
            if process.returncode != 0:
                raise SandboxProviderError(
                    "sandbox_execution_failed",
                    "The sandbox could not complete this run.",
                )
            duration_ms = round((perf_counter() - started) * 1000)
            return parse_sandbox_result(output, duration_ms=duration_ms)
        except SandboxProviderError:
            raise
        except (modal.exception.Error, OSError, TimeoutError) as error:
            raise SandboxProviderError(
                "sandbox_provider_unavailable",
                "The Modal sandbox could not complete this run.",
            ) from error
        finally:
            if sandbox is not None:
                cast(_ModalSandbox, sandbox).terminate(wait=True)


class E2BSandboxProvider:
    async def run(
        self,
        code: str,
        cases: list[TestCase],
        *,
        include_details: bool,
    ) -> SandboxResult:
        return await asyncio.to_thread(
            self._run_sync,
            code,
            cases,
            include_details,
        )

    @staticmethod
    def _run_sync(
        code: str,
        cases: list[TestCase],
        include_details: bool,
    ) -> SandboxResult:
        from e2b import Sandbox
        from e2b.exceptions import SandboxException, TimeoutException

        payload = base64.b64encode(
            _payload(code, cases, include_details).encode("utf-8")
        ).decode("ascii")
        command = (
            "python3 -I -S -c "
            + shlex.quote(_RUNNER)
            + " "
            + shlex.quote(payload)
        )
        started = perf_counter()
        try:
            with Sandbox.create(
                timeout=MAX_WALL_SECONDS,
                allow_internet_access=False,
                cpu_count=1,
                memory_mb=MAX_MEMORY_MIB,
            ) as sandbox:
                stdout = _BoundedOutput.create()
                stderr = _BoundedOutput.create()
                result = sandbox.commands.run(
                    command,
                    timeout=MAX_WALL_SECONDS,
                    retain_output=False,
                    on_stdout=stdout.append,
                    on_stderr=stderr.append,
                    shell=["/bin/bash", "-lc"],
                )
                if stdout.exceeded or stderr.exceeded:
                    raise SandboxProviderError(
                        "sandbox_output_limit",
                        "Program output exceeded the 64 KB limit.",
                        422,
                    )
                if result.exit_code != 0:
                    raise SandboxProviderError(
                        "sandbox_execution_failed",
                        "The sandbox could not complete this run.",
                    )
                duration_ms = round((perf_counter() - started) * 1000)
                return parse_sandbox_result(
                    bytes(stdout.value),
                    duration_ms=duration_ms,
                )
        except SandboxProviderError:
            raise
        except (SandboxException, TimeoutException, OSError, TimeoutError) as error:
            raise SandboxProviderError(
                "sandbox_provider_unavailable",
                "The E2B sandbox could not complete this run.",
            ) from error


def create_sandbox_provider(settings: Settings) -> SandboxProvider:
    if settings.sandbox_provider == "modal":
        if settings.modal_token_id is None or settings.modal_token_secret is None:
            raise SandboxProviderError(
                "sandbox_not_configured",
                "Modal sandbox credentials are not configured.",
            )
        return ModalSandboxProvider()
    if settings.sandbox_provider == "e2b":
        if settings.e2b_api_key is None:
            raise SandboxProviderError(
                "sandbox_not_configured",
                "E2B sandbox credentials are not configured.",
            )
        return E2BSandboxProvider()
    if settings.sandbox_provider == "local":
        raise SandboxProviderError(
            "local_sandbox_disabled",
            "Local code execution is disabled; configure Modal or E2B.",
        )
    raise SandboxProviderError(
        "sandbox_disabled",
        "Code execution is disabled until a sandbox provider is configured.",
    )
