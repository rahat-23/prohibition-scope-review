"""V3 construction-labeled scope/role-binding benchmark (standard library only).

This is authored controlled language with declared exact-scope semantics, not
human-validated natural requirements. Four variants of a scenario are related
observations; worlds also share grammar and construction logic. Dev/test full
templates and domain vocabularies differ, but no blind external evaluation or
unseen-logic claim is made. A known-grammar parser is a task-specific reference,
not a general natural-language extraction system.

Action words identify distinct atomic operations in this declared task. For
example, send and forward are different operation labels here; no unrestricted
natural-language synonym, subevent, or entailment relation is assumed. Active
and passive inflections of the same declared operation preserve its identity.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from collections import Counter, defaultdict

VERSION = "TAVRQ-SCOPE-BINDING-3.0"
FIELDS = ("system", "sender", "recipient", "action", "object", "condition")
STATUSES = ("SUPPORTED", "CONTRADICTED", "CONFLICT", "INSUFFICIENT")
FAMILIES = ("role_binding", "action_binding", "scope_binding", "evidence_change")
PUBLIC_KEYS = {"case_id", "base_id", "world_id", "split", "query", "evidence"}
PARTICIPLES = {"send": "sent", "forward": "forwarded", "transmit": "transmitted", "deliver": "delivered"}

# The full text templates are split-disjoint. Both voice types occur in each
# split, so the transfer tested is new wording/domain, not unseen passive voice.
QUERY_TEMPLATES = {
    "dev": [
        "In {system}, must {sender} {action} {object} to {recipient} when {condition}?",
        "When {condition}, is {sender} required to {action} {object} to {recipient} in {system}?",
    ],
    "test": [
        "Assess the proposed obligation: provided that {condition}, {sender} must {action} {object} to {recipient} within {system}.",
        "Does {system} require {sender} to {action} {object} to {recipient} under the condition that {condition}?",
    ],
}
RULE_TEMPLATES = {
    "dev": {
        "active": {
            1: [
                "In {system}, {sender} must {action} {object} to {recipient} when {condition}.",
                "When {condition}, {sender} shall {action} {object} to {recipient} in {system}.",
            ],
            -1: [
                "In {system}, {sender} must not {action} {object} to {recipient} when {condition}.",
                "When {condition}, {sender} shall not {action} {object} to {recipient} in {system}.",
            ],
        },
        "passive": {
            1: [
                "In {system}, {object} must be {participle} to {recipient} by {sender} when {condition}.",
                "When {condition}, {object} shall be {participle} by {sender} to {recipient} in {system}.",
            ],
            -1: [
                "In {system}, {object} must not be {participle} to {recipient} by {sender} when {condition}.",
                "When {condition}, {object} shall not be {participle} by {sender} to {recipient} in {system}.",
            ],
        },
    },
    "test": {
        "active": {
            1: [
                "Provided that {condition}, within {system}, {sender} is required to {action} {object} to {recipient}.",
                "The rule for {system} gives {sender} a duty to {action} {object} to {recipient} if {condition}.",
            ],
            -1: [
                "Provided that {condition}, within {system}, {sender} is forbidden to {action} {object} to {recipient}.",
                "The rule for {system} forbids {sender} to {action} {object} to {recipient} if {condition}.",
            ],
        },
        "passive": {
            1: [
                "Provided that {condition}, within {system}, {object} must be {participle} by {sender} to {recipient}.",
                "The rule for {system} says that {object} shall be {participle} to {recipient} by {sender} if {condition}.",
            ],
            -1: [
                "Provided that {condition}, within {system}, {object} must not be {participle} by {sender} to {recipient}.",
                "The rule for {system} says that {object} shall not be {participle} to {recipient} by {sender} if {condition}.",
            ],
        },
    },
}

VARIANTS = {
    "role_binding": (
        ("matching_obligation", None, "reference"),
        ("sender_recipient_swap", "matching_obligation", "label_change"),
        ("passive_equivalent", "matching_obligation", "meaning_preserving"),
        ("matching_prohibition", "matching_obligation", "label_change"),
    ),
    "action_binding": (
        ("matching_obligation", None, "reference"),
        ("other_action_both_signs", "matching_obligation", "label_change"),
        ("add_wrong_action_prohibition", "matching_obligation", "meaning_preserving"),
        ("add_matching_prohibition", "matching_obligation", "label_change"),
    ),
    "scope_binding": (
        ("matching_obligation", None, "reference"),
        ("wrong_condition", "matching_obligation", "label_change"),
        ("swapped_roles_prohibition", "matching_obligation", "label_change"),
        ("matching_prohibition", "matching_obligation", "label_change"),
    ),
    "evidence_change": (
        ("matching_obligation", None, "reference"),
        ("add_matching_prohibition", "matching_obligation", "label_change"),
        ("remove_all_evidence", "matching_obligation", "label_change"),
        ("add_irrelevant_prohibition", "matching_obligation", "meaning_preserving"),
    ),
}


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def _rng(seed, *parts):
    return random.Random(int(digest([seed, *parts]), 16))


def _scope(fields):
    if set(fields) != set(FIELDS) or any(not isinstance(fields[k], str) or not fields[k] for k in FIELDS):
        raise ValueError("Scope must contain six nonempty string fields")
    if fields["sender"] == fields["recipient"]:
        raise ValueError("Sender and recipient must be distinct in this benchmark")
    return tuple(fields[k] for k in FIELDS)


def oracle(query, evidence):
    """Reference over formal atoms only: never parses templates or model output."""
    target = _scope(query)
    supporting, opposing, seen = [], [], set()
    for atom in evidence:
        eid = atom["id"]
        if not isinstance(eid, str) or not eid or eid in seen:
            raise ValueError("Evidence IDs must be unique nonempty strings")
        seen.add(eid)
        sign = atom["polarity"]
        if type(sign) is not int or sign not in (1, -1):
            raise ValueError("Polarity must be integer +1 or -1")
        if _scope(atom["fields"]) == target:
            (supporting if sign == 1 else opposing).append(eid)
    if supporting and opposing:
        result = "CONFLICT"
    elif supporting:
        result = "SUPPORTED"
    elif opposing:
        result = "CONTRADICTED"
    else:
        result = "INSUFFICIENT"
    return {"expected_status": result, "supporting_ids": sorted(supporting), "opposing_ids": sorted(opposing)}


def _pattern(template):
    pieces = re.split(r"(\{[a-z]+\})", template)
    expr, fields = "", []
    for piece in pieces:
        if re.fullmatch(r"\{[a-z]+\}", piece):
            key = piece[1:-1]
            if key in fields:
                raise ValueError("Duplicate template slot")
            fields.append(key)
            if key == "action":
                choices = "|".join(re.escape(v) for v in PARTICIPLES)
                expr += "(?P<action>" + choices + ")"
            elif key == "participle":
                choices = "|".join(re.escape(v) for v in PARTICIPLES.values())
                expr += "(?P<participle>" + choices + ")"
            else:
                expr += "(?P<" + key + ">.+?)"
        else:
            expr += re.escape(piece)
    expected = set(FIELDS)
    if "participle" in fields:
        expected.remove("action")
        expected.add("participle")
    if set(fields) != expected:
        raise ValueError("Template does not preserve exactly six scope fields")
    return re.compile("^" + expr + "$", re.DOTALL)


def _registry(kind, split=None):
    splits = (split,) if split else ("dev", "test")
    for current in splits:
        if current not in ("dev", "test"):
            raise ValueError("Unknown split")
        if kind == "query":
            for index, template in enumerate(QUERY_TEMPLATES[current]):
                yield current, "query", 1, index, template
        elif kind == "evidence":
            for voice, signs in RULE_TEMPLATES[current].items():
                for sign, templates in signs.items():
                    for index, template in enumerate(templates):
                        yield current, voice, sign, index, template
        else:
            raise ValueError("kind must be query or evidence")


def parse_sentence(text, split=None, kind="evidence"):
    """Known-grammar reference only; returns fields, polarity and renderer metadata.

    Both split renderer registries are intentionally available to this declared
    reference. It is a controlled-language ceiling, not learned held-out parsing.
    """
    matches = []
    for current, voice, sign, index, template in _registry(kind, split):
        match = _pattern(template).fullmatch(text)
        if not match:
            continue
        fields = match.groupdict()
        if "participle" in fields:
            inverse = {value: key for key, value in PARTICIPLES.items()}
            participle = fields.pop("participle")
            if participle not in inverse:
                continue
            fields["action"] = inverse[participle]
        # Positive short modals can match a negative sentence by absorbing not
        # into the action. Restrict verbs to the authored lexicon to reject it.
        if fields["action"] not in PARTICIPLES:
            continue
        try:
            _scope(fields)
        except ValueError:
            continue
        matches.append({"fields": fields, "polarity": sign, "split": current,
                        "voice": voice, "template_index": index})
    if not matches:
        raise ValueError("Text outside authored controlled-language grammar")
    meanings = {(tuple(m["fields"][f] for f in FIELDS), m["polarity"]) for m in matches}
    if len(meanings) != 1:
        raise ValueError("Ambiguous authored grammar parse")
    return matches[0]


def _world(split, index):
    suffix = f" {index + 1:03d}"
    if split == "dev":
        systems = ("Cedar Hub", "Maple Gateway")
        people = ("catalogue operator", "dispatch operator", "service operator")
        objects = ("shipment report", "service ticket", "inventory note", "routing memo")
        actions = ("send", "forward")
        conditions = ("routine mode is active", "recovery mode is active")
    elif split == "test":
        systems = ("Quartz Service", "Onyx Console")
        people = ("inspection agent", "compliance agent", "records agent")
        objects = ("inspection ledger", "transaction dossier", "maintenance notice", "compliance brief")
        actions = ("transmit", "deliver")
        conditions = ("maintenance window is active", "emergency window is active")
    else:
        raise ValueError("Unknown split")
    return {
        "systems": [x + suffix for x in systems],
        "people": [x + suffix for x in people],
        "objects": [x + suffix for x in objects],
        "actions": list(actions),
        "conditions": [x + " for zone" + suffix for x in conditions],
    }


def _atoms_for(family, variant, query, alternatives):
    def atom(sign, change=None):
        fields = dict(query)
        if change:
            fields.update(change)
        return {"fields": fields, "polarity": sign}
    positive = atom(1)
    if variant == "matching_obligation" or variant == "passive_equivalent":
        return [positive]
    if variant == "matching_prohibition":
        return [atom(-1)]
    if variant == "sender_recipient_swap":
        return [atom(1, {"sender": query["recipient"], "recipient": query["sender"]})]
    if variant == "other_action_both_signs":
        change = {"action": alternatives["action"]}
        return [atom(1, change), atom(-1, change)]
    if variant == "add_wrong_action_prohibition":
        return [positive, atom(-1, {"action": alternatives["action"]})]
    if variant == "add_matching_prohibition":
        return [positive, atom(-1)]
    if variant == "wrong_condition":
        return [atom(1, {"condition": alternatives["condition"]})]
    if variant == "swapped_roles_prohibition":
        return [atom(-1, {"sender": query["recipient"], "recipient": query["sender"]})]
    if variant == "remove_all_evidence":
        return []
    if variant == "add_irrelevant_prohibition":
        return [positive, atom(-1, {"sender": query["recipient"], "recipient": query["sender"]})]
    raise ValueError((family, variant))


def generate(seed=2026110303, dev_worlds=2, test_worlds=12):
    """Build default32dev+192test views; four variants share each base_id.

    Public grouping IDs are useful to metrics, but inference should allowlist only
    query/evidence. Private formal tuples, family and transformations are not model
    inputs. The generator has locally inspected authored evaluation templates.
    """
    for key, value in (("seed", seed), ("dev_worlds", dev_worlds), ("test_worlds", test_worlds)):
        if type(value) is not int:
            raise ValueError(key + " must be an integer")
    if dev_worlds < 1 or test_worlds < 1:
        raise ValueError("World counts must be positive")
    public, private = [], []
    for split, count in (("dev", dev_worlds), ("test", test_worlds)):
        for world_index in range(count):
            domain = _world(split, world_index)
            world_id = f"{split}-world-{world_index + 1:03d}"
            # Each base has a distinct natural object within its world. Random
            # assignment avoids a fixed object-name/family association while
            # preventing repeated support payloads across different bases.
            family_objects = list(domain["objects"])
            _rng(seed, split, world_index, "object-assignment").shuffle(family_objects)
            for family_index, family in enumerate(FAMILIES):
                rng = _rng(seed, split, world_index, family)
                participants = list(domain["people"])
                rng.shuffle(participants)
                ai = rng.randrange(2)
                ci = rng.randrange(2)
                si = rng.randrange(2)
                query = {
                    "system": domain["systems"][si], "sender": participants[0],
                    "recipient": participants[1], "action": domain["actions"][ai],
                    "object": family_objects[family_index], "condition": domain["conditions"][ci],
                }
                alternatives = {"system": domain["systems"][1-si], "recipient": participants[2],
                                "action": domain["actions"][1-ai], "condition": domain["conditions"][1-ci]}
                base_id = "B3-" + digest([VERSION, seed, split, world_index, family])[:20]
                query_template = rng.randrange(len(QUERY_TEMPLATES[split]))
                query_text = QUERY_TEMPLATES[split][query_template].format(**query)
                # A family uses the same active renderer throughout. In
                # particular, the role-swap pair differs only in argument order.
                active_template = rng.randrange(2)
                passive_template = rng.randrange(2)
                variant_ids = {v: "C3-" + digest([base_id, v])[:20] for v, _, _ in VARIANTS[family]}
                variant_atoms = {v: _atoms_for(family, v, query, alternatives)
                                 for v, _, _ in VARIANTS[family]}
                atom_keys = sorted({digest(a) for atoms in variant_atoms.values() for a in atoms})
                _rng(seed, base_id, "evidence-IDs").shuffle(atom_keys)
                atom_ids = {key: f"E{i+1}" for i, key in enumerate(atom_keys)}
                for variant, reference, relation in VARIANTS[family]:
                    atoms = variant_atoms[variant]
                    # IDs are randomly assigned independently of polarity and
                    # remain attached to a formal source across additive edits.
                    # List order is independently shuffled below.
                    atoms = [{"id": atom_ids[digest(a)], **a} for a in atoms]
                    voice = "passive" if variant == "passive_equivalent" else "active"
                    template_index = passive_template if voice == "passive" else active_template
                    evidence, specs = [], []
                    for atom in atoms:
                        template = RULE_TEMPLATES[split][voice][atom["polarity"]][template_index]
                        render_fields = dict(atom["fields"])
                        if voice == "passive":
                            render_fields["participle"] = PARTICIPLES[render_fields.pop("action")]
                        text = template.format(**render_fields)
                        evidence.append({"id": atom["id"], "text": text})
                        specs.append({"id": atom["id"], "voice": voice, "template_index": template_index})
                    _rng(seed, base_id, variant, "order").shuffle(evidence)
                    result = oracle(query, atoms)
                    case_id = variant_ids[variant]
                    public.append({"case_id": case_id, "base_id": base_id, "world_id": world_id,
                                   "split": split, "query": query_text, "evidence": evidence})
                    private.append({"case_id": case_id, "base_id": base_id, "world_id": world_id,
                                    "split": split, "family": family, "variant": variant,
                                    "reference_case_id": variant_ids[reference] if reference else None,
                                    "reference_variant": reference, "expected_relation_type": relation,
                                    "formal_query": dict(query), "formal_evidence": atoms,
                                    "query_template_index": query_template,
                                    "evidence_render_specs": specs, **result})
    _rng(seed, "public-release-order").shuffle(public)
    by_id = {g["case_id"]: g for g in private}
    private = [by_id[c["case_id"]] for c in public]
    protocol = {
        "benchmark_version": VERSION, "seed": seed, "dev_worlds": dev_worlds,
        "test_worlds": test_worlds, "scope_fields": list(FIELDS), "families": list(FAMILIES),
        "variants_per_family": {f: [v[0] for v in vs] for f, vs in VARIANTS.items()},
        "statuses": list(STATUSES), "label_origin": "formal exact-scope signed-rule construction",
        "human_annotation": False, "natural_semantic_accuracy_established": False,
        "independent_external_test": False, "authored_test_templates_locally_inspected": True,
        "reference_semantics": {
            "scope": "All six fields must match exactly; conditions are distinct atomic states.",
            "positive": "An exact-scope requirement supports the queried obligation.",
            "negative": "An exact-scope prohibition opposes the queried obligation.",
            "aggregation": "both signs=CONFLICT; positive only=SUPPORTED; negative only=CONTRADICTED; neither=INSUFFICIENT",
            "open_world": "Absence of relevant evidence is not prohibition.",
            "no_precedence": "Conflicting statements have no priority or override.",
            "atomic_actions": "Distinct action words identify distinct named operations; no synonym, subevent or free natural-language entailment is inferred. Active/passive inflection preserves a declared action.",
        },
        "split_strategy": "Disjoint full templates and domain vocabularies, shared construction families and logic.",
        "independence": "Variants share a base; bases share a world; authored grammar is shared across worlds.",
        "public_sha256": digest(public), "private_sha256": digest(private),
        "query_templates": QUERY_TEMPLATES,
        "rule_templates": {s: {v: {str(k): t for k, t in signs.items()} for v, signs in voices.items()}
                           for s, voices in RULE_TEMPLATES.items()},
        "known_grammar_parser": "Reference has the authored renderer registry; not a deployable unrestricted NL parser.",
        "evidence_ids": "Random assignment independent of polarity; stable per formal source within base; list order separately shuffled.",
        "base_objects": "Distinct natural objects per family/world, randomly assigned to avoid identical payloads across bases.",
        "limitations": [
            "Formal construction labels do not establish semantic accuracy on natural requirements.",
            "Test cases are new relative to V1/V2, but the authored generator and templates are inspected during development.",
            "Domain and template transfer does not imply unseen-family or independent external generalization.",
            "Same-word role swaps and behavioral transformations are established techniques, not a first claim.",
            "Four variants per base are correlated; shared world/grammar structure further limits inferential independence.",
            "No numeric bounds, nested logic, inference chains, retrieval, permissions, exceptions or rule priorities are tested.",
            "Specified role-binding contrasts preserve token multisets; insertion/removal, polarity and action changes can intentionally change lexical content.",
            "Three views per world target role binding despite lexical overlap: a reversed obligation, a reversed prohibition, and a reversed negative distractor. Action words are atomic labels under the task semantics, not unrestricted natural-language predicates.",
        ],
    }
    result = {"public_cases": public, "private_labels": private, "protocol": protocol}
    integrity_checks(result)
    return result


def _tokens(text):
    return Counter(re.findall(r"[a-z0-9]+", text.lower()))


def integrity_checks(data):
    public, private, protocol = data["public_cases"], data["private_labels"], data["protocol"]
    assert public and len(public) == len(private)
    assert len({c["case_id"] for c in public}) == len(public)
    labels = {g["case_id"]: g for g in private}
    assert len(labels) == len(private) and set(labels) == {c["case_id"] for c in public}
    groups = defaultdict(dict)
    vocabulary = {s: {f: set() for f in FIELDS} for s in ("dev", "test")}
    all_text = {"dev": set(), "test": set()}
    counts = {"dev": Counter(), "test": Counter()}
    payload_base = {}
    for case in public:
        assert set(case) == PUBLIC_KEYS, "Hidden metadata in public case"
        assert all(set(e) == {"id", "text"} for e in case["evidence"])
        gold = labels[case["case_id"]]
        assert all(case[k] == gold[k] for k in ("case_id", "base_id", "world_id", "split"))
        assert gold["family"] in FAMILIES
        payload = canonical({"query": case["query"], "evidence": case["evidence"]})
        assert payload not in payload_base or payload_base[payload] == case["base_id"], "Identical input payload across different bases"
        payload_base[payload] = case["base_id"]
        expected = oracle(gold["formal_query"], gold["formal_evidence"])
        assert all(expected[k] == gold[k] for k in expected), "Reference mismatch"
        q = parse_sentence(case["query"], case["split"], "query")
        assert q["fields"] == gold["formal_query"] and q["polarity"] == 1
        atoms = {a["id"]: a for a in gold["formal_evidence"]}
        assert set(atoms) == {e["id"] for e in case["evidence"]}
        assert len(case["evidence"]) == len(atoms)
        parsed_atoms = []
        for item in case["evidence"]:
            parsed = parse_sentence(item["text"], case["split"])
            atom = atoms[item["id"]]
            assert parsed["fields"] == atom["fields"] and parsed["polarity"] == atom["polarity"], "Renderer roundtrip failed"
            parsed_atoms.append({"id": item["id"], "fields": parsed["fields"], "polarity": parsed["polarity"]})
            all_text[case["split"]].add(item["text"])
        assert oracle(q["fields"], parsed_atoms) == expected
        all_text[case["split"]].add(case["query"])
        for fields in [gold["formal_query"]] + [a["fields"] for a in gold["formal_evidence"]]:
            for field in FIELDS:
                vocabulary[case["split"]][field].add(fields[field])
        counts[case["split"]][gold["expected_status"]] += 1
        assert gold["variant"] not in groups[case["base_id"]]
        groups[case["base_id"]][gold["variant"]] = case
    for field in FIELDS:
        assert not vocabulary["dev"][field] & vocabulary["test"][field], "Dev/test field value overlap"
    assert not all_text["dev"] & all_text["test"], "Rendered split overlap"
    assert set(QUERY_TEMPLATES["dev"]).isdisjoint(QUERY_TEMPLATES["test"])
    dev_templates = {t for _, _, _, _, t in _registry("evidence", "dev")}
    test_templates = {t for _, _, _, _, t in _registry("evidence", "test")}
    assert dev_templates.isdisjoint(test_templates)
    role_pairs = 0
    negative_role_pairs = 0
    negative_distractor_pairs = 0
    for base, variants in groups.items():
        reference = next(iter(variants.values()))
        family = labels[reference["case_id"]]["family"]
        assert set(variants) == {x[0] for x in VARIANTS[family]}
        assert len({c["world_id"] for c in variants.values()}) == 1
        assert len({c["query"] for c in variants.values()}) == 1
        for variant, ref, relation in VARIANTS[family]:
            case = variants[variant]
            gold = labels[case["case_id"]]
            assert gold["expected_relation_type"] == relation
            if ref:
                rg = labels[variants[ref]["case_id"]]
                assert gold["reference_case_id"] == rg["case_id"]
                assert (gold["expected_status"] == rg["expected_status"]) == (relation == "meaning_preserving")
        if family == "role_binding":
            positive = variants["matching_obligation"]
            swapped = variants["sender_recipient_swap"]
            assert _tokens(positive["query"]) == _tokens(swapped["query"])
            assert _tokens(positive["evidence"][0]["text"]) == _tokens(swapped["evidence"][0]["text"]), "Role pair lexical shortcut"
            assert labels[positive["case_id"]]["expected_status"] == "SUPPORTED"
            assert labels[swapped["case_id"]]["expected_status"] == "INSUFFICIENT"
            role_pairs += 1
        if family == "scope_binding":
            matching = variants["matching_prohibition"]
            swapped = variants["swapped_roles_prohibition"]
            matching_gold = labels[matching["case_id"]]
            swapped_gold = labels[swapped["case_id"]]
            assert _tokens(matching["query"]) == _tokens(swapped["query"])
            assert _tokens(matching["evidence"][0]["text"]) == _tokens(swapped["evidence"][0]["text"]), "Negative role pair lexical shortcut"
            assert matching_gold["expected_status"] == "CONTRADICTED"
            assert swapped_gold["expected_status"] == "INSUFFICIENT"
            query_scope = swapped_gold["formal_query"]
            reversed_scope = swapped_gold["formal_evidence"][0]["fields"]
            assert reversed_scope["sender"] == query_scope["recipient"]
            assert reversed_scope["recipient"] == query_scope["sender"]
            assert all(reversed_scope[f] == query_scope[f] for f in FIELDS if f not in ("sender", "recipient"))
            assert swapped_gold["formal_evidence"][0]["polarity"] == -1
            negative_role_pairs += 1
        if family == "evidence_change":
            case = variants["add_irrelevant_prohibition"]
            gold = labels[case["case_id"]]
            query_scope = gold["formal_query"]
            atoms = {a["id"]: a for a in gold["formal_evidence"]}
            irrelevant_negative = next(a for a in atoms.values() if a["polarity"] == -1)
            reversed_scope = irrelevant_negative["fields"]
            assert reversed_scope["sender"] == query_scope["recipient"]
            assert reversed_scope["recipient"] == query_scope["sender"]
            assert all(reversed_scope[f] == query_scope[f] for f in FIELDS if f not in ("sender", "recipient"))
            actual_text = next(e["text"] for e in case["evidence"] if e["id"] == irrelevant_negative["id"])
            spec = next(s for s in gold["evidence_render_specs"] if s["id"] == irrelevant_negative["id"])
            template = RULE_TEMPLATES[case["split"]][spec["voice"]][-1][spec["template_index"]]
            render_values = dict(query_scope)
            if spec["voice"] == "passive":
                render_values["participle"] = PARTICIPLES[render_values.pop("action")]
            matching_negative_text = template.format(**render_values)
            assert _tokens(actual_text) == _tokens(matching_negative_text), "Appended role-negative distractor does not preserve words"
            assert gold["expected_status"] == "SUPPORTED"
            assert oracle(query_scope, [{"id": "matching-positive", "fields": query_scope, "polarity": 1},
                                        {"id": "matching-negative", "fields": query_scope, "polarity": -1}])["expected_status"] == "CONFLICT"
            negative_distractor_pairs += 1
    assert protocol["public_sha256"] == digest(public) and protocol["private_sha256"] == digest(private)
    return {"passed": True, "public_views": len(public), "base_scenarios": len(groups),
            "dev_views": sum(c["split"] == "dev" for c in public),
            "test_views": sum(c["split"] == "test" for c in public),
            "role_swap_same_word_pairs": role_pairs,
            "negative_role_swap_same_word_pairs": negative_role_pairs,
            "role_negative_distractor_same_word_checks": negative_distractor_pairs,
            "status_counts": {s: dict(v) for s, v in counts.items()},
            "public_sha256": protocol["public_sha256"], "private_sha256": protocol["private_sha256"]}


def self_test():
    """Hand-written semantics plus renderer/generator isolation regressions."""
    checks = 0
    q = {"system": "test service", "sender": "person Ada", "recipient": "person Ben",
         "action": "transmit", "object": "test ledger", "condition": "normal mode"}
    def atom(eid, sign, **changes):
        return {"id": eid, "fields": {**q, **changes}, "polarity": sign}
    for evidence, expected in [([], "INSUFFICIENT"), ([atom("1", 1)], "SUPPORTED"),
                               ([atom("1", -1)], "CONTRADICTED"),
                               ([atom("1", 1), atom("2", -1)], "CONFLICT"),
                               ([atom("1", 1), atom("2", 1)], "SUPPORTED"),
                               ([atom("1", -1, action="deliver")], "INSUFFICIENT"),
                               ([atom("1", 1, sender="person Ben", recipient="person Ada")], "INSUFFICIENT"),
                               ([atom("1", -1, sender="person Ben", recipient="person Ada")], "INSUFFICIENT"),
                               ([atom("1", 1), atom("2", -1, sender="person Ben", recipient="person Ada")], "SUPPORTED")]:
        assert oracle(q, evidence)["expected_status"] == expected
        checks += 1
    for field in FIELDS:
        replacement = "different field" if field != "action" else "deliver"
        assert oracle(q, [atom("x", -1, **{field: replacement})])["expected_status"] == "INSUFFICIENT"
        checks += 1
    evidence = [atom("1", 1), atom("2", -1, action="deliver")]
    assert oracle(q, evidence) == oracle(q, list(reversed(evidence)))
    checks += 1
    try:
        oracle(q, [atom("x", 1), atom("x", -1)])
    except ValueError:
        checks += 1
    else:
        raise AssertionError("Duplicate evidence ID accepted")
    for split in ("dev", "test"):
        for _, _, sign, _, template in _registry("evidence", split):
            values = dict(q)
            if "{participle}" in template:
                values["participle"] = PARTICIPLES[values.pop("action")]
            parsed = parse_sentence(template.format(**values), split)
            assert parsed["fields"] == q and parsed["polarity"] == sign
            checks += 1
    data = generate(dev_worlds=1, test_worlds=2)
    result = integrity_checks(data)
    assert result["dev_views"] == 16 and result["test_views"] == 32
    checks += 1
    assert result["role_swap_same_word_pairs"] == 3
    assert result["negative_role_swap_same_word_pairs"] == 3
    assert result["role_negative_distractor_same_word_checks"] == 3
    checks += 3
    assert generate(dev_worlds=1, test_worlds=2) == data
    checks += 1
    assert generate(seed=2026110304, dev_worlds=1, test_worlds=2)["protocol"]["public_sha256"] != data["protocol"]["public_sha256"]
    checks += 1
    assert len({c["base_id"] for c in data["public_cases"]}) == 12
    checks += 1
    for kwargs in ({"seed": "x"}, {"dev_worlds": 0}, {"test_worlds": -1}):
        try:
            generate(**kwargs)
        except ValueError:
            checks += 1
        else:
            raise AssertionError("Invalid generator configuration accepted")
    return {"passed": True, "checks": checks, "benchmark_version": VERSION}


if __name__ == "__main__":
    print(json.dumps(self_test(), indent=2))
    print(json.dumps(integrity_checks(generate()), indent=2))
