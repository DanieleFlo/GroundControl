"""State-filtered Todo search. Filter both channels before ranking or paging."""

import json
import os
import re

from groundcontrol.ir.todos import States, migrate_legacy_plan

# In a combined search, meaning adds only the closest texts: every text resembles the query a little.
_CLOSEST = 10


def todo_vectors_path(store):
    return store.folder / "vectors.sqlite3"


def todo_texts(store) -> list[str]:
    """Return every text of a Todo that a search compares."""
    with store.session() as db:
        return [row["content"] for row in db.execute("SELECT content FROM chunks")]


def _rank(channels):
    scores = {}
    matches = {}
    for channel in channels:
        seen = set()
        for row in channel:
            key = row["id"]
            if key not in seen:
                seen.add(key)
                scores[key] = scores.get(key, 0) + 1 / (60 + len(seen))
                matches.setdefault(key, row)
    for key in sorted(scores, key=lambda k: (-scores[k], k)):
        hit = matches[key]
        yield key, dict(score=scores[key], snippet=hit["content"][:320], anchor=hit["anchor"])


def _plan_summary(plan_json: str | None) -> dict:
    """Compute compact task completion metrics for a Todo list row."""
    if not plan_json:
        return {"has_plan": False, "done_tasks": 0, "total_tasks": 0, "progress_pct": 0}
    from groundcontrol.services.todos import plan_progress

    progress = plan_progress(migrate_legacy_plan(json.loads(plan_json)))
    return {
        "has_plan": True,
        "done_tasks": progress["status_counts"].get("done", 0),
        "total_tasks": progress["total_tasks"],
        "progress_pct": progress["progress_pct"],
    }


def find_todos(store, rag, query="", states=None, mode="hybrid", limit=50, offset=0):
    states = states or States
    if (
        set(states) - set(States)
        or mode not in ("lexical", "hybrid", "semantic")
        or limit < 1
        or offset < 0
    ):
        raise ValueError("Invalid state, mode or pagination")
    query = query.strip()
    exact_id = bool(re.fullmatch(r"TD-\d+", query.upper()))
    reason = ""
    where = "state IN (" + ",".join("?" for _ in states) + ")"
    with store.session() as db:
        db.execute("BEGIN")
        metadata = db.execute(
            f"""SELECT id,state,updated AS updated_at,
            json_extract(body,'$.created_at') AS created_at,
            json_extract(body,'$.title') AS title, json_extract(body,'$.revision') AS revision,
            json_extract(body,'$.plan') AS plan_json,
            (SELECT count(*) FROM json_each(body,'$.blocks') WHERE json_extract(value,'$.path')!='') AS files
            FROM records WHERE {where} ORDER BY updated DESC,id""",
            states,
        )
        items = {}
        for r in metadata:
            entry = dict(r)
            plan_json = entry.pop("plan_json", None)
            entry["created_at"] = entry["created_at"] or entry["updated_at"]
            entry.update(_plan_summary(plan_json))
            entry.update(entity_type="todo", kind=entry["state"], policy="local")
            items[entry["id"]] = entry
        sql = f"SELECT chunks.* FROM chunks JOIN records ON records.id=chunks.id WHERE {where}"
        terms = re.findall(r"\w+", query)[:64] if not exact_id else []
        pattern = " OR ".join(f'"{term}"*' for term in terms)
        lexical = (
            db.execute(
                sql + " AND chunks MATCH ? ORDER BY rank,chunks.rowid", [*states, pattern]
            ).fetchall()
            if terms
            else []
        )
        semantic = (
            db.execute(sql + " ORDER BY chunks.rowid", states).fetchall()
            if query and not exact_id and mode != "lexical"
            else []
        )
    channels = [lexical]
    if semantic:
        try:
            if not rag.provider.private and os.environ.get("GROUNDCONTROL_TODO_EMBEDDINGS") != "1":
                raise ValueError("Todo embeddings require GROUNDCONTROL_TODO_EMBEDDINGS=1.")
            texts = [row["content"] for row in semantic]
            closest = len(texts) if mode == "semantic" else _CLOSEST
            order, reason = rag.text_vectors(todo_vectors_path(store)).rank(query, texts, limit=closest)
            vectors = [semantic[position] for position in order]
            channels = [vectors] if mode == "semantic" else [lexical, vectors]
        except Exception as exc:
            mode, reason = "lexical", str(exc)
    if query:
        hits = [
            dict(
                **items[k],
                **details,
                match_engine=mode,
            )
            for k, details in _rank(channels)
        ]
        if exact_id:
            hits = [items[query.upper()]] if query.upper() in items else []
    else:
        hits = list(items.values())
    return dict(
        count=len(hits), items=hits[offset : offset + limit], mode=mode, fallback_reason=reason
    )
