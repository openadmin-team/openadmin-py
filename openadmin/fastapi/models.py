# SPDX-FileCopyrightText: 2026 OpenAdmin
#
# SPDX-License-Identifier: AGPL-3.0-or-later

from pydantic import BaseModel, ConfigDict, Field

from openadmin import spec


class TableColumn(BaseModel):
    model_config = ConfigDict(frozen=True)

    style: spec.ColumnStyle | None = Field(None)
    label: str | None = Field(None)
    icon: spec.Icon | None = Field(None)
    color: spec.Color | None = Field(None)


class FormField(BaseModel):
    model_config = ConfigDict(frozen=True)

    reference: str | None = Field(None)
    reference_field: str | None = Field(None)
    icon: spec.Icon | None = Field(None)
    color: spec.Color | None = Field(None)
    style: spec.FieldStyle | None = Field(None)
