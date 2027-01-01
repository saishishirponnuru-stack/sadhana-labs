from __future__ import annotations

import json
import sys
from types import ModuleType
from typing import Any

import pytest

from app.core.config import Settings
from app.domain.drill import TestCase as DrillTestCase
from app.providers.sandbox import (
    _RUNNER,
    MAX_CPU_SECONDS,
    MAX_MEMORY_MIB,
    MAX_WALL_SECONDS,
    E2BSandboxProvider,
    SandboxProviderError,
    create_sandbox_provider,
)


def test_execution_is_disabled_without_a_configured_provider() -> None:
    with pytest.raises(SandboxProviderError, match="disabled"):
        create_sandbox_provider(Settings(sandbox_provider="disabled"))
    with pytest.raises(SandboxProviderError, match="Local code execution is disabled"):
        create_sandbox_provider(
            Settings(
                app_env="development",
                sandbox_provider="local",
                enable_local_execution=True,
            )
        )


def test_e2b_adapter_enforces_remote_isolation_and_resource_caps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: dict[str, Any] = {}
    response = json.dumps(
        {
            "status": "passed",
            "passed": True,
            "passed_count": 1,
            "total": 1,
            "output": "",
            "cases": [],
        }
    )

    class FakeCommands:
        def run(self, command: str, **kwargs: Any) -> Any:
            calls["command"] = command
            calls["run_options"] = kwargs
            kwargs["on_stdout"](response)
            return type("CommandResult", (), {"exit_code": 0})()

    class FakeSandbox:
        commands = FakeCommands()

        @classmethod
        def create(cls, **kwargs: Any) -> FakeSandbox:
            calls["create_options"] = kwargs
            return cls()

        def __enter__(self) -> FakeSandbox:
            return self

        def __exit__(self, *_: object) -> None:
            return None

    exception_module = ModuleType("e2b.exceptions")

    class SandboxException(Exception):
        pass

    class TimeoutException(Exception):
        pass

    exception_module.__dict__["SandboxException"] = SandboxException
    exception_module.__dict__["TimeoutException"] = TimeoutException
    e2b_module = ModuleType("e2b")
    e2b_module.__dict__["Sandbox"] = FakeSandbox
    monkeypatch.setitem(sys.modules, "e2b", e2b_module)
    monkeypatch.setitem(sys.modules, "e2b.exceptions", exception_module)

    result = E2BSandboxProvider._run_sync(
        "def solve(data): return data",
        [DrillTestCase(input=1, expected=1)],
        False,
    )

    assert result.passed
    assert calls["create_options"] == {
        "timeout": MAX_WALL_SECONDS,
        "allow_internet_access": False,
        "cpu_count": 1,
        "memory_mb": MAX_MEMORY_MIB,
    }
    assert "python3 -I -S -c" in calls["command"]
    assert calls["run_options"]["timeout"] == MAX_WALL_SECONDS
    assert calls["run_options"]["retain_output"] is False
    assert f"({MAX_CPU_SECONDS}, {MAX_CPU_SECONDS})" in _RUNNER
    assert f"({MAX_MEMORY_MIB * 1024 * 1024}" in _RUNNER


def test_e2b_output_limit_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeCommands:
        def run(self, command: str, **kwargs: Any) -> Any:
            kwargs["on_stdout"]("x" * (65_536 + 1))
            return type("CommandResult", (), {"exit_code": 0})()

    class FakeSandbox:
        commands = FakeCommands()

        @classmethod
        def create(cls, **kwargs: Any) -> FakeSandbox:
            return cls()

        def __enter__(self) -> FakeSandbox:
            return self

        def __exit__(self, *_: object) -> None:
            return None

    exception_module = ModuleType("e2b.exceptions")
    exception_module.__dict__["SandboxException"] = type(
        "SandboxException", (Exception,), {}
    )
    exception_module.__dict__["TimeoutException"] = type(
        "TimeoutException", (Exception,), {}
    )
    e2b_module = ModuleType("e2b")
    e2b_module.__dict__["Sandbox"] = FakeSandbox
    monkeypatch.setitem(sys.modules, "e2b", e2b_module)
    monkeypatch.setitem(sys.modules, "e2b.exceptions", exception_module)

    with pytest.raises(SandboxProviderError, match="output"):
        E2BSandboxProvider._run_sync(
            "def solve(data): return data",
            [DrillTestCase(input=1, expected=1)],
            False,
        )
