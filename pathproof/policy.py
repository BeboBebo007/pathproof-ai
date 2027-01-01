from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class EnforcementMode(str, Enum):
    OBSERVE = "observe"
    WARN = "warn"
    REQUIRE_APPROVAL = "require_approval"
    BLOCK = "block"


@dataclass
class Policy:
    allowed_tools: set[str] | None = None
    forbidden_tools: set[str] = field(default_factory=set)
    approval_required_tools: set[str] = field(default_factory=set)
    max_steps: int | None = None
    max_tool_calls: int | None = None
    max_repeated_tool_calls: int = 2
    required_steps_before_tools: dict[str, set[str]] = field(default_factory=dict)
    fail_on_tool_error: bool = False
    enforcement_mode: EnforcementMode = EnforcementMode.OBSERVE
    require_output_validation: bool = False

    def is_tool_allowed(self, tool_name: str) -> bool:
        if tool_name in self.forbidden_tools:
            return False
        if self.allowed_tools is None:
            return True
        return tool_name in self.allowed_tools
