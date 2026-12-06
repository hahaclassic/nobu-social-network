from sqlalchemy import Select, Table, delete, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from domain.service.paging import PaginationWindow


def paginate(
    window: PaginationWindow,
    stmt: Select,
    table: Table,
    ascending: bool = False,
) -> Select:
    created_at, item_id = table.c.created_at, table.c.id
    if window.after:
        key = tuple_(created_at, item_id)
        stmt = stmt.where(
            key > window.after if ascending else key < window.after
        )
    order = (
        (created_at, item_id)
        if ascending
        else (created_at.desc(), item_id.desc())
    )
    return stmt.order_by(*order).limit(window.limit + 1)


async def toggle(
    db: AsyncSession, table: Table, values: dict, enabled: bool
) -> bool:
    if enabled:
        stmt = insert(table).values(**values).on_conflict_do_nothing()
    else:
        stmt = delete(table).filter_by(**values)

    result = await db.execute(stmt)
    return result.rowcount > 0
