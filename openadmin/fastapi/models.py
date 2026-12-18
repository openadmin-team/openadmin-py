# SPDX-FileCopyrightText: 2026 OpenAdmin
#
# SPDX-License-Identifier: AGPL-3.0-or-later

from pydantic import BaseModel, ConfigDict

from openadmin import spec


class TableColumn(BaseModel):
    model_config = ConfigDict(frozen=True)

    style: spec.ColumnStyle | None = None
    label: str | None = None
    icon: spec.Icon | None = None
    color: spec.Color | None = None


class FormField(BaseModel):
    model_config = ConfigDict(frozen=True)

    reference: str | None = None
    reference_field: str | None = None
    icon: spec.Icon | None = None
    color: spec.Color | None = None
    style: spec.FieldStyle | None = None
