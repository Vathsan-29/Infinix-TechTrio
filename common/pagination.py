"""Backward-compatible pagination helper.

When `page` query parameter is omitted, callers keep returning the old plain JSON array.
When `page` is supplied, return:
  {"items": [...], "page": p, "per_page": pp, "total": total, "total_pages": tp}
"""
import math
from flask import request


def wants_pagination() -> bool:
    return request.args.get("page") not in (None, "")


def pagination_params(default_per_page=20, max_per_page=100):
    try:
        page = max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = min(max(1, int(request.args.get("per_page", default_per_page))), max_per_page)
    except (TypeError, ValueError):
        per_page = default_per_page
    return page, per_page


def paginate_list(items, default_per_page=20):
    page, per_page = pagination_params(default_per_page)
    total = len(items)
    total_pages = max(1, math.ceil(total / per_page)) if total else 1
    page = min(page, total_pages)
    start = (page - 1) * per_page
    return {
        "items": items[start:start + per_page],
        "page": page,
        "per_page": per_page,
        "total": total,
        "total_pages": total_pages,
    }
