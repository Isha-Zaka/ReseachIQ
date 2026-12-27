"""Run-local evidence capture and deterministic reference validation."""
import hashlib
import re
from datetime import datetime, timezone
from threading import Lock
from urllib.parse import urlsplit, urlunsplit

from app.schemas import Claim, Evidence, WorkerFinding, WorkerOutput

MAX_EVIDENCE_CHARS = 6000


def source_url(url: str) -> str:
    # Conservative normalization: preserve path and query, remove fragment.
    if any(c.isspace() or c in '<>\\' for c in url):
        raise ValueError("Unsafe URL characters")
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password:
        raise ValueError("Expected a public HTTP(S) URL")
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path or "/", parts.query, ""))


def stable_id(prefix: str, *parts: str) -> str:
    return prefix + hashlib.sha256("\0".join(parts).encode()).hexdigest()[:24]


class EvidenceRegistry:
    def __init__(self, collector: str, known_urls=()):
        self.collector = collector
        self._records: dict[str, Evidence] = {}
        self._known_urls = set(known_urls)
        self._lock = Lock()
        self._notes: list[str] = []

    def add(self, url: str, title: str, text: str, kind: str) -> Evidence:
        url = source_url(url)
        if not text.strip():
            raise ValueError("Empty evidence")
        truncated = len(text) > MAX_EVIDENCE_CHARS
        text = text[:MAX_EVIDENCE_CHARS]
        sid = stable_id("S-", url)
        eid = stable_id("E-", sid, kind, text)
        evidence = Evidence(evidence_id=eid, source_id=sid, url=url,
                            title=title or url, text=text, kind=kind,
                            retrieved_at=datetime.now(timezone.utc).isoformat(),
                            collector=self.collector, truncated=truncated)
        with self._lock:
            self._known_urls.add(url)
            return self._records.setdefault(eid, evidence)

    def knows(self, url: str) -> bool:
        with self._lock:
            return source_url(url) in self._known_urls

    def note(self, text: str):
        with self._lock:
            self._notes.append(text)

    def notes(self):
        with self._lock:
            return list(self._notes)

    def snapshot(self) -> list[Evidence]:
        with self._lock:
            return sorted(self._records.values(), key=lambda e: e.evidence_id)


def validate_worker_output(task_id: int, title: str, output: WorkerOutput,
                           records: list[Evidence]) -> WorkerFinding:
    evidence = {e.evidence_id: e for e in records}
    claims = []
    issues = list(output.unanswered_questions)
    for index, draft in enumerate(output.claims, 1):
        # A reference must exist and contain the exact quoted excerpt.
        valid = all(ref.evidence_id in evidence and ref.quote.strip()
                    and ref.quote in evidence[ref.evidence_id].text
                    for ref in draft.references)
        if not valid or not draft.statement.strip() or re.search(r'https?://|www\.', draft.statement, re.I):
            issues.append(f"Draft claim {index} rejected: invalid reference or statement format.")
            continue
        claims.append(Claim(claim_id=f"C-{task_id}-{index}", task_id=task_id,
                            **draft.model_dump()))
    if not claims:
        issues.append("No citation-valid claims were returned for this task.")
    return WorkerFinding(task_id=task_id, task_title=title, claims=claims,
                         evidence=records, issues=issues)


def merge_evidence(findings: list[WorkerFinding], review_evidence=()) -> dict[str, Evidence]:
    registry = {}
    for item in sorted(findings, key=lambda f: f.task_id):
        for record in item.evidence:
            registry.setdefault(record.evidence_id, record)
    for record in review_evidence:
        registry.setdefault(record.evidence_id, record)
    return registry
