"""Deterministic report rendering; no model-generated link targets."""
import re
from app.schemas import Claim, Evidence, ReportOutline


def plain(text: str) -> str:
    # Escape Markdown markup and HTML delimiters from untrusted text.
    text = ' '.join(text.split())
    text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    return re.sub(r'([\\`*_{}\[\]()#+.!|~])', r'\\\1', text)


def render_report(claims: list[Claim], evidence: dict[str, Evidence],
                  outline: ReportOutline, status: str, gaps: list[str]) -> str:
    by_id = {c.claim_id: c for c in claims}
    ordered = outline.ordered_claim_ids
    summary = outline.summary_claim_ids
    if len(ordered) != len(by_id) or set(ordered) != set(by_id) or not set(summary) <= set(by_id) or len(set(summary)) != len(summary):
        ordered = list(by_id)
        summary = ordered[:5]
    sources = {}

    def line(cid):
        claim = by_id[cid]
        numbers = []
        for ref in claim.references:
            record = evidence[ref.evidence_id]
            if ref.quote not in record.text:
                raise ValueError('Claim evidence no longer matches')
            number, _ = sources.setdefault(record.source_id, (len(sources) + 1, record))
            if number not in numbers:
                numbers.append(number)
        citations = ' '.join(f'[{n}](#source-{n})' for n in numbers)
        return f'- {plain(claim.statement)} {citations}'

    lines = [f'**Research status: {status.upper()}**', '',
             'Reviewer assessment, not a guarantee of factual accuracy.', '',
             '## Executive summary', '']
    lines += [line(cid) for cid in summary] or ['No approved claims available.']
    lines += ['', '## Detailed findings', '']
    lines += [line(cid) for cid in ordered] or ['No approved claims available.']
    lines += ['', '## Limitations and uncertainties', '']
    lines += [f'- {plain(g)}' for g in gaps] or ['No material gaps identified by the latest review.']
    lines += ['', '## Sources', '']
    for number, record in sources.values():
        # Angle-bracket link destination protects parentheses in actual URLs.
        lines.append(f'<a id="source-{number}"></a>')
        lines.append(f'{number}. [{plain(record.title)}](<{record.url}>)')
    return '\n'.join(lines) + '\n'
