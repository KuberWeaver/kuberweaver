from __future__ import annotations

import heapq
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class CatalogError(ValueError):
    """Raised when catalog data is invalid or cannot be resolved."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True, slots=True)
class Price:
    amount_minor: int
    currency: str


@dataclass(frozen=True, slots=True)
class Parameter:
    type: str
    required: bool = True


@dataclass(frozen=True, slots=True)
class Module:
    id: str
    version: str
    owner: str
    kind: str
    parameters: dict[str, Parameter]
    price: Price | None


@dataclass(frozen=True, slots=True)
class BlueprintStep:
    id: str
    module: str
    version: str
    inputs: dict[str, Any]
    requires: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Blueprint:
    id: str
    version: str
    owner: str
    steps: tuple[BlueprintStep, ...]


@dataclass(frozen=True, slots=True)
class ResolvedStep:
    id: str
    module: Module
    inputs: dict[str, Any]
    requires: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ResolvedBlueprint:
    id: str
    version: str
    owner: str
    steps: tuple[ResolvedStep, ...]


class Catalog:
    def __init__(
        self,
        modules: tuple[Module, ...] = (),
        blueprints: tuple[Blueprint, ...] = (),
    ) -> None:
        self.modules = modules
        self.blueprints = blueprints
        self._modules: dict[tuple[str, str], Module] = {}
        self._module_ids: set[str] = set()
        for module in modules:
            key = (module.id, module.version)
            if key in self._modules:
                raise CatalogError("invalid_catalog", f"duplicate module {module.id}@{module.version}")
            self._modules[key] = module
            self._module_ids.add(module.id)

        self._blueprints: dict[tuple[str, str], Blueprint] = {}
        self._blueprint_ids: set[str] = set()
        for blueprint in blueprints:
            key = (blueprint.id, blueprint.version)
            if key in self._blueprints:
                raise CatalogError(
                    "invalid_catalog",
                    f"duplicate blueprint {blueprint.id}@{blueprint.version}",
                )
            self._blueprints[key] = blueprint
            self._blueprint_ids.add(blueprint.id)

    def resolve_blueprint(self, blueprint_id: str, version: str) -> ResolvedBlueprint:
        blueprint = self._blueprints.get((blueprint_id, version))
        if blueprint is None:
            if blueprint_id in self._blueprint_ids:
                raise CatalogError("unknown_blueprint_version", f"{blueprint_id}@{version} is not defined")
            raise CatalogError("unknown_blueprint", f"{blueprint_id} is not defined")

        resolved = [self._resolve_step(step, blueprint) for step in blueprint.steps]
        by_id = {step.id: step for step in resolved}
        order = {step.id: index for index, step in enumerate(resolved)}
        indegree = {step.id: len(step.requires) for step in resolved}
        dependents: dict[str, list[str]] = {step.id: [] for step in resolved}

        for step in resolved:
            for dependency in step.requires:
                if dependency not in by_id:
                    raise CatalogError(
                        "unknown_dependency",
                        f"step {step.id!r} in {blueprint.id}@{blueprint.version} requires unknown step {dependency!r}",
                    )
                dependents[dependency].append(step.id)

        ready = [(order[step_id], step_id) for step_id, count in indegree.items() if count == 0]
        heapq.heapify(ready)
        ordered: list[ResolvedStep] = []
        while ready:
            _, step_id = heapq.heappop(ready)
            ordered.append(by_id[step_id])
            for dependent in dependents[step_id]:
                indegree[dependent] -= 1
                if indegree[dependent] == 0:
                    heapq.heappush(ready, (order[dependent], dependent))

        if len(ordered) != len(resolved):
            raise CatalogError(
                "cycle",
                f"blueprint {blueprint.id}@{blueprint.version} has a dependency cycle",
            )

        return ResolvedBlueprint(
            id=blueprint.id,
            version=blueprint.version,
            owner=blueprint.owner,
            steps=tuple(ordered),
        )

    def _resolve_step(self, step: BlueprintStep, blueprint: Blueprint) -> ResolvedStep:
        module = self._modules.get((step.module, step.version))
        if module is None:
            if step.module in self._module_ids:
                raise CatalogError(
                    "unknown_version",
                    f"{step.module}@{step.version} in blueprint {blueprint.id}@{blueprint.version} is not defined",
                )
            raise CatalogError(
                "unknown_module",
                f"module {step.module!r} in blueprint {blueprint.id}@{blueprint.version} is not defined",
            )

        _validate_inputs(step, module)
        return ResolvedStep(
            id=step.id,
            module=module,
            inputs=dict(step.inputs),
            requires=step.requires,
        )


def load_catalog(root: str | Path) -> Catalog:
    """Load module and blueprint JSON files without performing any action."""
    root = Path(root)
    if not root.is_dir():
        raise CatalogError("invalid_catalog", f"{root} is not a directory")

    modules: list[Module] = []
    for directory, kind in (("ressources", "resource"), ("services", "service")):
        base = root / "modules" / directory
        if not base.is_dir():
            raise CatalogError("invalid_catalog", f"missing directory {base}")
        for path in sorted(base.glob("*.json")):
            modules.append(_parse_module(_read_json(path), kind, path))

    blueprint_dir = root / "blueprints"
    if not blueprint_dir.is_dir():
        raise CatalogError("invalid_catalog", f"missing directory {blueprint_dir}")
    blueprints = [
        _parse_blueprint(_read_json(path), path)
        for path in sorted(blueprint_dir.glob("*.json"))
    ]
    return Catalog(tuple(modules), tuple(blueprints))


def _read_json(path: Path) -> dict[str, Any]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogError("invalid_catalog", f"{path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise CatalogError("invalid_catalog", f"{path}: expected a JSON object")
    return raw


def _text(raw: dict[str, Any], field: str, context: str) -> str:
    value = raw.get(field)
    if not isinstance(value, str) or not value:
        raise CatalogError("invalid_catalog", f"{context}: {field} must be a non-empty string")
    return value


def _parse_module(raw: dict[str, Any], kind: str, path: Path) -> Module:
    module_id = _text(raw, "id", str(path))
    version = _text(raw, "version", f"{path} ({module_id})")
    owner = _text(raw, "owner", f"{path} ({module_id})")
    raw_parameters = raw.get("parameters", {})
    if not isinstance(raw_parameters, dict):
        raise CatalogError("invalid_catalog", f"{path}: parameters must be an object")

    parameters: dict[str, Parameter] = {}
    for name, specification in raw_parameters.items():
        if not isinstance(name, str) or not name:
            raise CatalogError("invalid_catalog", f"{path}: parameter names must be non-empty strings")
        if not isinstance(specification, dict):
            raise CatalogError("invalid_catalog", f"{path}: parameter {name!r} must be an object")
        parameter_type = specification.get("type")
        if parameter_type not in {"string", "integer", "boolean"}:
            raise CatalogError(
                "invalid_catalog",
                f"{path}: parameter {name!r} has unsupported type {parameter_type!r}",
            )
        required = specification.get("required", True)
        if not isinstance(required, bool):
            raise CatalogError("invalid_catalog", f"{path}: parameter {name!r} required must be a boolean")
        parameters[name] = Parameter(type=parameter_type, required=required)

    return Module(
        id=module_id,
        version=version,
        owner=owner,
        kind=kind,
        parameters=parameters,
        price=_parse_price(raw.get("price"), path),
    )


def _parse_price(value: Any, path: Path) -> Price | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise CatalogError("invalid_catalog", f"{path}: price must be an object or null")
    amount_minor = value.get("amount_minor")
    if not isinstance(amount_minor, int) or isinstance(amount_minor, bool) or amount_minor < 0:
        raise CatalogError("invalid_catalog", f"{path}: price.amount_minor must be a non-negative integer")
    currency = value.get("currency")
    if not isinstance(currency, str) or not currency:
        raise CatalogError("invalid_catalog", f"{path}: price.currency must be a non-empty string")
    return Price(amount_minor=amount_minor, currency=currency)


def _parse_blueprint(raw: dict[str, Any], path: Path) -> Blueprint:
    blueprint_id = _text(raw, "id", str(path))
    version = _text(raw, "version", f"{path} ({blueprint_id})")
    owner = _text(raw, "owner", f"{path} ({blueprint_id})")
    raw_steps = raw.get("steps")
    if not isinstance(raw_steps, list) or not raw_steps:
        raise CatalogError("invalid_catalog", f"{path}: steps must be a non-empty list")

    steps: list[BlueprintStep] = []
    seen: set[str] = set()
    for index, raw_step in enumerate(raw_steps):
        context = f"{path}: steps[{index}]"
        if not isinstance(raw_step, dict):
            raise CatalogError("invalid_catalog", f"{context} must be an object")
        step_id = _text(raw_step, "id", context)
        if step_id in seen:
            raise CatalogError("invalid_catalog", f"{path}: duplicate step {step_id!r}")
        seen.add(step_id)
        module = _text(raw_step, "module", f"{context} ({step_id})")
        version_ref = _text(raw_step, "version", f"{context} ({step_id})")
        inputs = raw_step.get("inputs", {})
        if not isinstance(inputs, dict):
            raise CatalogError("invalid_catalog", f"{context}: inputs must be an object")
        requires = raw_step.get("requires", [])
        if not isinstance(requires, list) or not all(isinstance(item, str) and item for item in requires):
            raise CatalogError("invalid_catalog", f"{context}: requires must be a list of step ids")
        if len(set(requires)) != len(requires):
            raise CatalogError("invalid_catalog", f"{context}: requires contains a duplicate step id")
        steps.append(
            BlueprintStep(
                id=step_id,
                module=module,
                version=version_ref,
                inputs=dict(inputs),
                requires=tuple(requires),
            )
        )

    return Blueprint(id=blueprint_id, version=version, owner=owner, steps=tuple(steps))


def _validate_inputs(step: BlueprintStep, module: Module) -> None:
    unknown = sorted(set(step.inputs) - set(module.parameters))
    if unknown:
        raise CatalogError(
            "invalid_value",
            f"step {step.id!r} has unknown input(s) {', '.join(repr(name) for name in unknown)}",
        )
    for name, parameter in module.parameters.items():
        if name not in step.inputs:
            if parameter.required:
                raise CatalogError("invalid_value", f"step {step.id!r} is missing required input {name!r}")
            continue
        if not _matches(parameter.type, step.inputs[name]):
            raise CatalogError(
                "invalid_value",
                f"step {step.id!r} input {name!r} must be {parameter.type}",
            )


def _matches(parameter_type: str, value: Any) -> bool:
    if parameter_type == "string":
        return isinstance(value, str)
    if parameter_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if parameter_type == "boolean":
        return isinstance(value, bool)
    return False
