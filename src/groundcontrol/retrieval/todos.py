"""State-filtered Todo search. Filter both channels before ranking or paging."""

import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing

from groundcontrol.ir.todos import States, migrate_legacy_plan
from groundcontrol.retrieval.semantic import cosine_similarity


def _semantic(rows, query, provider, path):
    available, reason = provider.is_available()
    if not available:
        raise ValueError(reason)
    with closing(sqlite3.connect(path)) as cache, cache:
        cache.execute("CREATE TABLE IF NOT EXISTS vectors(key TEXT PRIMARY KEY, data TEXT)")
        prefix = f"{provider.model_name}/{provider.dimensions}/"
        keys = [hashlib.sha256((prefix + r["content"]).encode()).hexdigest() for r in rows]
        vectors = {k: json.loads(v) for k, v in cache.execute("SELECT key,data FROM vectors")}
        missing = {k: r["content"] for k, r in zip(keys, rows, strict=True) if k not in vectors}
        q, *new = provider.embed_texts([query, *missing.values()])
        for k, v in zip(missing, new, strict=True):
            vectors[k] = v
            cache.execute("INSERT OR REPLACE INTO vectors VALUES (?,?)", (k, json.dumps(v)))
    scored = [(cosine_similarity(q, vectors[k]), r) for k, r in zip(keys, rows, strict=True)]
    return [r for score, r in sorted(scored, key=lambda pair: -pair[0]) if score > 0]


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
            if os.environ.get("GROUNDCONTROL_TODO_EMBEDDINGS") != "1":
                raise ValueError("Todo embeddings require GROUNDCONTROL_TODO_EMBEDDINGS=1.")
            vectors = _semantic(semantic, query, rag.provider, store.folder / "vectors.sqlite3")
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
