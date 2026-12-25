from dataclasses import dataclass

from app.core.config import settings


@dataclass(frozen=True)
class ModelSpec:
    """Immutable specification and quota limits for a configured LLM or embedding model."""

    provider: str  # "groq" | "nvidia" | "openrouter" | "gemini"
    model_id: str
    role_tier: str  # "fast" | "reasoning" | "code" | "embedding"
    capabilities: frozenset[str]  # {"tool_calling", "structured_output", "json_mode"}
    account_group: str
    account_rpm_limit: int
    model_rpm_limit: int
    priority: int  # lower = preferred first


def build_chat_registry() -> list[ModelSpec]:
    """Build the ordered list of available chat models from environment configuration."""
    specs: list[ModelSpec] = []
    if settings.groq_api_key:
        specs.extend(
            [
                ModelSpec(
                    provider="groq",
                    model_id=settings.groq_model_fast,
                    role_tier="fast",
                    capabilities=frozenset({"tool_calling", "structured_output", "json_mode"}),
                    account_group="groq_default",
                    account_rpm_limit=settings.groq_account_rpm_limit,
                    model_rpm_limit=settings.groq_per_model_rpm_limit,
                    priority=10,
                ),
                ModelSpec(
                    provider="groq",
                    model_id=settings.groq_model_reasoning,
                    role_tier="reasoning",
                    capabilities=frozenset({"tool_calling", "structured_output", "json_mode"}),
                    account_group="groq_default",
                    account_rpm_limit=settings.groq_account_rpm_limit,
                    model_rpm_limit=settings.groq_per_model_rpm_limit,
                    priority=11,
                ),
                ModelSpec(
                    provider="groq",
                    model_id=settings.groq_model_code,
                    role_tier="code",
                    capabilities=frozenset({"tool_calling", "structured_output", "json_mode"}),
                    account_group="groq_default",
                    account_rpm_limit=settings.groq_account_rpm_limit,
                    model_rpm_limit=settings.groq_per_model_rpm_limit,
                    priority=12,
                ),
            ]
        )
    if settings.nvidia_api_key:
        for idx, model_id in enumerate(
            [settings.nvidia_model_1, settings.nvidia_model_2, settings.nvidia_model_3], start=1
        ):
            tier = "code" if idx == 3 else "reasoning"
            specs.append(
                ModelSpec(
                    provider="nvidia",
                    model_id=model_id,
                    role_tier=tier,
                    capabilities=frozenset({"tool_calling", "structured_output", "json_mode"}),
                    account_group="nvidia_default",
                    account_rpm_limit=settings.nvidia_account_rpm_limit,
                    model_rpm_limit=settings.nvidia_per_model_rpm_limit,
                    priority=20 + idx,
                )
            )
    if settings.openrouter_api_key:
        # Last-resort :free fallback (shared 20 RPM / 50 RPD account-wide, resets 00:00 UTC)
        specs.extend(
            [
                ModelSpec(
                    provider="openrouter",
                    model_id=settings.openrouter_model_code,
                    role_tier="code",
                    capabilities=frozenset({"tool_calling", "structured_output", "json_mode"}),
                    account_group="openrouter_free",
                    account_rpm_limit=settings.openrouter_account_rpm_limit,
                    model_rpm_limit=settings.openrouter_account_rpm_limit,
                    priority=31,
                ),
                ModelSpec(
                    provider="openrouter",
                    model_id=settings.openrouter_model_reasoning_1,
                    role_tier="reasoning",
                    capabilities=frozenset({"tool_calling", "structured_output", "json_mode"}),
                    account_group="openrouter_free",
                    account_rpm_limit=settings.openrouter_account_rpm_limit,
                    model_rpm_limit=settings.openrouter_account_rpm_limit,
                    priority=32,
                ),
                ModelSpec(
                    provider="openrouter",
                    model_id=settings.openrouter_model_reasoning_2,
                    role_tier="reasoning",
                    capabilities=frozenset({"tool_calling", "structured_output", "json_mode"}),
                    account_group="openrouter_free",
                    account_rpm_limit=settings.openrouter_account_rpm_limit,
                    model_rpm_limit=settings.openrouter_account_rpm_limit,
                    priority=33,
                ),
            ]
        )
    return sorted(specs, key=lambda s: s.priority)


def select_candidates(role_tier: str, required_capabilities: set[str]) -> list[ModelSpec]:
    """Return all models supporting EVERY required capability, preferring role_tier matches."""
    registry = build_chat_registry()
    capable = [m for m in registry if required_capabilities.issubset(m.capabilities)]
    return sorted(capable, key=lambda m: (0 if m.role_tier == role_tier else 1, m.priority))
