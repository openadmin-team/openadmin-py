# SPDX-FileCopyrightText: 2026 OpenAdmin
#
# SPDX-License-Identifier: AGPL-3.0-or-later

import dataclasses
import inspect
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import (
    Annotated,
    Any,
    Literal,
    NotRequired,
    ReadOnly,
    Required,
    TypeAliasType,
    cast,
    get_args,
    get_origin,
    get_type_hints,
)

from pydantic import BaseModel, TypeAdapter, create_model
from pydantic.fields import FieldInfo
from typing_extensions import is_typeddict

from fastapi import params
from fastapi.dependencies.models import Dependant
from fastapi.dependencies.utils import get_dependant
from openadmin import spec

from . import counter
from .models import FormField, TableColumn

_SPECIAL_CHARS_RE = re.compile(r"[^a-zA-Z0-9\s]")


def get_id(seed: str) -> str:
    """Generate a unique ID based on a seed string."""
    kebab_name = _SPECIAL_CHARS_RE.sub("", seed).lower().replace(" ", "-")
    count = counter.inc(kebab_name)
    return kebab_name + (f"-{count}" if count != 0 else "")


def get_query_params(func: Callable) -> spec.JsonSchema | None:
    dependant = _get_flat_dependant(func)
    return _object_schema(dependant.query_params)


def get_form_params(func: Callable) -> spec.JsonSchema | None:
    dependant = _get_flat_dependant(func)
    fields = [field for field in dependant.body_params if _is_form_field(field)]
    return _unwrappable_schema(fields)


def get_body_params(func: Callable) -> spec.JsonSchema | None:
    dependant = _get_flat_dependant(func)
    fields = [field for field in dependant.body_params if _is_body_field(field)]
    return _unwrappable_schema(fields)


def get_form_fields(func: Callable) -> dict[str, spec.FieldConfig] | None:
    """`FormField` annotations of `func`'s params, keyed by schema property name.

    Query, body and form params are all covered: the client applies a single
    `fields` map to the properties of all three schemas.
    """
    dependant = _get_flat_dependant(func)
    groups = [
        (dependant.query_params, False),
        ([f for f in dependant.body_params if _is_body_field(f)], True),
        ([f for f in dependant.body_params if _is_form_field(f)], True),
    ]

    fields: dict[str, spec.FieldConfig] = {}
    for params_group, unwrappable in groups:
        configs = _param_marker_configs(params_group, FormField, unwrappable)
        fields.update({k: cast(spec.FieldConfig, v) for k, v in configs.items()})
    return fields or None


def get_table_columns(func: Callable) -> dict[str, spec.ColumnConfigValue] | None:
    """`TableColumn` annotations on the row type(s) of `func`'s return annotation,
    keyed by the name each column has in the serialized row."""
    returns = inspect.signature(func, eval_str=True).return_annotation
    if returns is inspect.Signature.empty:
        return None

    configs = _row_marker_configs(returns, TableColumn, set())
    columns = {k: cast(spec.ColumnConfigValue, v) for k, v in configs.items()}
    return columns or None


def merge_config[T](
    annotated: dict[str, T] | None, explicit: dict[str, T] | None
) -> dict[str, T] | None:
    """Combine per-key config from annotations with the decorator's own argument.

    Keys are merged one level deep, and what is passed to the decorator wins
    over what is annotated.
    """
    merged: dict[str, dict[str, Any]] = {
        key: dict(cast(dict[str, Any], value))
        for key, value in (annotated or {}).items()
    }
    for key, value in (explicit or {}).items():
        merged[key] = {**merged.get(key, {}), **cast(dict[str, Any], value)}
    return cast(dict[str, T], merged) or None


@dataclass
class _FlatParams:
    """Params pulled from a `Dependant` and all of its sub-dependencies.

    FastAPI's own flattening helper (`get_flat_dependant`) has been renamed
    or removed across versions, so it isn't relied on here -- this walks the
    dependency tree the same way it used to, using only `Dependant.call`,
    `.dependencies`, `.query_params` and `.body_params`, which have stayed
    stable across FastAPI versions.
    """

    query_params: list[Any]
    body_params: list[Any]


def _get_flat_dependant(func: Callable) -> _FlatParams:
    """Resolve `func`'s params the same way FastAPI does, including params
    pulled in through `Depends(...)` (e.g. `PageDep`, `SearchQueryDep`)."""
    dependant = get_dependant(path="", call=func)
    return _flatten_params(dependant)


def _flatten_params(
    dependant: Dependant, visited: set[Callable | None] | None = None
) -> _FlatParams:
    if visited is None:
        visited = set()
    visited.add(dependant.call)

    flat = _FlatParams(
        query_params=list(dependant.query_params),
        body_params=list(dependant.body_params),
    )
    for sub_dependant in dependant.dependencies:
        if sub_dependant.call in visited:
            continue
        flat_sub = _flatten_params(sub_dependant, visited)
        flat.query_params.extend(flat_sub.query_params)
        flat.body_params.extend(flat_sub.body_params)
    return flat


def _is_form_field(field: Any) -> bool:
    return isinstance(field.field_info, params.Form)


def _is_body_field(field: Any) -> bool:
    return isinstance(field.field_info, params.Body) and not isinstance(
        field.field_info, params.Form
    )


def _should_embed(fields: list[Any]) -> bool:
    """Mirror FastAPI's own rule for when a body/form is wrapped under its
    param name vs. used as-is (e.g. a lone `Body(...)` pydantic model is the
    whole body; two body params, or an explicit `embed=True`, are nested)."""
    if not fields:
        return False

    if len(fields) > 1:
        return True

    field_info = fields[0].field_info
    if getattr(field_info, "embed", None):
        return True

    annotation = field_info.annotation
    return isinstance(field_info, params.Form) and not (
        isinstance(annotation, type) and issubclass(annotation, BaseModel)
    )


def _object_schema(fields: list[Any]) -> spec.JsonSchema | None:
    if not fields:
        return None

    field_definitions: dict[str, Any] = {
        field.alias: (field.field_info.annotation, field.field_info) for field in fields
    }
    model = create_model("Schema", **field_definitions)  # type: ignore[call-overload]
    return cast(spec.JsonSchema, model.model_json_schema())


def _unwrappable_schema(fields: list[Any]) -> spec.JsonSchema | None:
    if not fields:
        return None

    if not _should_embed(fields):
        field = fields[0]
        annotation = Annotated[field.field_info.annotation, field.field_info]
        return cast(spec.JsonSchema, TypeAdapter(annotation).json_schema())

    return _object_schema(fields)


def _config_of(marker: BaseModel) -> dict[str, Any]:
    return marker.model_dump(exclude_none=True)


def _marker_config(
    metadata: Iterable[Any], marker_type: type[BaseModel]
) -> dict[str, Any] | None:
    """Config of every `marker_type` in `metadata`, later ones overriding earlier,
    so `Annotated[Name, FormField(color="red")]` refines an aliased `Name`."""
    configs = [_config_of(m) for m in metadata if isinstance(m, marker_type)]
    return {k: v for config in configs for k, v in config.items()} if configs else None


def _split_annotated(hint: Any) -> tuple[Any, tuple[Any, ...]]:
    """`Annotated[T, *metadata]` -> `(T, metadata)`, past `Required`-style wrappers."""
    while get_origin(hint) in (Required, NotRequired, ReadOnly):
        hint = get_args(hint)[0]
    if get_origin(hint) is Annotated:
        inner, *metadata = get_args(hint)
        return inner, tuple(metadata)
    return hint, ()


def _param_metadata(field_info: Any) -> tuple[Any, ...]:
    """Annotated metadata of a FastAPI param.

    It lands in `field_info.metadata` when the annotation also holds a FastAPI
    marker (`Annotated[int, Query(), X]`), and stays inside `field_info.annotation`
    when it doesn't (`Annotated[int, X]`).
    """
    _, inline = _split_annotated(field_info.annotation)
    return (*field_info.metadata, *inline)


def _field_name(name: str, info: FieldInfo, serialize: bool) -> str:
    """The key a pydantic field has in the JSON schema (`serialize=False`, what a
    form accepts) or in a serialized row (`serialize=True`)."""
    alias = info.serialization_alias if serialize else info.validation_alias
    return (alias if isinstance(alias, str) else info.alias) or name


def _model_fields(
    tp: Any, serialize: bool
) -> dict[str, tuple[Any, tuple[Any, ...]]] | None:
    """Fields of a pydantic model, `TypedDict` or dataclass as `(type, metadata)`,
    keyed by their name in the schema or the serialized row. `None` for anything
    that isn't one of those."""
    if not isinstance(tp, type):
        return None

    if issubclass(tp, BaseModel):
        return {
            _field_name(name, info, serialize): (
                info.annotation,
                tuple(info.metadata),
            )
            for name, info in tp.model_fields.items()
        }

    if is_typeddict(tp) or dataclasses.is_dataclass(tp):
        hints = get_type_hints(tp, include_extras=True)
        return {name: _split_annotated(hint) for name, hint in hints.items()}

    return None


def _param_marker_configs(
    fields: list[Any], marker_type: type[BaseModel], unwrappable: bool
) -> dict[str, dict[str, Any]]:
    """Marker config per schema property, mirroring how the schema is built:
    a lone model body is the schema itself (so its fields are the properties),
    anything else is an object with one property per param."""
    if not fields:
        return {}

    if unwrappable and not _should_embed(fields):
        model, _ = _split_annotated(fields[0].field_info.annotation)
        return _field_marker_configs(_model_fields(model, False), marker_type)

    configs = {
        field.alias: _marker_config(_param_metadata(field.field_info), marker_type)
        for field in fields
    }
    return {key: config for key, config in configs.items() if config is not None}


def _field_marker_configs(
    fields: dict[str, tuple[Any, tuple[Any, ...]]] | None,
    marker_type: type[BaseModel],
) -> dict[str, dict[str, Any]]:
    configs = {
        key: _marker_config(metadata, marker_type)
        for key, (_, metadata) in (fields or {}).items()
    }
    return {key: config for key, config in configs.items() if config is not None}


def _row_marker_configs(
    tp: Any, marker_type: type[BaseModel], seen: set[Any]
) -> dict[str, dict[str, Any]]:
    """Marker config per field of the row type(s) reachable from `tp`.

    Looks through aliases, unions and containers (`list[Row]`, `Row | None`,
    ...) for model-like classes. A class whose fields carry markers is a row.
    One that doesn't, such as a `{"data": list[Row], "total": int}` envelope, is
    searched through its own fields instead.
    """
    if isinstance(tp, TypeAliasType):
        return _row_marker_configs(tp.__value__, marker_type, seen)

    origin = get_origin(tp)
    if origin is Literal:
        return {}
    if origin is not None:
        configs: dict[str, dict[str, Any]] = {}
        for arg in get_args(tp):
            configs.update(_row_marker_configs(arg, marker_type, seen))
        return configs

    fields = _model_fields(tp, True)
    if fields is None or tp in seen:
        return {}
    seen.add(tp)

    if own := _field_marker_configs(fields, marker_type):
        return own

    configs = {}
    for annotation, _ in fields.values():
        configs.update(_row_marker_configs(annotation, marker_type, seen))
    return configs
