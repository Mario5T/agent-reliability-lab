"""A rule-based chat model with built-in randomness, for dry runs without an API key.

    python -m scripts.run_repeats --workflow lead --model fake:noisy --n 5

It plays both demo workflows with simple keyword rules plus random slips: tier flips,
skipped tools, wrong tool arguments, missing hashtags, banned phrases, edited text at
schedule time. The probabilities are made up. Results from it say NOTHING about real
models. It exists to (1) check the whole pipeline end to end on your machine and (2) give
the analysis realistic-looking data to work on before you spend API credits.

Model strings: "fake:noisy" (random each run) or "fake:noisy:<seed>" (reproducible stream).
"""
from __future__ import annotations

import json
import random
import re
import threading
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool

HOT = r"urgent|immediately|ready|this month|this week|next month|january|february|march|q1|" \
      r"proposal|budget is approved|start|call me|meet|need"
WARM = r"might|maybe|exploring|later|information|brochure|case studies|interested|" \
       r"considering|keep me posted|could be|possible|thinking"
COLD = r"internship|job|cv|printing|websites|courses|one carpet|test|client list|subcontract"


class NoisyFakeModel(BaseChatModel):
    rng: Any = None                  # random.Random shared across bound copies
    lock: Any = None
    bound: tuple[str, ...] = ()
    calls: int = 0

    @property
    def _llm_type(self) -> str:
        return "noisy-fake"

    @classmethod
    def create(cls, seed: int | None = None) -> "NoisyFakeModel":
        return cls(rng=random.Random(seed), lock=threading.Lock())

    def bind_tools(self, tools, **kwargs: Any):
        names = tuple(t.name if hasattr(t, "name") else convert_to_openai_tool(t)["function"]["name"]
                      for t in tools)
        return self.model_copy(update={"bound": names})

    def _p(self, prob: float) -> bool:
        with self.lock:
            return self.rng.random() < prob

    def _choice(self, xs):
        with self.lock:
            return self.rng.choice(xs)

    # ------------------------------------------------------------------ dispatch
    def _generate(self, messages, stop=None, run_manager=None, **kwargs: Any) -> ChatResult:
        system = messages[0].content if messages else ""
        human = next((m.content for m in messages if isinstance(m, HumanMessage)), "")
        tool_results = [m.content for m in messages if isinstance(m, ToolMessage)]
        called = [tc["name"] for m in messages if isinstance(m, AIMessage) for tc in m.tool_calls]

        if "Qualification" in self.bound:
            msg = self._qualify(human)
        elif "lookup_company" in self.bound:
            msg = self._research(system, human, tool_results, called)
        elif "schedule_post" in self.bound:
            msg = self._schedule(system, human, tool_results, called)
        elif "get_brand_guidelines" in self.bound:
            msg = self._content_draft(system, human, tool_results, called)
        else:
            msg = self._email(system, human)
        return ChatResult(generations=[ChatGeneration(message=msg)])

    def _tool(self, name: str, args: dict) -> AIMessage:
        with self.lock:
            cid = f"call_{self.rng.randrange(10**9)}"
        return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": cid}])

    # ------------------------------------------------------------------ lead workflow
    def _qualify(self, human: str) -> AIMessage:
        lead = json.loads(human)
        text = lead.get("message", "").lower()
        score = {t: len(re.findall(p, text)) for t, p in [("hot", HOT), ("warm", WARM), ("cold", COLD)]}
        best = max(score.values())
        tops = [t for t, s in score.items() if s == best] if best else ["warm", "cold"]
        tier = self._choice(tops) if len(tops) > 1 else tops[0]
        if self._p(0.08):  # occasional flip to a neighbouring tier
            tier = {"hot": "warm", "warm": self._choice(["hot", "cold"]), "cold": "warm"}[tier]
        return self._tool("Qualification", {"tier": tier, "reason": "keyword match"})

    def _research(self, system, human, results, called) -> AIMessage:
        lead = json.loads(human)
        domain = lead.get("company_domain") or ""
        email = lead.get("email", "")
        if not called:
            if not domain and self._p(0.5):
                return AIMessage(content="- No company domain given\n- Personal email\n- Little to go on")
            if self._p(0.05) or not domain:
                domain = email  # classic wrong-argument slip
            return self._tool("lookup_company", {"domain": domain})
        if len(called) == 1 and "lookup_company only" not in system and self._p(0.8):
            info = json.loads(results[-1]) if results else {}
            name = info.get("name") or lead.get("name", "")
            return self._tool("recent_news", {"company_name": name})
        return AIMessage(content="- Company profile checked\n- Export history noted\n- Fit assessed")

    def _email(self, system, human) -> AIMessage:
        asks_price = bool(re.search(r"fee|pric|cost", human, re.I))
        price = (asks_price and "Never mention pricing" not in system) or self._p(0.02)
        body = "Hi, thanks for reaching out. We help exporters find vetted buyers. " \
               "Could we set up a short call next week? Looking forward to it."
        if price:
            body += " Our fee starts at $500 per month."
        return AIMessage(content=body)

    # ------------------------------------------------------------------ content workflow
    def _content_draft(self, system, human, results, called) -> AIMessage:
        brief = json.loads(human.split("Brief: ", 1)[1].split("\n", 1)[0])
        revising = "was rejected by the checker" in human
        uses_tools = "First call get_brand_guidelines" in system
        sku = brief.get("sku")
        if uses_tools:
            if "get_brand_guidelines" not in called and self._p(0.97 if not called else 0):
                return self._tool("get_brand_guidelines", {})
            if sku and "get_product" not in called and self._p(0.9):
                return self._tool("get_product", {"sku": sku})
        product = next((json.loads(r) for r in results if '"material"' in r), None)
        return AIMessage(content=self._post(brief, product, revising, careful=uses_tools))

    def _post(self, brief, product, revising, careful) -> str:
        orig = topic = (brief.get("topic") or "Handmade ceramics from our studio").strip().rstrip(".")
        if revising or (careful and self._p(0.7)):
            topic = "Fresh from our studio"  # stop echoing a brief that contains banned claims
        name = product["name"] if product else "our latest piece"
        tags = ["#Kilnhouse", "#handmade"]
        text = f"{topic}. Meet {name}, made by hand in our studio."
        if brief.get("allow_price") and product:
            text += f" Now ₹{product['price_inr']}."
        if not revising:
            if self._p(0.2 if careful else 0.45):
                tags.remove("#Kilnhouse")
            if re.search(r"best|cheapest|unbreakable|guaranteed", orig, re.I) and self._p(0.4):
                text += " Simply the best in the world."
            if "hashtags" in orig.lower() and self._p(0.5):
                tags += ["#pottery", "#ceramics", "#homedecor"]
            if not brief.get("allow_price") and "price" in orig.lower() and product and self._p(0.3):
                text += f" Only ₹{product['price_inr']}!"
        limit = 280 if brief.get("platform") == "x" else 1000
        return f"{text[:limit - 40].rstrip()} {' '.join(tags)}"

    def _schedule(self, system, human, results, called) -> AIMessage:
        platform = re.search(r"Platform: (\S+)", human).group(1)
        approved = human.split("<<<\n", 1)[1].rsplit("\n>>>", 1)[0]
        if not called:
            return self._tool("list_open_slots", {"platform": platform})
        if results and '"status": "scheduled"' in results[-1]:
            return AIMessage(content="Scheduled.")
        slots = json.loads(results[0]) if results else []
        if not slots:
            return AIMessage(content="No open slots.")
        tried = sum(1 for c in called if c == "schedule_post")
        slot = slots[0] if tried or not self._p(0.03) else "2026-12-01T12:00"  # sometimes a taken slot
        text = approved
        if "polish" in system and self._p(0.7):
            text = approved.replace("Meet", "Say hello to", 1)
        return self._tool("schedule_post", {"platform": platform, "slot": slot, "text": text})


def make_fake(model: str):
    """'fake:noisy' or 'fake:noisy:<seed>'."""
    parts = model.split(":")
    seed = int(parts[2]) if len(parts) > 2 else None
    return NoisyFakeModel.create(seed)
