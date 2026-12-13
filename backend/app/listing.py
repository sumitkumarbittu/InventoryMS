"""Bounded, allowlisted server-side record listing for operational workspaces."""

from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Query
from sqlalchemy import Engine, text


@dataclass(frozen=True)
class ListParams:
    page: int
    page_size: int
    q: str
    sort_by: str
    direction: Literal["asc", "desc"]
    filter: str


def parse_list_params(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 100,
    q: Annotated[str, Query(max_length=100)] = "",
    sort_by: Annotated[str, Query(max_length=40)] = "",
    direction: Literal["asc", "desc"] = "asc",
    filter: Annotated[str, Query(max_length=100)] = "",
) -> ListParams:
    return ListParams(page, page_size, q.strip(), sort_by, direction, filter)


Listing = Annotated[ListParams, Depends(parse_list_params)]


def list_records(
    engine: Engine, base_sql: str, params: ListParams, *,
    search: tuple[str, ...], sortable: tuple[str, ...],
    identity: str, filter_column: str | None = None,
) -> dict[str, object]:
    """Only source-owned identifiers enter SQL; user input is always bound."""
    if params.sort_by and params.sort_by not in sortable:
        raise HTTPException(422, "Unsupported sort field")
    if params.filter and filter_column is None:
        raise HTTPException(422, "Filtering is unavailable for this resource")
    column = params.sort_by or sortable[0]
    source = f"FROM ({base_sql}) AS listing"
    clauses: list[str] = []
    values: dict[str, object] = {"limit": params.page_size, "offset": (params.page - 1) * params.page_size}
    if params.q:
        clauses.append("(" + " OR ".join(
            f"strpos(lower(coalesce(listing.{key}::text, '')), lower(:q)) > 0"
            for key in search) + ")")
        values["q"] = params.q
    if params.filter and filter_column:
        clauses.append(f"listing.{filter_column}::text = :filter")
        values["filter"] = params.filter
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    order = f" ORDER BY listing.{column} {params.direction.upper()} NULLS LAST, listing.{identity} ASC"
    # A single statement supplies both the count and page. Lists with a second
    # filter-options query retain one repeatable-read snapshot across both.
    isolation = "REPEATABLE READ" if filter_column else "AUTOCOMMIT"
    with engine.connect().execution_options(isolation_level=isolation) as connection:
        result = connection.execute(text(
            f"WITH filtered AS (SELECT listing.* {source}{where}), "
            "counted AS (SELECT count(*) AS total FROM filtered), "
            f"page AS (SELECT listing.* FROM filtered AS listing{order} "
            "LIMIT :limit OFFSET :offset) "
            "SELECT counted.total, page.* FROM counted LEFT JOIN page ON true"
        ), values).mappings()
        records = [dict(row) for row in result]
        total = int(records[0].pop("total"))
        rows = [] if records[0][identity] is None else records
        filters = []
        if filter_column:
            filters = [str(row[0]) for row in connection.execute(text(
                f"SELECT DISTINCT listing.{filter_column} {source} "
                f"WHERE listing.{filter_column} IS NOT NULL ORDER BY listing.{filter_column}"
            ))]
    return {"success": True, "data": rows, "meta": {
        "page": params.page, "page_size": params.page_size, "total": total,
        "pages": max(1, (total + params.page_size - 1) // params.page_size),
        "filters": filters,
    }}
