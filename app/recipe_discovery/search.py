"""Read-only search and retrieval over the local Mise recipe index."""
from __future__ import annotations
import json, os, re, sqlite3
from pathlib import Path
from typing import Any
from .indexer import DEFAULT_INDEX_PATH

def index_path() -> Path:
    return Path(os.getenv("MISE_RECIPE_INDEX_PATH") or DEFAULT_INDEX_PATH).expanduser().resolve()

def _connect():
    path=index_path()
    if not path.is_file():
        raise FileNotFoundError(f"Recipe index not found at {path}. Build it with: python -m app.recipe_discovery.indexer --rebuild")
    conn=sqlite3.connect(f"file:{path.as_posix()}?mode=ro",uri=True,timeout=5)
    conn.row_factory=sqlite3.Row
    return conn

def _fts_query(q: str) -> str:
    # Quote each token and prefix-match it; user text is never interpolated as raw FTS syntax.
    tokens=re.findall(r"[\w'-]+",q,flags=re.UNICODE)
    return " AND ".join('"' + token.replace('"','""') + '"*' for token in tokens[:12])

def _summary(row):
    quality=json.loads(row["quality_json"] or "{}")
    return {
        "recipe_id":row["recipe_id"], "title":row["title"],
        "cuisine":row["cuisine"] or "Unknown", "diet":row["diet"] or "Unknown",
        "source":row["source"], "is_content_complete":bool(row["is_content_complete"]),
        "quality_flags":quality.get("flags",[]),
        "ingredients_preview":(row["ingredients_text"] or "")[:260],
        "instructions_preview":(row["instructions_text"] or "")[:180],
    }

def search_recipes(query="", cuisine="all", diet="all", page=1, page_size=12, complete_only=False):
    page=max(1,int(page)); page_size=max(1,min(48,int(page_size)))
    query=(query or "").strip()[:160]
    cuisine=(cuisine or "all").strip()
    diet=(diet or "all").strip()
    where=[]; params=[]
    if cuisine.casefold() not in ("all","unknown"):
        where.append("cuisine = ? COLLATE NOCASE"); params.append(cuisine)
    elif cuisine.casefold()=="unknown":
        where.append("(cuisine = '' OR cuisine = 'Unknown')")
    if diet.casefold() not in ("all","unknown"):
        where.append("diet = ? COLLATE NOCASE"); params.append(diet)
    elif diet.casefold()=="unknown":
        where.append("(diet = '' OR diet = 'Unknown')")
    if complete_only: where.append("is_content_complete=1")
    conn=_connect()
    try:
        fts=True
        try: conn.execute("SELECT recipe_id FROM recipes_fts LIMIT 1").fetchone()
        except sqlite3.OperationalError: fts=False
        if query and fts and _fts_query(query):
            sql="SELECT r.* FROM recipes_fts f JOIN recipes r ON r.recipe_id=f.recipe_id WHERE recipes_fts MATCH ?"
            p=[_fts_query(query)]
            fts_where=[w.replace("cuisine =", "r.cuisine =").replace("diet =", "r.diet =").replace("is_content_complete", "r.is_content_complete") for w in where]
            if fts_where: sql+=" AND "+" AND ".join(fts_where); p.extend(params)
            count_sql="SELECT COUNT(*) FROM ("+sql+")"
            total=conn.execute(count_sql,p).fetchone()[0]
            sql+=" ORDER BY bm25(recipes_fts), r.title COLLATE NOCASE LIMIT ? OFFSET ?"
            rows=conn.execute(sql,p+[page_size,(page-1)*page_size]).fetchall()
        else:
            if query:
                terms=[f"%{t}%" for t in re.findall(r"[\w'-]+",query)[:8]]
                text_clause="("+" OR ".join("(title LIKE ? OR ingredients_text LIKE ? OR instructions_text LIKE ?)" for _ in terms)+")"
                where.append(text_clause)
                for t in terms: params.extend([t,t,t])
            clause=(" WHERE "+" AND ".join(where)) if where else ""
            total=conn.execute("SELECT COUNT(*) FROM recipes"+clause,params).fetchone()[0]
            rows=conn.execute("SELECT * FROM recipes"+clause+" ORDER BY title COLLATE NOCASE LIMIT ? OFFSET ?",params+[page_size,(page-1)*page_size]).fetchall()
        cuisines=[r[0] for r in conn.execute("SELECT DISTINCT cuisine FROM recipes WHERE TRIM(cuisine)<>'' AND LOWER(cuisine)<>'unknown' ORDER BY cuisine COLLATE NOCASE LIMIT 100")]
        diets=[r[0] for r in conn.execute("SELECT DISTINCT diet FROM recipes WHERE TRIM(diet)<>'' AND LOWER(diet)<>'unknown' ORDER BY diet COLLATE NOCASE LIMIT 100")]
        return {"items":[_summary(r) for r in rows],"total":total,"page":page,"page_size":page_size,"pages":(total+page_size-1)//page_size,"query":query,"filters":{"cuisines":cuisines,"diets":diets},"search_mode":"fts5" if fts else "sqlite_like"}
    finally: conn.close()

def get_recipe(recipe_id: str) -> dict[str,Any] | None:
    conn=_connect()
    try:
        row=conn.execute("SELECT * FROM recipes WHERE recipe_id=?",(recipe_id,)).fetchone()
        if not row: return None
        original=json.loads(row["original_json"])
        return {"recipe_id":row["recipe_id"],"title":row["title"],"cuisine":row["cuisine"] or "Unknown",
                "diet":row["diet"] or "Unknown","source":row["source"],
                "ingredients_text":row["ingredients_text"],"instructions_text":row["instructions_text"],
                "is_content_complete":bool(row["is_content_complete"]),
                "quality":json.loads(row["quality_json"] or "{}"),"original":original}
    finally: conn.close()
