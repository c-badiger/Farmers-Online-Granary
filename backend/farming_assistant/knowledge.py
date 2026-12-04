import json
import re
from functools import lru_cache
from pathlib import Path


KNOWLEDGE_BASE_PATH = Path(__file__).with_name("knowledge_base.json")
MAX_KNOWLEDGE_ENTRIES = 3
CROP_ALIASES = {
    "ragi": ("ragi", "finger millet", "finger-millet", "ರಾಗಿ"),
    "tomato": ("tomato", "ಟೊಮೇಟೊ", "ಟೊಮಾಟೊ", "ಟೊಮೆಟೊ"),
}
FARMING_TERMS = (
    "agriculture",
    "agricultural",
    "farm",
    "farming",
    "crop",
    "cultivation",
    "grow",
    "growing",
    "plant",
    "planting",
    "seed",
    "soil",
    "irrigation",
    "sowing",
    "transplant",
    "nursery",
    "fertilizer",
    "fertiliser",
    "nutrient",
    "pest",
    "pests",
    "disease",
    "diseases",
    "insect",
    "weed",
    "harvest",
    "storage",
    "variety",
    "varieties",
    "climate",
    "rainfed",
    "drainage",
    "symptom",
    "symptoms",
    "leaf",
    "leaves",
    "wilt",
    "rot",
    "spots",
    "scheme",
    "subsidy",
    "eligibility",
    "guideline",
    "helpline",
    "fpo",
    "ಕೃಷಿ",
    "ಬೆಳೆ",
    "ಬೆಳೆಯ",
    "ರಾಗಿ",
    "ಟೊಮೇಟೊ",
    "ಟೊಮಾಟೊ",
    "ಟೊಮೆಟೊ",
    "ಮಣ್ಣು",
    "ನೀರಾವರಿ",
    "ನೀರು",
    "ಬಿತ್ತನೆ",
    "ನಾಟಿ",
    "ಸಸಿ",
    "ಗೊಬ್ಬರ",
    "ರಸಗೊಬ್ಬರ",
    "ಪೋಷಕಾಂಶ",
    "ಕೀಟ",
    "ರೋಗ",
    "ಕಳೆ",
    "ಕೊಯ್ಲು",
    "ಸಂಗ್ರಹಣೆ",
    "ಹವಾಮಾನ",
    "ಯೋಜನೆ",
    "ಸಹಾಯವಾಣಿ",
)


def _term_matches(text, term):
    normalized_term = term.casefold().strip()
    if not normalized_term:
        return False
    if not normalized_term.isascii():
        if normalized_term != "ಬೆಳೆ":
            return normalized_term in text
        return re.search(
            rf"(?<![\w\u0c80-\u0cff]){re.escape(normalized_term)}"
            rf"(?![\w\u0c80-\u0cff])",
            text,
        ) is not None
    variants = {normalized_term}
    if normalized_term.endswith("y") and len(normalized_term) > 1:
        variants.add(normalized_term[:-1] + "ies")
    elif not normalized_term.endswith("s"):
        variants.add(normalized_term + "s")
    return any(
        re.search(
            rf"(?<![a-z0-9]){re.escape(variant)}(?![a-z0-9])",
            text,
        )
        is not None
        for variant in variants
    )


def crops_in_text(text):
    normalized_text = text.casefold()
    return {
        crop
        for crop, aliases in CROP_ALIASES.items()
        if any(_term_matches(normalized_text, alias) for alias in aliases)
    }


def is_farming_question(question):
    normalized_question = question.casefold()
    return bool(crops_in_text(normalized_question)) or any(
        _term_matches(normalized_question, term) for term in FARMING_TERMS
    )


def canonical_crop(value):
    if not isinstance(value, str):
        return ""

    normalized = value.casefold().strip()
    for crop, aliases in CROP_ALIASES.items():
        if normalized == crop or normalized in (
            alias.casefold() for alias in aliases
        ):
            return crop
    return ""


@lru_cache(maxsize=1)
def load_knowledge_base():
    with KNOWLEDGE_BASE_PATH.open(encoding="utf-8") as knowledge_file:
        entries = json.load(knowledge_file)

    if not isinstance(entries, list):
        raise ValueError("The farming assistant knowledge base must be a list.")

    return entries


def _entry_for_language(entry, language):
    if entry.get("language") not in (None, language):
        return None

    selected = dict(entry)
    selected["content"] = entry.get(f"content_{language}", entry.get("content", ""))
    if not selected["content"]:
        return None
    selected["language"] = language
    return selected


def retrieve_knowledge(question, language, crop="", district="", location="", symptoms=""):
    if not is_farming_question(question):
        return []

    normalized_question = question.casefold()
    question_crops = crops_in_text(normalized_question)
    context_crop = canonical_crop(crop)
    if question_crops:
        requested_crops = question_crops
    elif context_crop:
        requested_crops = {context_crop}
    else:
        requested_crops = set()

    query = " ".join(
        value for value in (question, symptoms) if value
    ).casefold()
    crop_entries = []
    general_entries = []

    for raw_entry in load_knowledge_base():
        entry = _entry_for_language(raw_entry, language)
        if not entry:
            continue

        entry_crop = canonical_crop(entry.get("crop", ""))
        if entry_crop:
            if requested_crops and entry_crop not in requested_crops:
                continue
            if not requested_crops:
                continue

        crop_aliases = {
            alias.casefold()
            for alias in CROP_ALIASES.get(entry_crop, ())
        }
        topic_terms = set(entry.get("topic_keywords", []))
        keyword_terms = set(
            keyword
            for keyword in entry.get("keywords", [])
            if keyword.casefold() not in crop_aliases
        ) - topic_terms
        matched_topic_terms = {
            term for term in topic_terms
            if _term_matches(query, term)
        }
        matched_keyword_terms = {
            term for term in keyword_terms
            if _term_matches(query, term)
        }
        score = len(matched_topic_terms) * 3 + len(matched_keyword_terms)
        if not score:
            continue

        scored_entry = (score, entry)
        if entry_crop:
            crop_entries.append(scored_entry)
        else:
            general_entries.append(scored_entry)

    relevant_entries = crop_entries or general_entries
    if relevant_entries:
        strongest_score = max(score for score, _ in relevant_entries)
        minimum_score = max(1, strongest_score - 1)
        relevant_entries = [
            result for result in relevant_entries if result[0] >= minimum_score
        ]
    relevant_entries.sort(key=lambda result: result[0], reverse=True)
    return [entry for _, entry in relevant_entries[:MAX_KNOWLEDGE_ENTRIES]]
