"""AI assistant: retrieval-augmented answers over the investigation dataset.

1. Retrieve the most relevant investigations with hybrid search (flame/search.py).
2. If GEMINI_API_KEY is set, ask Gemini to answer using ONLY those retrieved records.
3. Citation guardrail: every [citation] in the answer must refer to a retrieved record; others are flagged.
4. Without a key (or on any API error) return an offline, template-based summary of the retrieved records.
"""
import json
import os
import re

DEFAULT_MODEL = "gemini-2.5-flash"

SYSTEM_PROMPT = (
    "You are a spacecraft fire-safety research assistant. Answer using ONLY the NASA "
    "microgravity combustion investigation records provided. Cite investigation IDs in "
    "square brackets, e.g. [BASS-II]. Be concise (under 200 words), use bullet points, and "
    "say clearly when the records do not cover something (for example partial gravity or "
    "oxygen levels outside the tested ranges). Records with verified=false have approximate "
    "condition values."
)


def _compact(record: dict) -> dict:
    """The fields of a record worth sending to the model (keeps the prompt short)."""
    keep = ["id", "name", "hardware", "fuel_phase", "fuels", "objective", "conditions",
            "variables", "measurements", "key_findings", "verified"]
    return {k: record[k] for k in keep if k in record}


def offline_answer(question: str, hits: list[tuple[dict, float]]) -> str:
    """Template answer built from the retrieved records, used when no language model is available."""
    if not hits:
        return "No matching investigations found. Try other keywords (e.g. 'oxygen', 'smoke', 'extinguish')."
    lines = [f"**Most relevant investigations for:** _{question}_\n"]
    for r, _ in hits:
        c = r["conditions"]
        finding = r["key_findings"][0] if r["key_findings"] else r["objective"]
        lines.append(
            f"- **[{r['id']}] {r['name']}**: {r['objective']}  \n"
            f"  O2 {c['o2_pct'][0]}–{c['o2_pct'][1]}%, {c['pressure_psi'][0]}–{c['pressure_psi'][1]} psi. "
            f"Key finding: {finding}"
        )
    lines.append("\n_Offline mode: add a GEMINI_API_KEY for AI-written answers._")
    return "\n".join(lines)


def check_citations(text: str, hits: list[tuple[dict, float]]) -> list[str]:
    """Return citations in `text` that do not match any retrieved record (possible hallucinations)."""
    allowed = {r["id"].lower() for r, _ in hits}
    bad = []
    for cited in re.findall(r"\[([^\[\]]+)\]", text):
        parts = [p.strip().lower() for p in cited.split(",")]  # handles "[BASS, BASS-II]"
        bad += [p for p in parts if p and p not in allowed]
    return bad


def ai_available() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY"))


def answer(question: str, hits: list[tuple[dict, float]]) -> str:
    """Answer a question from the retrieved records; falls back to offline mode on any API problem."""
    if not ai_available() or not hits:
        return offline_answer(question, hits)
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        context = json.dumps({"records": [_compact(r) for r, _ in hits]}, indent=1)
        response = client.models.generate_content(
            model=os.environ.get("GEMINI_MODEL", DEFAULT_MODEL),
            contents=f"Context:\n{context}\n\nQuestion: {question}",
            config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, temperature=0.2),
        )
        text = response.text or ""
        if not text:
            return offline_answer(question, hits)
        unsupported = check_citations(text, hits)
        if unsupported:
            text += f"\n\n_Citation check: {', '.join(sorted(set(unsupported)))} not in retrieved sources - verify._"
        return text
    except Exception as e:  # network, quota, bad key... keep the app usable
        return offline_answer(question, hits) + f"\n\n_AI call failed ({type(e).__name__}); showing offline answer._"
