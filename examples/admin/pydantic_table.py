# SPDX-FileCopyrightText: 2026 OpenAdmin
#
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from openadmin import spec
from openadmin.fastapi import (
    AdminPage,
    PageDep,
    SearchDep,
    TableColumn,
    reference,
)

from ..lib import models
from ..lib.database import AsyncSessionDep

page = AdminPage(
    "Pydantic table",
    icon="table",
    description="Table columns declared with TableColumn annotations on a row model",
)

BOOK_COVER_URL = "https://img.magnific.com/free-photo/beautiful-tropical-beach-sea-ocean-with-white-cloud-blue-sky-copyspace_74190-8663.jpg?semt=ais_hybrid&w=740&q=80"


@page.action("Upload cover", is_hidden=True)
async def upload_cover(id: int, cover: UploadFile) -> spec.Action:
    return f"File uploaded {cover.filename} {id=}"


class BookRow(BaseModel):
    id: Annotated[int, TableColumn(label="ID", icon="hash", color="slate")]
    cover: Annotated[
        str,
        TableColumn(style="image", label="Cover", icon="image", color="sky"),
    ]
    title: Annotated[str, TableColumn(label="Title", icon="book-text", color="blue")]
    author: Annotated[str, TableColumn(label="Author", icon="user-pen", color="violet")]
    published_year: Annotated[
        int | None,
        TableColumn(label="Published Year", icon="puzzle", color="blue"),
    ]
    status: Annotated[
        Literal["Published", "Draft"],
        TableColumn(style="badge", label="Status", icon="badge-check", color="emerald"),
    ]
    reference: Annotated[
        str,
        TableColumn(
            style="link", label="Reference", icon="external-link", color="indigo"
        ),
    ]
    attachment: Annotated[
        str,
        TableColumn(style="file", label="Attachment", icon="file", color="amber"),
    ]

    # Special row keys aren't columns. They can't be field names, so they are
    # only renamed when the row is serialized.
    values: dict[str, spec.ValueConfigValue] = Field(
        default_factory=dict, serialization_alias="__values__"
    )
    actions: list[spec.ActionConfig] = Field(
        default_factory=list, serialization_alias="__actions__"
    )


@page.table(
    "All Books",
    description="Browse all books with search and pagination",
    icon="book",
    color="blue",
)
async def get_all_books(
    session: AsyncSessionDep, pagination: PageDep, search: SearchDep
) -> list[BookRow]:
    stmt = (
        select(models.Book, models.Author)
        .join(models.Author, models.Author.id == models.Book.author_id)
        .offset((pagination.page - 1) * pagination.per_page)
        .limit(pagination.per_page)
    )
    if search:
        stmt = stmt.where(models.Book.title.ilike(f"%{search}%"))
    result = await session.execute(stmt)
    return [
        BookRow(
            id=book.id,
            cover=BOOK_COVER_URL,
            title=book.title,
            author=f"{author.first_name} {author.last_name}",
            published_year=book.published_year,
            status="Published" if book.published_year else "Draft",
            reference=f"https://www.google.com/search?tbm=bks&q={quote(book.title)}",
            attachment=BOOK_COVER_URL,
            values={
                "reference": {"label": "Link to the book"},
                "attachment": {"label": "Book in pdf"},
            },
            actions=[{"reference": reference(upload_cover), "params": {"id": book.id}}],
        )
        for book, author in result.all()
    ]


class AuthorRow(BaseModel):
    author: Annotated[str, TableColumn(label="Author", icon="user-pen", color="violet")]
    book_count: Annotated[
        int, TableColumn(label="Book Count", icon="book-copy", color="blue")
    ]


@page.table(
    "Books by Author",
    description="Number of books per author",
    icon="users-round",
    color="violet",
)
async def get_books_by_author(
    session: AsyncSessionDep, pagination: PageDep
) -> list[AuthorRow]:
    stmt = (
        select(models.Author, func.count(models.Book.id).label("book_count"))
        .join(models.Book, models.Book.author_id == models.Author.id)
        .group_by(models.Author.id)
        .order_by(func.count(models.Book.id).desc())
        .offset((pagination.page - 1) * pagination.per_page)
        .limit(pagination.per_page)
    )
    result = await session.execute(stmt)
    return [
        AuthorRow(
            author=f"{author.first_name} {author.last_name}",
            book_count=book_count,
        )
        for author, book_count in result.all()
    ]
