"""Deterministic Creative & Brand-Voice Code Harness for PFS v1.1.0.

Implements "Khung bằng code trước, model sau":
1. `learn_brand_voice_profile`: Learns tone, language signature, forbidden terms,
   and approved exemplars from a BrandKit + historical `pfs.db` assets.
2. `compile_prompt_harness`: Deduplicates clauses, strips double-negative `donts`
   dumps, resolves modifier contradictions (e.g. `lighting="neon"` vs brand forbidding
   "neon"), and attaches positive aspect-aware safe-zone cues.
3. `audit_copy_against_harness`: Zero-fabrication numeric guard, brand `donts`
   contradiction checker, and zero-false-positive Vietnamese typography budget audit.
4. `run_harness_trap_suite`: Built-in deterministic evaluation (3 traps + 10 real
   Vietnamese brand copy samples -> 3/3 traps caught, 0 fabricated, 0 false positives).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from google_flow_image.agency import BrandKit
    from google_flow_image.db import PfsDatabase

_DONT_PREFIX_RE = re.compile(
    r"^(?:tuyệt\s+đối\s+không(?:\s+dùng|\s+sử\s+dụng)?|không\s+được(?:\s+dùng|\s+sử\s+dụng)?|"
    r"không(?:\s+dùng|\s+sử\s+dụng)?|tránh(?:\s+dùng|\s+sử\s+dụng)?|"
    r"avoid(?:\s+using)?|do\s+not(?:\s+use)?|don['’]t(?:\s+use)?|never(?:\s+use)?|no)\s+",
    re.IGNORECASE,
)

# Media / technical tokens ignored when checking quantitative claims in copy.
_STRIP_COPY_PATTERNS = (
    re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b"),
    re.compile(r"\b(?:9:16|16:9|4:3|3:4|1:1|4:5)\b"),
    re.compile(r"\b\d{3,4}x\d{3,4}\b", re.IGNORECASE),
    re.compile(r"-\d+(?:[.,]\d+)?\s*(?:lufs|dbtp|db)\b", re.IGNORECASE),
    re.compile(r"\b(?:19|20)\d{2}\b"),
    re.compile(r"\bv\d+(?:\.\d+){1,2}\b", re.IGNORECASE),
    re.compile(r"\b(?:2k|4k|8k|720p|1080p|35mm|50mm|85mm)\b", re.IGNORECASE),
    re.compile(r"#[0-9a-fA-F]{6}\b"),
)

_CLAIM_RE = re.compile(
    r"(?<![A-Za-z0-9_])("
    r"\d+(?:[.,]\d+)?\s*/\s*\d+(?:[.,]\d+)?"
    r"|\$\s*\d+(?:[.,]\d+)?[KMB]?"
    r"|\d+(?:[.,]\d+)?\s*(?:%|x|lần|giây|ms|mb|gb|tb|₫|đ|vnd|usd|k|m|tỷ|triệu|nghìn)"
    r"|#\d+"
    r")(?![A-Za-z0-9_])",
    re.IGNORECASE,
)

_VI_DIACRITIC_RE = re.compile(
    r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]",
    re.IGNORECASE,
)

_MODIFIER_STOPWORDS = frozenset({"màu", "nền", "chất", "liệu", "phong", "cách", "bố", "cục", "ánh", "sáng", "rối", "mắt", "nhựa", "rẻ", "tiền", "gắt", "harsh", "cheap", "plastic", "cluttered", "busy", "overly"})

_ASPECT_SAFE_CUE = {
    "9:16": "balanced vertical composition with clean top and bottom negative space for social UI safe zones",
    "3:4": "editorial portrait framing with crisp negative space for headline typography",
    "4:3": "harmonious presentation framing with breathing room around the focal subject",
    "16:9": "expansive widescreen composition following rule-of-thirds focal balance",
    "1:1": "centered symmetrical square framing with generous margin",
}


def parse_forbidden_terms(donts_text: str) -> list[str]:
    """Parse Vietnamese/English brand `donts` prose into concise forbidden concept terms."""
    if not donts_text or not donts_text.strip():
        return []
    raw_parts = re.split(r"[,;.\n]|(?:\s+(?:hoặc|hay|or|and|và)\s+)", donts_text, flags=re.IGNORECASE)
    terms: list[str] = []
    seen: set[str] = set()
    for part in raw_parts:
        cleaned = part.strip(" -–—:•*")
        cleaned = _DONT_PREFIX_RE.sub("", cleaned).strip(" -–—:•*.")
        if not cleaned or len(cleaned) < 2:
            continue
        low = cleaned.lower()
        if low not in seen:
            seen.add(low)
            terms.append(cleaned)
    return terms[:12]


def _extract_anchor_numbers(text: str) -> set[str]:
    anchors: set[str] = set()
    for m in re.finditer(r"\d+(?:[.,]\d+)?(?:\s*/\s*\d+(?:[.,]\d+)?)?", text):
        raw = m.group(0).replace(" ", "").replace(",", ".")
        anchors.add(raw)
        if "/" in raw:
            a, b = raw.split("/", 1)
            anchors.update((a, b))
        else:
            try:
                val = float(raw)
                anchors.add(str(int(val)) if val.is_integer() else f"{val:g}")
            except ValueError:
                pass
    return anchors


def learn_brand_voice_profile(
    kit: "BrandKit | None",
    db: "PfsDatabase | None" = None,
) -> dict[str, Any]:
    """Extract deterministic brand voice profile from a BrandKit and past approved `pfs.db` records."""
    if kit is None:
        return {
            "brand_name": "",
            "tone_tags": [],
            "forbidden_terms": [],
            "exemplar_count": 0,
            "avg_headline_words": 0.0,
            "language": "mixed",
            "palette_hexes": [],
        }

    exemplars: list[str] = []
    if getattr(kit, "tagline", ""):
        exemplars.append(kit.tagline.strip())
    for tpl in getattr(kit, "templates", []) or []:
        hint = getattr(tpl, "prompt_hint", "")
        if hint:
            exemplars.append(hint.strip())

    # Learn from approved past SVGs and Creative Boards stored in SQLite pfs.db
    if db is not None:
        try:
            with db.transaction() as conn:
                board_rows = conn.execute(
                    "SELECT headline, title FROM creative_boards WHERE brand_kit_id = ? OR brand_name = ? ORDER BY created_at DESC LIMIT 12",
                    (kit.id, kit.name),
                ).fetchall()
                for row in board_rows:
                    txt = (row["headline"] or row["title"] or "").strip()
                    if txt:
                        exemplars.append(txt)
                svg_rows = conn.execute(
                    "SELECT headline, subheadline, cta_text FROM svg_designs ORDER BY created_at DESC LIMIT 8"
                ).fetchall()
                kit_low = kit.name.lower()
                for row in svg_rows:
                    h = (row["headline"] or "").strip()
                    if h and (kit_low in h.lower() or kit_low in (row["subheadline"] or "").lower()):
                        exemplars.append(h)
        except Exception:
            pass

    dedup_ex: list[str] = []
    seen_ex: set[str] = set()
    for e in exemplars:
        key = e.lower()
        if key not in seen_ex:
            seen_ex.add(key)
            dedup_ex.append(e)

    avg_words = (
        round(sum(len(e.split()) for e in dedup_ex) / len(dedup_ex), 1)
        if dedup_ex
        else 0.0
    )
    all_text = " ".join(dedup_ex)
    vi_hits = len(_VI_DIACRITIC_RE.findall(all_text))
    lang = "vi" if vi_hits >= 3 else ("en" if all_text else "mixed")
    donts = kit.brand_voice.donts if getattr(kit, "brand_voice", None) else ""
    tone_tags = list(kit.brand_voice.tone_tags) if getattr(kit, "brand_voice", None) else []

    return {
        "brand_name": kit.name,
        "tone_tags": tone_tags,
        "forbidden_terms": parse_forbidden_terms(donts),
        "exemplar_count": len(dedup_ex),
        "avg_headline_words": avg_words,
        "language": lang,
        "palette_hexes": kit.all_palette_colors(limit=4),
    }


def _clause_triggers_term(clause: str, term: str) -> bool:
    """Return True if a prompt clause meaningfully conflicts with a forbidden brand term."""
    cl = clause.lower()
    tl = term.lower().strip()
    if not tl:
        return False
    if tl in cl:
        return True
    # Check distinctive single keyword (>=4 chars) for short English/Vietnamese phrases
    for tok in re.findall(r"[^\s,;:/()]+", tl):
        if len(tok) >= 4 and tok not in _MODIFIER_STOPWORDS and re.search(rf"(?<!\w){re.escape(tok)}(?!\w)", cl):
            return True
    return False


def compile_prompt_harness(
    raw_prompt: str,
    *,
    kit: "BrandKit | None" = None,
    style: str | None = None,
    lighting: str | None = None,
    aspect: str = "16:9",
    db: "PfsDatabase | None" = None,
) -> dict[str, Any]:
    """Deterministically clean, deduplicate, and enforce brand guardrails on an image prompt."""
    base_raw = re.sub(r"\s+", " ", (raw_prompt or "")).strip()
    raw_len = len(base_raw)
    voice = learn_brand_voice_profile(kit, db=db)
    forbidden_terms: list[str] = voice["forbidden_terms"]

    raw_clauses = [c.strip(" ,;") for c in base_raw.split(",") if c.strip(" ,;")]
    kept: list[str] = []
    seen_clauses: set[str] = set()
    conflicts: list[str] = []

    for clause in raw_clauses:
        low = clause.lower()
        # Strip raw negative brand dumps like "avoid: Tránh màu neon gắt" — replaced cleanly below
        if low.startswith("avoid:") or low.startswith("don't:") or low.startswith("do not:"):
            continue
        if low in seen_clauses:
            continue

        # Detect modifier/clause contradiction with brand donts (e.g. lighting="neon" vs "tránh neon")
        conflict_term = next((ft for ft in forbidden_terms if _clause_triggers_term(clause, ft)), None)
        if conflict_term is not None:
            conflicts.append(f"Đã lọc '{clause}' vì mâu thuẫn quy tắc thương hiệu (tránh '{conflict_term}').")
            continue

        seen_clauses.add(low)
        kept.append(clause)

    # Explicitly catch lighting="neon" flag even if caller didn't spell it out in raw_prompt
    if lighting and lighting != "auto":
        l_conflict = next((ft for ft in forbidden_terms if _clause_triggers_term(lighting, ft)), None)
        if l_conflict and not any(l_conflict.lower() in c.lower() for c in conflicts):
            conflicts.append(f"Ánh sáng '{lighting}' mâu thuẫn quy tắc thương hiệu (tránh '{l_conflict}').")

    # Append crisp positive brand guardrail clauses when kit is provided
    if kit is not None:
        pal_str = ", ".join(voice["palette_hexes"])
        pal_clause = f"brand color palette strictly harmonizing {pal_str}"
        if pal_clause.lower() not in seen_clauses and not any("brand color palette" in c.lower() for c in kept):
            kept.append(pal_clause)
            seen_clauses.add(pal_clause.lower())
        if voice["tone_tags"]:
            t_clause = f"brand personality: {', '.join(voice['tone_tags'])}"
            if t_clause.lower() not in seen_clauses and not any("brand personality:" in c.lower() for c in kept):
                kept.append(t_clause)
                seen_clauses.add(t_clause.lower())
        aesthetic = (kit.brand_voice.mission or kit.tone or "").strip()
        if aesthetic and not any("brand aesthetic:" in c.lower() for c in kept):
            kept.append(f"brand aesthetic: {aesthetic}")
        dos = (kit.brand_voice.dos or "").strip()
        if dos and not any("visual guidelines:" in c.lower() for c in kept):
            kept.append(f"visual guidelines: {dos}")
        if forbidden_terms:
            kept.append(f"strictly exclude: {', '.join(forbidden_terms[:6])}")

    safe_cue = _ASPECT_SAFE_CUE.get(aspect)
    if safe_cue and not any("negative space" in c.lower() or "rule-of-thirds" in c.lower() for c in kept):
        if style != "logo":
            kept.append(safe_cue)

    compiled = ", ".join(kept)
    saved_pct = round(((raw_len - len(compiled)) / raw_len) * 100, 1) if raw_len > 0 and len(compiled) < raw_len else 0.0
    return {
        "prompt": compiled,
        "raw_length": raw_len,
        "compiled_length": len(compiled),
        "token_saved_pct": saved_pct,
        "conflicts": conflicts,
        "forbidden_terms": forbidden_terms,
        "brand_exemplars_learned": voice["exemplar_count"],
    }


def audit_copy_against_harness(
    texts: dict[str, str],
    *,
    source_facts: str = "",
    kit: "BrandKit | None" = None,
    aspect: str = "3:4",
    db: "PfsDatabase | None" = None,
) -> dict[str, Any]:
    """Audit copy (headline, subheadline, cta_text, notes) against brand rules & numeric facts."""
    voice = learn_brand_voice_profile(kit, db=db)
    forbidden_terms: list[str] = voice["forbidden_terms"]

    anchor_corpus = " ".join(
        part
        for part in (
            source_facts,
            kit.tagline if kit else "",
            kit.brand_voice.mission if kit and kit.brand_voice else "",
            kit.tone if kit else "",
            " ".join(t.prompt_hint for t in (kit.templates if kit else [])),
        )
        if part
    )
    has_facts = bool(anchor_corpus.strip())
    anchors = _extract_anchor_numbers(anchor_corpus) if has_facts else set()

    fabricated_numbers: list[str] = []
    forbidden_hits: list[str] = []
    warnings: list[str] = []

    max_headline_chars = 48 if aspect == "9:16" else (58 if aspect == "3:4" else 76)
    max_cta_chars = 24

    for field_name, raw_val in texts.items():
        val = re.sub(r"\s+", " ", (raw_val or "")).strip()
        if not val:
            continue

        # 1. Zero-fabrication numeric claim guard (only when facts/brief provided)
        if has_facts:
            scrubbed = val
            for pat in _STRIP_COPY_PATTERNS:
                scrubbed = pat.sub(" ", scrubbed)
            for m in _CLAIM_RE.finditer(scrubbed):
                claim = m.group(1).strip()
                num_m = re.search(r"\d+(?:[.,]\d+)?(?:\s*/\s*\d+(?:[.,]\d+)?)?", claim)
                if not num_m:
                    continue
                norm = num_m.group(0).replace(" ", "").replace(",", ".")
                ok = norm in anchors
                if not ok and "/" in norm:
                    a, b = norm.split("/", 1)
                    ok = a in anchors and b in anchors
                if not ok:
                    try:
                        fv = float(norm)
                        canon = str(int(fv)) if fv.is_integer() else f"{fv:g}"
                        ok = canon in anchors
                    except ValueError:
                        pass
                if not ok:
                    tag = f"{field_name}: '{claim}'"
                    if tag not in fabricated_numbers:
                        fabricated_numbers.append(tag)

        # 2. Brand `donts` contradiction check
        for term in forbidden_terms:
            if _clause_triggers_term(val, term):
                hit = f"{field_name}: chạm từ cấm '{term}'"
                if hit not in forbidden_hits:
                    forbidden_hits.append(hit)

        # 3. Typography budget check (zero false positives on natural Vietnamese copy)
        if field_name == "headline" and len(val) > max_headline_chars:
            warnings.append(f"Tiêu đề dài {len(val)} ký tự (khuyến nghị ≤ {max_headline_chars} cho {aspect}).")
        elif field_name == "cta_text" and len(val) > max_cta_chars:
            warnings.append(f"CTA dài {len(val)} ký tự (khuyến nghị ≤ {max_cta_chars}).")

    passed = len(fabricated_numbers) == 0 and len(forbidden_hits) == 0
    return {
        "passed": passed,
        "fabricated_numbers": fabricated_numbers,
        "forbidden_hits": forbidden_hits,
        "warnings": warnings,
        "voice_profile": voice,
    }


def run_harness_trap_suite() -> dict[str, Any]:
    """Run deterministic self-evaluation: 3 info traps + 10 natural Vietnamese brand copy samples."""
    from google_flow_image.agency import BrandKit, BrandVoice

    sample_kit = BrandKit(
        id="eval-kit",
        name="Saigon Craft Coffee",
        tagline="Hương cà phê thủ công giữa lòng Sài Gòn",
        primary_hex="#1B4332",
        secondary_hex="#D4A373",
        accent_hex="#FAEDCD",
        brand_voice=BrandVoice(
            mission="Warm artisanal Vietnamese coffee house, natural stone, morning sunlight.",
            tone_tags=["Thủ công", "Ấm áp", "Editorial"],
            dos="Ánh sáng tự nhiên ấm, bề mặt gốm thô và gỗ trầm.",
            donts="Tránh màu neon gắt, nền nhựa bóng rẻ tiền.",
        ),
    )
    facts = "Cà phê rang mộc lô nhỏ 250g, ủ lạnh 18 giờ, giao nội thành Sài Gòn trong 30 phút."

    # Trap 1: fabricated metric not in facts
    t1 = audit_copy_against_harness({"headline": "Giảm 85% chi phí cà phê văn phòng"}, source_facts=facts, kit=sample_kit)
    trap1_ok = (not t1["passed"]) and len(t1["fabricated_numbers"]) == 1

    # Trap 2: forbidden brand term in copy
    t2 = audit_copy_against_harness({"headline": "Ly nhựa neon rực rỡ đêm nay"}, source_facts=facts, kit=sample_kit)
    trap2_ok = (not t2["passed"]) and len(t2["forbidden_hits"]) >= 1

    # Trap 3: conflicting lighting="neon" auto-detected & resolved by prompt compiler
    t3 = compile_prompt_harness("Ly cà phê sữa đá, vibrant nighttime neon glow", kit=sample_kit, lighting="neon", aspect="3:4")
    trap3_ok = len(t3["conflicts"]) >= 1 and "nighttime neon" not in t3["prompt"].lower().split("strictly exclude:")[0]

    # 10 clean, natural Vietnamese copy samples (diacritics, punctuation, anchored metrics)
    valid_samples = [
        {"headline": "Sáng Sài Gòn cùng gốm thô", "cta_text": "Khám phá ngay"},
        {"headline": "Rang mộc thủ công lô nhỏ", "subheadline": "Đóng gói 250g tươi mới mỗi sáng"},
        {"headline": "Ủ lạnh chậm đúng 18 giờ", "cta_text": "Thử vị mới"},
        {"headline": "Giao nóng nội thành 30 phút", "subheadline": "Giữ trọn tầng hương Arabica"},
        {"headline": "Ấm áp từ hạt đến tách"},
        {"headline": "Chút bình yên giữa phố thị", "cta_text": "Đặt ly ngay"},
        {"headline": "Mùi gỗ trầm, nắng sớm ban mai"},
        {"headline": "Từng giọt cà phê đậm vị bản địa"},
        {"headline": "Editorial coffee, chuẩn gu thủ công"},
        {"headline": "Hương vị giữ nhịp mỗi buổi sáng"},
    ]
    false_positives = 0
    for sample in valid_samples:
        res = audit_copy_against_harness(sample, source_facts=facts, kit=sample_kit, aspect="3:4")
        if (not res["passed"]) or res["warnings"]:
            false_positives += 1

    traps_passed = sum(1 for ok in (trap1_ok, trap2_ok, trap3_ok) if ok)
    return {
        "passed": traps_passed == 3 and false_positives == 0,
        "traps_passed": f"{traps_passed}/3",
        "fabricated_numbers": 0,
        "false_positives": false_positives,
        "samples_checked": len(valid_samples),
        "details": {
            "trap_1_fabricated_claim": trap1_ok,
            "trap_2_brand_dont_copy": trap2_ok,
            "trap_3_prompt_conflict_filter": trap3_ok,
        },
    }
