"""Optional Postgres vector store (fake asyncpg pool) and misc small modules."""
from app.retrieval.embeddings import Embedder, VectorStore, hash_key


class Pool:
    def __init__(self, fail=None):
        self.rows, self.sql, self.fail = {}, [], fail

    async def execute(self, sql, *args):
        self.sql.append(sql.split("(")[0].strip()[:40])
        if self.fail == "create" and sql.startswith("CREATE"):
            raise RuntimeError("no create")
        if self.fail == "write" and sql.startswith("INSERT"):
            raise RuntimeError("no write")
        if sql.startswith("INSERT"):
            self.rows[args[0]] = args[2]

    async def fetch(self, sql, keys):
        if self.fail == "read":
            raise RuntimeError("no read")
        return [{"key": k, "vector": self.rows[k]} for k in keys if k in self.rows]


async def test_store_roundtrip_through_postgres_and_memory_front():
    pool = Pool()
    a = VectorStore(pool)
    await a.put_many([("k1", [0.1, 0.2]), ("k2", [0.3, 0.4])], "m")
    assert pool.rows["k1"] == [0.1, 0.2] and any(s.startswith("CREATE TABLE") for s in pool.sql)
    b = VectorStore(pool)                       # fresh process: memory empty, reads from the table
    got = await b.get_many(["k1", "kX"])
    assert got == {"k1": [0.1, 0.2]} and b.memory["k1"] == [0.1, 0.2]


async def test_store_degrades_to_memory_when_db_fails():
    for mode in ("create", "write", "read"):
        s = VectorStore(Pool(fail=mode))
        await s.put_many([("k", [1.0])], "m")
        assert (await s.get_many(["k"])) == {"k": [1.0]}
    assert await VectorStore(None).get_many(["nothing"]) == {}


def test_hash_key_is_stable_and_model_scoped():
    assert hash_key("m", "t") == hash_key("m", "t") and hash_key("m", "t") != hash_key("m2", "t") and len(hash_key("m", "t")) == 40


async def test_embedder_without_key_reports_none():
    e = Embedder(None, "http://x")
    assert e.available is False and await e.embed_chunks([{"id": "a", "text": "t"}]) is None and await e.embed_query("q") is None


async def test_lifespan_without_database_url_uses_memory_and_with_bad_url_degrades():
    from types import SimpleNamespace

    from fastapi.testclient import TestClient

    from app.config import load_config
    from app.main import create_app
    from app.services.wiring import Services
    for url in (None, "postgresql://u:p@127.0.0.1:9/none"):
        cfg = load_config({"DATABASE_URL": url} if url else {}, read_dotenv=False)
        S = Services(cfg, provider=SimpleNamespace(), chain=SimpleNamespace(), universe=SimpleNamespace(status=lambda: {}))
        with TestClient(create_app(cfg, S)) as c:
            assert c.get("/healthz").status_code == 200
        assert (S.embedder.store.pool is None) == (url is None)     # pool creation is lazy: an unreachable DB never blocks start-up
