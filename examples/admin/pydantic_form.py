# SPDX-FileCopyrightText: 2026 OpenAdmin
#
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import date, datetime
from enum import Enum, StrEnum
from typing import Annotated, Literal

from fastapi import Form, UploadFile
from pydantic import BaseModel

from openadmin import spec
from openadmin.fastapi import AdminPage, FormField, reference

from ..lib import models
from ..lib.database import AsyncSessionDep
from .authors import get_all_authors

page = AdminPage(
    "Pydantic form",
    icon="square-pen",
    description="Form fields declared with FormField annotations on a model",
)


class NewBook(BaseModel):
    title: Annotated[str, FormField(icon="book-text", color="blue")]
    author_id: Annotated[
        int,
        FormField(
            reference=reference(get_all_authors),
            reference_field="id",
            icon="user-pen",
            color="violet",
        ),
    ]
    published_year: Annotated[int | None, FormField(icon="calendar", color="amber")] = (
        None
    )
    summary: Annotated[
        str | None, FormField(style="rich-text", icon="pilcrow", color="emerald")
    ] = None


@page.form(
    "Add Book",
    description="A JSON body model, with the author picked from the authors table",
    icon="book-plus",
    color="blue",
)
async def add_book(body: NewBook, session: AsyncSessionDep) -> spec.Form:
    book = models.Book(**body.model_dump())
    session.add(book)
    await session.commit()
    await session.refresh(book)
    return {"toast": f"Added book '{book.title}'"}


class Methods(Enum):
    GET = "GET"
    POST = "POST"


class MethodsStr(StrEnum):
    GET = "GET"
    POST = "POST"


class AllFields(BaseModel):
    string: Annotated[str, FormField(icon="type", color="blue")]
    integer: Annotated[int, FormField(icon="hash", color="indigo")]
    number: Annotated[float, FormField(icon="binary", color="violet")]
    datetimes: Annotated[
        list[datetime], FormField(icon="calendar-days", color="purple")
    ]
    dates: Annotated[list[date], FormField(icon="calendar", color="fuchsia")]
    boolean: Annotated[bool, FormField(icon="toggle-left", color="pink")]
    list_of_strings: Annotated[list[str], FormField(icon="list", color="rose")]
    list_of_ints: Annotated[list[int], FormField(icon="list-ordered", color="red")]
    file: Annotated[UploadFile, FormField(icon="file-up", color="orange")]
    files: Annotated[list[UploadFile], FormField(icon="files", color="amber")]
    rich_text: Annotated[
        str, FormField(icon="pilcrow", color="yellow", style="rich-text")
    ]
    literals: Annotated[
        Literal["get", "post"], FormField(icon="list-filter", color="lime")
    ]
    enum: Annotated[Methods, FormField(icon="tag", color="green")]
    str_enum: Annotated[MethodsStr, FormField(icon="tags", color="emerald")]
    list_literals: Annotated[
        list[Literal["get", "post"]], FormField(icon="list-checks", color="teal")
    ]
    list_enum: Annotated[list[Methods], FormField(icon="layers", color="cyan")]
    list_str_enum: Annotated[list[MethodsStr], FormField(icon="list-tree", color="sky")]


@page.form(
    "Test all fields",
    description="A multipart form model covering every field kind",
    icon="university",
    color="green",
)
def get_info(body: Annotated[AllFields, Form()]) -> spec.Form:
    return {
        "toast": f"All good ! {body.string=} {body.integer=} {body.number=} "
        f"{body.datetimes=} {body.dates=} {body.boolean=} {body.list_of_ints=} "
        f"{body.list_of_strings=} {body.rich_text=} {body.literals=} {body.enum=} "
        f"{body.str_enum=} {body.list_literals=} {body.list_enum=} "
        f"{body.list_str_enum=} {body.file.filename=} {len(body.files)=}"
    }
