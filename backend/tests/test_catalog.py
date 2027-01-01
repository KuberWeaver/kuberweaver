import json
import shutil
from pathlib import Path

import pytest

from app.catalog import CatalogError, Price, load_catalog

ROOT = Path(__file__).resolve().parents[2]


def _copy_catalog(tmp_path: Path) -> Path:
    for directory in ("modules", "blueprints"):
        shutil.copytree(ROOT / directory, tmp_path / directory)
    return tmp_path


def _edit_blueprint(path: Path, edit) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    edit(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def _step(data: dict, step_id: str) -> dict:
    return next(step for step in data["steps"] if step["id"] == step_id)


def test_repository_examples_load_and_resolve():
    catalog = load_catalog(ROOT)
    modules = {(module.id, module.version): module for module in catalog.modules}

    vm = modules[("example-vm", "1.0.0")]
    http = modules[("example-http", "1.0.0")]
    assert vm.kind == "resource"
    assert http.kind == "service"
    assert vm.owner == "nayren23"
    assert vm.parameters["name"].type == "string"
    assert vm.parameters["vcpus"].type == "integer"
    assert vm.price == Price(amount_minor=0, currency="EUR")
    assert http.price is None

    resolved = catalog.resolve_blueprint("example-web", "1")
    assert [step.id for step in resolved.steps] == ["vm", "http"]
    assert [step.module.id for step in resolved.steps] == ["example-vm", "example-http"]
    assert resolved.steps[1].requires == ("vm",)


def test_unknown_module_is_rejected(tmp_path):
    root = _copy_catalog(tmp_path)
    _edit_blueprint(root / "blueprints/example-web.json", lambda data: _step(data, "http").update(module="missing"))

    with pytest.raises(CatalogError) as exc:
        load_catalog(root).resolve_blueprint("example-web", "1")
    assert exc.value.code == "unknown_module"


def test_unknown_module_version_is_rejected(tmp_path):
    root = _copy_catalog(tmp_path)
    _edit_blueprint(root / "blueprints/example-web.json", lambda data: _step(data, "http").update(version="9.9.9"))

    with pytest.raises(CatalogError) as exc:
        load_catalog(root).resolve_blueprint("example-web", "1")
    assert exc.value.code == "unknown_version"


def test_unknown_step_dependency_is_rejected(tmp_path):
    root = _copy_catalog(tmp_path)
    _edit_blueprint(root / "blueprints/example-web.json", lambda data: _step(data, "http").update(requires=["missing"]))

    with pytest.raises(CatalogError) as exc:
        load_catalog(root).resolve_blueprint("example-web", "1")
    assert exc.value.code == "unknown_dependency"


def test_dependency_cycle_is_rejected(tmp_path):
    root = _copy_catalog(tmp_path)
    _edit_blueprint(root / "blueprints/example-web.json", lambda data: _step(data, "vm").update(requires=["http"]))

    with pytest.raises(CatalogError) as exc:
        load_catalog(root).resolve_blueprint("example-web", "1")
    assert exc.value.code == "cycle"


def test_invalid_parameter_value_is_rejected(tmp_path):
    root = _copy_catalog(tmp_path)
    _edit_blueprint(root / "blueprints/example-web.json", lambda data: _step(data, "http")["inputs"].update(port="8080"))

    with pytest.raises(CatalogError) as exc:
        load_catalog(root).resolve_blueprint("example-web", "1")
    assert exc.value.code == "invalid_value"


def test_missing_required_parameter_is_rejected(tmp_path):
    root = _copy_catalog(tmp_path)
    _edit_blueprint(root / "blueprints/example-web.json", lambda data: _step(data, "http").update(inputs={}))

    with pytest.raises(CatalogError) as exc:
        load_catalog(root).resolve_blueprint("example-web", "1")
    assert exc.value.code == "invalid_value"
