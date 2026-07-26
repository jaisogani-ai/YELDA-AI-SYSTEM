"""E3 — Case linkage engine.

NODES ARE CASES. NEVER PEOPLE. There is no function in this module that accepts
a person identifier, and none that returns one.

Only two algorithms are exposed, both chosen because their output is explainable
to a court rather than because they score well:

  * shortest_path   — the specific chain of cases connecting A to B, with the
                      justification sentence on every edge
  * communities     — label propagation, which yields a membership list a human
                      can read, rather than an embedding a human cannot

Deliberately absent: link prediction, centrality-as-suspicion, and anything that
would rank a case by how "central" it is. Commercial CDR and tower-dump link
tools already exist in Indian policing. The contribution here is not the graph —
it is that every edge carries the sentence that justifies it and every path is
reproducible.

NetworkX over Postgres rather than Neo4j: at 10k cases and ~14k edges the graph
fits in memory in single-digit megabytes and traversal is sub-millisecond.
See DECISIONS.md D-04.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Edge:
    fir_a: str
    fir_b: str
    basis: str
    weight: float
    explanation: str


class CaseGraph:
    """In-memory undirected graph over FIR ids.

    Built once per request from the read-only connection. No mutation path.
    """

    def __init__(self, adjacency: dict[int, list[tuple[int, dict]]], meta: dict[int, dict]):
        self._adj = adjacency
        self._meta = meta

    @classmethod
    def load(cls, conn, station_id: int | None = None, limit: int = 20_000) -> "CaseGraph":
        sql = """
            SELECT l.fir_a_id, l.fir_b_id, l.basis, l.weight, l.explanation
            FROM fir_link l
            JOIN fir fa ON fa.id = l.fir_a_id
            JOIN fir fb ON fb.id = l.fir_b_id
        """
        params: list = []
        if station_id is not None:
            sql += " WHERE fa.station_id = ? OR fb.station_id = ?"
            params += [station_id, station_id]
        sql += " LIMIT ?"
        params.append(limit)

        adjacency: dict[int, list[tuple[int, dict]]] = defaultdict(list)
        node_ids: set[int] = set()
        for r in conn.execute(sql, params).fetchall():
            a, b = r["fir_a_id"], r["fir_b_id"]
            payload = {"basis": r["basis"], "weight": r["weight"],
                       "explanation": r["explanation"]}
            adjacency[a].append((b, payload))
            adjacency[b].append((a, payload))
            node_ids |= {a, b}

        meta: dict[int, dict] = {}
        if node_ids:
            ids = list(node_ids)
            for chunk_start in range(0, len(ids), 900):
                chunk = ids[chunk_start:chunk_start + 900]
                q = ",".join("?" * len(chunk))
                for r in conn.execute(
                    f"""SELECT f.id, f.fir_number, f.registered_at, f.status, f.mo_tags,
                               st.name AS station, st.name_kn AS station_kn
                        FROM fir f JOIN station st ON st.id = f.station_id
                        WHERE f.id IN ({q})""",
                    chunk,
                ).fetchall():
                    meta[r["id"]] = dict(r)
        return cls(adjacency, meta)

    # -- basics ----------------------------------------------------------

    @property
    def node_count(self) -> int:
        return len(self._meta)

    @property
    def edge_count(self) -> int:
        return sum(len(v) for v in self._adj.values()) // 2

    def label(self, fir_id: int) -> str:
        m = self._meta.get(fir_id)
        return m["fir_number"] if m else str(fir_id)

    def neighbours(self, fir_id: int) -> list[dict]:
        out = []
        for other, payload in self._adj.get(fir_id, []):
            m = self._meta.get(other, {})
            out.append({
                "fir_id": other,
                "fir_number": m.get("fir_number"),
                "station": m.get("station"),
                "registered_at": m.get("registered_at"),
                "status": m.get("status"),
                **payload,
            })
        return sorted(out, key=lambda d: -d["weight"])

    # -- explainable traversal -------------------------------------------

    def shortest_path(self, source: int, target: int, max_hops: int = 6) -> dict:
        """Breadth-first, so the returned chain is the shortest one that exists.

        Every hop carries the edge's own justification sentence, so the path can
        be read aloud in a briefing without reference to the algorithm.
        """
        if source == target:
            return {"found": True, "hops": 0, "path": [], "nodes": [self._node(source)]}
        if source not in self._adj:
            return {"found": False, "reason": f"{self.label(source)} has no recorded links."}

        prev: dict[int, tuple[int, dict]] = {}
        seen = {source}
        queue = deque([(source, 0)])
        while queue:
            node, depth = queue.popleft()
            if depth >= max_hops:
                continue
            for other, payload in self._adj.get(node, []):
                if other in seen:
                    continue
                seen.add(other)
                prev[other] = (node, payload)
                if other == target:
                    return self._reconstruct(source, target, prev)
                queue.append((other, depth + 1))
        return {
            "found": False,
            "reason": (
                f"No chain of recorded links connects {self.label(source)} to "
                f"{self.label(target)} within {max_hops} hops."
            ),
        }

    def _node(self, fir_id: int) -> dict:
        m = self._meta.get(fir_id, {})
        return {
            "fir_id": fir_id,
            "fir_number": m.get("fir_number"),
            "station": m.get("station"),
            "station_kn": m.get("station_kn"),
            "registered_at": m.get("registered_at"),
            "status": m.get("status"),
        }

    def _reconstruct(self, source: int, target: int, prev: dict) -> dict:
        chain, cursor = [], target
        while cursor != source:
            parent, payload = prev[cursor]
            chain.append(Edge(
                fir_a=self.label(parent),
                fir_b=self.label(cursor),
                basis=payload["basis"],
                weight=payload["weight"],
                explanation=payload["explanation"],
            ))
            cursor = parent
        chain.reverse()

        nodes, cursor = [target], target
        while cursor != source:
            cursor = prev[cursor][0]
            nodes.append(cursor)
        nodes.reverse()

        return {
            "found": True,
            "hops": len(chain),
            "path": [e.__dict__ for e in chain],
            "nodes": [self._node(n) for n in nodes],
            "narrative": " → ".join(self.label(n) for n in nodes),
            "disclaimer": (
                "Cases are linked by shared modus operandi within a time and "
                "place window. A link does not assert that the same person "
                "committed both offences."
            ),
        }

    def ego(self, fir_id: int, depth: int = 2, cap: int = 300) -> dict:
        """Neighbourhood subgraph for the Linkage Canvas.

        Capped so the canvas stays at 60fps; the cap is reported rather than
        silently applied.
        """
        seen = {fir_id}
        frontier = [fir_id]
        for _ in range(depth):
            nxt = []
            for node in frontier:
                for other, _payload in self._adj.get(node, []):
                    if other not in seen and len(seen) < cap:
                        seen.add(other)
                        nxt.append(other)
            frontier = nxt
            if len(seen) >= cap:
                break

        edges = []
        emitted = set()
        for node in seen:
            for other, payload in self._adj.get(node, []):
                if other not in seen:
                    continue
                key = (min(node, other), max(node, other))
                if key in emitted:
                    continue
                emitted.add(key)
                edges.append({
                    "source": self.label(key[0]),
                    "target": self.label(key[1]),
                    "source_id": key[0],
                    "target_id": key[1],
                    **payload,
                })

        return {
            "root": self._node(fir_id),
            "nodes": [self._node(n) for n in seen],
            "edges": edges,
            "node_cap": cap,
            "cap_applied": len(seen) >= cap,
            "data_source": "synthetic",
        }

    def communities(self, max_iterations: int = 12) -> list[dict]:
        """Label propagation.

        Chosen over modularity optimisation because the output is a membership
        list an officer can read and check, and because it is deterministic
        given a fixed node order — the same data produces the same clusters,
        which matters when the output may be cited.
        """
        labels = {n: n for n in self._meta}
        order = sorted(self._meta)
        for _ in range(max_iterations):
            changed = False
            for node in order:
                neigh = self._adj.get(node, [])
                if not neigh:
                    continue
                tally: dict[int, float] = defaultdict(float)
                for other, payload in neigh:
                    tally[labels[other]] += payload["weight"]
                best = max(tally.items(), key=lambda kv: (kv[1], -kv[0]))[0]
                if labels[node] != best:
                    labels[node] = best
                    changed = True
            if not changed:
                break

        groups: dict[int, list[int]] = defaultdict(list)
        for node, label in labels.items():
            groups[label].append(node)

        out = []
        for label, members in groups.items():
            if len(members) < 3:
                continue
            stations: dict[str, int] = defaultdict(int)
            tags: dict[str, int] = defaultdict(int)
            for m in members:
                meta = self._meta.get(m, {})
                stations[meta.get("station", "?")] += 1
                for t in (meta.get("mo_tags") or "").split(","):
                    if t:
                        tags[t] += 1
            top_tags = sorted(tags.items(), key=lambda kv: -kv[1])[:3]
            top_station = max(stations.items(), key=lambda kv: kv[1])[0]
            out.append({
                "cluster_id": f"C-{label}",
                "size": len(members),
                "members": [self.label(m) for m in sorted(members)][:40],
                "members_truncated": len(members) > 40,
                "dominant_station": top_station,
                "shared_markers": [t for t, _ in top_tags],
                "explanation": (
                    f"{len(members)} cases, mostly at {top_station}, sharing "
                    f"{', '.join(t for t, _ in top_tags) or 'no dominant marker'}."
                ),
            })
        return sorted(out, key=lambda c: -c["size"])
