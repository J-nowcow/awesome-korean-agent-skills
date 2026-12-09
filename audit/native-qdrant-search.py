#!/usr/bin/env python3
"""Replay the pinned Qdrant connector against synthetic vectors in local memory."""
import argparse
import json
from pathlib import Path

from offline_python import IMAGE, build_wheel_runtime, run_fixture

LOCK = Path(__file__).with_name("fixtures") / "qdrant-wheels.json"
SOURCE_HASHES = {
    "qdrant.py": "b93873994735392d2ba2290108bb87f9f86e3ed930ec3696b6ec451a224744df",
    "settings.py": "c39876b7c174faf377dfc8c759a7790dee3c5d54d3752641a736f7f0e2a3ae72",
    "embeddings/base.py": "5ee467221c189e40c7b22e9d54157a43f51f7a3490aab9f3c9a6675cf19463b4",
    "embeddings/types.py": "86e96eed5b4dfdde4b66dcc75071379c4b3d4a189e81711838b58c203a0a9f27",
}
DRIVER = r"""import asyncio
import json
import os
from pathlib import Path
import sys

status = Path('/proc/self/status').read_text()
isolated = (os.getuid() == 65534 and len(Path('/proc/net/route').read_text().splitlines()) == 1
            and 'CapEff:\t0000000000000000' in status and 'NoNewPrivs:\t1' in status
            and not Path('/var/run/docker.sock').exists() and set(os.environ) <= {'HOME', 'LC_CTYPE'})
assert isolated
os.environ['OPENBLAS_NUM_THREADS'] = '1'
sys.path.insert(0, str(Path.cwd()))
from mcp_server_qdrant.embeddings.base import EmbeddingProvider
from mcp_server_qdrant.qdrant import QdrantConnector, Entry

query = 'kiln timer'
notes = {
    'Kiln timer is set to 12 minutes.': [1.0, 0.0, 0.0],
    'Inventory count is three.': [0.0, 1.0, 0.0],
    'The studio opens on Thursday.': [0.0, 0.0, 1.0],
    'Unrelated project timer is 20 minutes.': [1.0, 0.0, 0.0],
}

class FixedVectors(EmbeddingProvider):
    async def embed_documents(self, documents):
        return [notes[document] for document in documents]
    async def embed_query(self, text):
        assert text == query
        return [1.0, 0.0, 0.0]
    def get_vector_name(self):
        return 'fixture'
    def get_vector_size(self):
        return 3

async def practice():
    connector = QdrantConnector(':memory:', None, None, FixedVectors())
    search = connector.search
    for i, note in enumerate(notes):
        collection = 'practice' if i < 3 else 'unrelated'
        await connector.store(Entry(content=note, metadata={'collection': collection}), collection_name=collection)
    baseline = await search(query, collection_name='unrelated', limit=1)
    found = await search(query, collection_name='practice', limit=1)
    missing = await search(query, collection_name='missing', limit=1)
    names = sorted(await connector.get_collection_names())
    checks = {
        'practiceDocumentFound': [row.content for row in found] == ['Kiln timer is set to 12 minutes.'],
        'resultMetadataMatchesCollection': [row.metadata for row in found] == [{'collection': 'practice'}],
        'sameVectorButOtherCollectionExcluded': [row.content for row in baseline] == ['Unrelated project timer is 20 minutes.'],
        'missingCollectionStaysEmpty': not missing and names == ['practice', 'unrelated'],
    }
    result = {'isolated': isolated, 'python': sys.version, 'checks': checks, 'pass': all(checks.values()),
              'modes': {
                  'baseline': {'output': json.dumps([row.model_dump() for row in baseline], indent=2)},
                  'guided': {'output': json.dumps([row.model_dump() for row in found], indent=2)},
              }, 'limits': 'The client uses in-memory storage and deterministic embeddings. No MCP handshake, network, provider model or persistent write.'}
    print(json.dumps(result))
    return all(checks.values())

sys.exit(not asyncio.run(practice()))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("connector", "settings", "embedding_base", "embedding_types", "wheels"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    wheel_lock = json.loads(LOCK.read_text())
    packages = [(wheel["name"], wheel["version"], wheel["filename"], wheel["sha256"])
                for wheel in wheel_lock["wheels"]]
    artifacts = {
        "mcp_server_qdrant/" + name: (file, SOURCE_HASHES[name])
        for name, file in zip(SOURCE_HASHES, (args.connector, args.settings, args.embedding_base, args.embedding_types))
    }
    outcome = run_fixture("qdrant-search", artifacts, DRIVER,
                          derived_image=build_wheel_runtime(args.wheels, packages, "qdrant-search"))
    outcome.update(baseImage=IMAGE, dependencyLockSha256=wheel_lock["lockSha256"],
                   dependencyManifest="audit/fixtures/qdrant-wheels.json")
    print(json.dumps(outcome, indent=2))
    raise SystemExit(outcome["exitCode"])


if __name__ == "__main__":
    main()
