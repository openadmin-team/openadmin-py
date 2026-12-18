# SPDX-FileCopyrightText: 2026 OpenAdmin
#
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, GetCoreSchemaHandler
from pydantic_core import CoreSchema

from openadmin import spec


class TableColumn(BaseModel):
    model_config = ConfigDict(frozen=True)

    style: spec.ColumnStyle | None = None
    label: str | None = None
    icon: spec.Icon | None = None
    color: spec.Color | None = None

    @classmethod
    def __get_pydantic_core_schema__(
        _cls, source: Any, handler: GetCoreSchemaHandler
    ) -> CoreSchema:
        return handler(source)


class FormField(BaseModel):
    model_config = ConfigDict(frozen=True)

    reference: str | None = None
    reference_field: str | None = None
    icon: spec.Icon | None = None
    color: spec.Color | None = None
    style: spec.FieldStyle | None = None

    @classmethod
    def __get_pydantic_core_schema__(
        _cls, source: Any, handler: GetCoreSchemaHandler
    ) -> CoreSchema:
        return handler(source)


type TableActions = Annotated[
    list[spec.ActionConfig],
    Field(default_factory=list, serialization_alias="__actions__"),
]
type TableValues = Annotated[
    dict[str, spec.ValueConfigValue],
    Field(default_factory=dict, serialization_alias="__values__"),
]
