"""Application capability policy loaded from YAML."""

from pathlib import Path
from typing import Any

import yaml


class CapabilityRegistry:
    def __init__(self, path: Path | None = None):
        self.path = path or Path(__file__).with_name("capabilities.yaml")
        self.data = yaml.safe_load(self.path.read_text(encoding="utf-8")) or {}
        self.applications: dict[str, dict[str, Any]] = self.data.get("applications", {})

    def allowed_capabilities(self) -> set[str]:
        return {
            capability
            for application in self.applications.values()
            for capability in application.get("allowed", [])
        }

    def denied_capabilities(self) -> set[str]:
        return {
            capability
            for application in self.applications.values()
            for capability in application.get("denied", [])
        }

    def is_denied(self, capability: str) -> bool:
        return capability in self.denied_capabilities()

    def denied_operation_requested(self, task: str) -> bool:
        text = task.lower()
        for capability in self.denied_capabilities():
            operation = capability.rsplit(".", 1)[-1].replace("_", " ")
            if operation in text and ("git" in text or capability.startswith("git.")):
                return True
        return False

    def describe(self) -> dict[str, dict[str, Any]]:
        return self.applications

    def prompt(self) -> str:
        return yaml.safe_dump({"applications": self.applications}, sort_keys=False)
