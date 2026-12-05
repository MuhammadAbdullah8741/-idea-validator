from __future__ import annotations

import re

from .models import IdeaCard


TAXONOMY = {
    "education": {"student", "study", "teacher", "course", "school", "college", "learning"},
    "devtools": {"developer", "api", "code", "container", "ci", "debug", "python"},
    "fintech": {"payment", "invoice", "finance", "expense", "bank", "accounting"},
    "productivity": {"meeting", "task", "focus", "workflow", "team", "calendar", "planning"},
    "health": {"patient", "clinic", "fitness", "medication", "health", "doctor"},
    "ecommerce": {"store", "seller", "inventory", "retail", "product", "shop"},
    "creator-tools": {"creator", "podcast", "video", "audience", "newsletter", "content"},
}

TAG_ALIASES = {
    "education": {"education", "edtech", "teaching", "learning"},
    "devtools": {"devtools", "api-design", "continuous-integration", "devops", "debugging", "testing"},
    "fintech": {"fintech", "payment", "payments", "finance", "accounting"},
    "productivity": {"productivity", "project-management", "time-management", "remote-work"},
    "health": {"health", "healthcare", "fitness", "medtech", "medicine"},
    "ecommerce": {"ecommerce", "e-commerce", "retail", "shopify"},
    "creator-tools": {"creator-tools", "content-creation", "podcast", "newsletter"},
}


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z][a-z0-9]+", text.lower()))


def infer_niche_tags(card: IdeaCard) -> list[str]:
    tags = list(dict.fromkeys(tag.lower() for tag in card.niche_tags))
    matched = [niche for niche, aliases in TAG_ALIASES.items()
               if any(tag in aliases for tag in tags)]
    title_words = words(card.name)
    detail_words = words(" ".join((card.summary, card.problem, card.customer)))
    scores = {
        niche: 3 * len(title_words & keywords) + len(detail_words & keywords)
        for niche, keywords in TAXONOMY.items()
    }
    best = max(scores, key=scores.get)
    if scores[best] and best not in tags and best not in matched:
        matched.append(best)
    return tags + matched if tags or matched else ["other"]
