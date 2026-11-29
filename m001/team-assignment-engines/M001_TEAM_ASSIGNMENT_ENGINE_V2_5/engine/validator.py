#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""V2 deterministic research-team governance validator.

Diagnostic control only. It does not appoint people, authorize recruitment,
authorize field validation, configure storage or modify governance records.
"""
from dataclasses import asdict, dataclass
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import unicodedata

try:  # Full JSON Schema validation is preferred when locally installed.
    import jsonschema
    _JSONSCHEMA_AVAILABLE = True
except ImportError:  # Deterministic documented subset fallback; no installs.
    jsonschema = None
    _JSONSCHEMA_AVAILABLE = False

ROOT = Path(__file__).resolve().parents[1]
SEVERITY_ORDER = {'ERROR': 0, 'WARNING': 1, 'INFO': 2}

# V2.1 N-15: schema/reference failures are input-condition errors, not validator bugs.
_SCHEMA_EXCEPTION_TYPES = []
if _JSONSCHEMA_AVAILABLE:
    _SCHEMA_EXCEPTION_TYPES.append(jsonschema.exceptions.SchemaError)
    try:  # jsonschema >= 4.18 delegates reference resolution to `referencing`.
        from referencing.exceptions import (  # type: ignore
            PointerToNowhere, Unresolvable, NoSuchResource, InvalidAnchor,
        )
        _SCHEMA_EXCEPTION_TYPES.extend(
            [PointerToNowhere, Unresolvable, NoSuchResource, InvalidAnchor])
    except ImportError:
        pass
    for _name in ('RefResolutionError', '_WrappedReferencingError'):
        _t = getattr(jsonschema.exceptions, _name, None)
        if isinstance(_t, type) and _t not in _SCHEMA_EXCEPTION_TYPES:
            _SCHEMA_EXCEPTION_TYPES.append(_t)
_SCHEMA_EXCEPTION_TYPES = tuple(_SCHEMA_EXCEPTION_TYPES)


def brief(exc, limit=180):
    """Short, stable one-line description of an exception for structured output."""
    text = str(exc).splitlines()[0] if str(exc) else ''
    if len(text) > limit:
        text = text[:limit] + '...[truncated]'
    return '%s: %s' % (type(exc).__name__, text)


# Unicode content policy (V2.3 D-02).
# NON-CONTENT categories are characters that cannot by themselves constitute
# substantive decision text: controls (Cc), formats (Cf), separators (Zs/Zl/Zp),
# combining marks without a base (Mn/Mc/Me), private use (Co), unassigned (Cn)
# and surrogates (Cs). A string is meaningful only if it contains at least one
# character from a base category: letter (L*), number (N*), punctuation (P*) or
# symbol (S*). This deliberately keeps marks and format characters inside real
# text (Indic conjuncts with virama, RTL marks, ZWJ emoji) valid, while rejecting
# strings made only of floating diacritics, variation selectors, invisible
# formats, private-use/unassigned code points or escaped surrogates.
NON_CONTENT_CATEGORIES = frozenset(
    ('Cc', 'Cf', 'Zs', 'Zl', 'Zp', 'Mn', 'Mc', 'Me', 'Co', 'Cn', 'Cs'))
BASE_CATEGORY_PREFIXES = ('L', 'N', 'P', 'S')
# D-04: Hangul filler code points are category Lo but have no visible glyph.
GLYPLESS_CODEPOINTS = frozenset(('\u115f', '\u1160', '\u3164', '\uffa0'))

# Evidence types whose role binding is required by appointment governance.
ROLE_REQUIRED_EVIDENCE_TYPES = frozenset(
    ('CANDIDATE_ACCEPTANCE', 'PRODUCT_OWNER_APPROVAL',
     'FORMAL_APPOINTMENT', 'ONBOARDING'))


def meaningful_text(value):
    """True only when the string contains at least one base content character.

    V2.3 D-02: never trims, normalises, strips or rewrites the input; it only
    classifies it. Distinct identities and evidence text remain untouched.
    """
    if not isinstance(value, str):
        return False
    return any(unicodedata.category(ch).startswith(BASE_CATEGORY_PREFIXES)
               and ch not in GLYPLESS_CODEPOINTS for ch in value)


def identity_subject(ref, role):
    """Canonical subject for a role-bound appointment decision."""
    return '%s:%s' % (ref, role)


def identity_keys(ref):
    """Conservative detection keys for equivalent candidate references.

    V2.4 ID-02: detection only. No reference is rewritten, merged or normalized
    into state. NFC+casefold and NFKC+casefold are checked; full Unicode
    confusable mapping remains an unresolved policy decision and is documented
    in the remediation report.
    """
    if not isinstance(ref, str):
        return ()
    stripped = ''.join(ch for ch in ref if unicodedata.category(ch) != 'Cf')
    return (unicodedata.normalize('NFC', ref).casefold(),
            unicodedata.normalize('NFKC', ref).casefold(),
            unicodedata.normalize('NFC', stripped).casefold())


def source_digest(content):
    """Deterministic SHA-256 of the immutable source content bytes."""
    return hashlib.sha256(content.encode('utf-8')).hexdigest().upper()


class DuplicateKeyError(ValueError):
    pass


@dataclass(frozen=True)
class Issue:
    severity: str
    code: str
    dimension: str = ''
    role: str = ''
    candidate: str = ''
    message: str = ''

    def to_dict(self):
        return asdict(self)


@dataclass
class ValidationResult:
    dimensions: dict
    issues: list
    stage_b_role_ready: bool
    recruitment_authorized: bool = False
    field_validation_authorized: bool = False

    @property
    def errors(self):
        return [i for i in self.issues if i.severity == 'ERROR']

    @property
    def warnings(self):
        return [i for i in self.issues if i.severity == 'WARNING']

    def sorted_issues(self):
        return sorted(self.issues, key=lambda i: (
            SEVERITY_ORDER.get(i.severity, 9), i.code, i.dimension, i.role, i.candidate, i.message))

    def to_dict(self):
        return {
            'stage_b_role_ready': self.stage_b_role_ready,
            'recruitment_authorized': self.recruitment_authorized,
            'field_validation_authorized': self.field_validation_authorized,
            'dimensions': dict(sorted(self.dimensions.items())),
            'blocking_error_count': len(self.errors),
            'warning_count': len(self.warnings),
            'issues': [i.to_dict() for i in self.sorted_issues()]
        }


def load_json_strict(path):
    """Load JSON with duplicate-key rejection and stable input error codes."""
    p = Path(path)
    try:
        raw = p.read_bytes()
    except OSError as exc:
        raise ValueError('E-FILE-NOT-FOUND: %s' % exc.__class__.__name__)
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:
        raise ValueError('E-ENCODING-INVALID: invalid UTF-8')
    def no_dupes(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise DuplicateKeyError('E-DUPLICATE-JSON-KEY: %s' % k)
            out[k] = v
        return out
    try:
        return json.loads(text, object_pairs_hook=no_dupes)
    except DuplicateKeyError:
        raise
    except json.JSONDecodeError:
        raise ValueError('E-JSON-INVALID: malformed JSON')


def load_policy(path=None):
    return load_json_strict(path or ROOT / 'policy' / 'role_constraints.json')


def load_schema(path=None):
    return load_json_strict(path or ROOT / 'schemas' / 'team_assignment.schema.json')


def validate_schema(instance, schema, path='$'):
    """Documented standard-library subset validator.

    Supports $ref, type, required, properties, additionalProperties (false or
    schema), enum, and items. It does not support full JSON Schema keywords.
    """
    errors = []

    def resolve(ref):
        if not ref.startswith('#/'):
            return None
        node = schema
        for part in ref[2:].split('/'):
            node = node.get(part) if isinstance(node, dict) else None
            if node is None:
                return None
        return node

    def type_ok(value, expected):
        tlist = expected if isinstance(expected, list) else [expected]
        mapping = {'object': dict, 'array': list, 'string': str,
                   'boolean': bool, 'null': type(None)}
        for t in tlist:
            if t == 'number':
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    return True
            elif t == 'integer':
                if isinstance(value, int) and not isinstance(value, bool):
                    return True
            elif t in mapping and isinstance(value, mapping[t]):
                if t != 'boolean' or isinstance(value, bool):
                    return True
        return False

    def walk(value, sch, loc):
        if '$ref' in sch:
            target = resolve(sch['$ref'])
            if target is None:
                errors.append('%s: unresolved $ref %s' % (loc, sch['$ref']))
                return
            walk(value, target, loc)
            return
        if 'type' in sch and not type_ok(value, sch['type']):
            errors.append('%s: type mismatch' % loc)
            return
        if 'enum' in sch and value not in sch['enum']:
            errors.append('%s: enum mismatch' % loc)
        if isinstance(value, dict):
            for key in sch.get('required', []):
                if key not in value:
                    errors.append('%s: missing %s' % (loc, key))
            props = sch.get('properties', {})
            extra = sch.get('additionalProperties', True)
            for key, val in value.items():
                if key in props:
                    walk(val, props[key], '%s.%s' % (loc, key))
                elif extra is False:
                    errors.append('%s: unexpected %s' % (loc, key))
                elif isinstance(extra, dict):
                    walk(val, extra, '%s.%s' % (loc, key))
        if isinstance(value, list) and 'items' in sch:
            for idx, item in enumerate(value):
                walk(item, sch['items'], '%s[%d]' % (loc, idx))

    walk(instance, schema, path)
    return errors


def structural_schema_errors(instance, schema):
    """Full JSON Schema (Draft 2020-12) when available; subset otherwise.

    V2.1 N-15: schema/reference/input failures become stable E-SCHEMA* messages
    and never escape as raw exceptions. Unexpected engine programming errors
    are not swallowed: only the narrow schema/reference exception classes and
    basic container/type errors from a malformed schema or instance are handled.
    """
    if _JSONSCHEMA_AVAILABLE:
        try:
            cls = jsonschema.validators.validator_for(schema)
            cls.check_schema(schema)
            errors = sorted(
                cls(schema).iter_errors(instance),
                key=lambda e: (tuple((type(p).__name__, str(p)) for p in e.absolute_path), e.message))
            return ['E-SCHEMA: %s: %s' %
                    ('/'.join(str(p) for p in e.absolute_path) or '$', e.message)
                    for e in errors]
        except _SCHEMA_EXCEPTION_TYPES as exc:
            return ['E-SCHEMA-REFERENCE: %s' % brief(exc)]
        except (TypeError, AttributeError, ValueError, KeyError) as exc:
            return ['E-SCHEMA-INVALID: %s' % brief(exc)]
    try:
        return ['E-SCHEMA: %s' % err for err in validate_schema(instance, schema)]
    except (TypeError, AttributeError, ValueError, KeyError) as exc:
        return ['E-SCHEMA-INVALID: %s' % brief(exc)]


def valid_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return False
    return dt.tzinfo is not None and dt.utcoffset() is not None


def parse_timestamp(value):
    if not valid_timestamp(value):
        return None
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def pair_key(roles):
    return '+'.join(sorted(set(roles)))


def evidence_check(evidence, eid, expected_type, subject, dimension, issues, code_prefix='E-EVIDENCE'):
    """Resolve an evidence reference and enforce its structural guarantees.

    V2.1 additions: registry-key/evidence_id consistency, revocation and the
    requirement that the identity reference itself be a non-empty string.
    """
    if not isinstance(eid, str) or not eid.strip():
        issues.append(Issue('ERROR', code_prefix + '-MISSING', dimension,
                            message='Evidence reference is empty or not a string'))
        return None
    record = evidence.get(eid)
    if not isinstance(record, dict):
        issues.append(Issue('ERROR', code_prefix + '-UNKNOWN', dimension,
                            message='Unknown evidence id %s' % eid))
        return None
    if record.get('evidence_id') != eid:
        issues.append(Issue('ERROR', code_prefix + '-ID-MISMATCH', dimension,
                            message='Evidence id field does not match registry key: %s' % eid))
    if record.get('revoked') is True or record.get('revoked_at') is not None:
        issues.append(Issue('ERROR', code_prefix + '-REVOKED', dimension,
                            message='Evidence is revoked: %s' % eid))
    if record.get('evidence_type') != expected_type:
        issues.append(Issue('ERROR', code_prefix + '-TYPE', dimension,
                            message='Invalid evidence type for %s' % eid))
    if record.get('verification_status') != 'VERIFIED':
        issues.append(Issue('ERROR', code_prefix + '-UNVERIFIED', dimension,
                            message='Evidence not verified: %s' % eid))
    if not record.get('source_ref') or not meaningful_text(record.get('recording_authority')):
        issues.append(Issue('ERROR', code_prefix + '-INCOMPLETE', dimension,
                            message='Evidence missing source or recording authority: %s' % eid))
    if not valid_timestamp(record.get('timestamp')):
        issues.append(Issue('ERROR', 'E-TIMESTAMP-INVALID', dimension,
                            message='Evidence timestamp invalid or naive: %s' % eid))
    if subject and record.get('subject') != subject:
        issues.append(Issue('ERROR', code_prefix + '-SUBJECT', dimension,
                            message='Evidence subject mismatch: %s' % eid))
    h = record.get('content_hash')
    if h is not None and not re.fullmatch(r'[0-9a-fA-F]{64}', str(h)):
        issues.append(Issue('ERROR', code_prefix + '-HASH', dimension,
                            message='Invalid content hash: %s' % eid))
    return record


def acceptance_evidence_check(evidence, rec, ref, role, issues, used_decisions):
    """V2.1 N-03: bind acceptance evidence to one exact candidate and role.

    The evidence record must prove acceptance for this appointment: exact
    candidate ref and role in its subject, matching role and appointment_ref
    fields, a distinct decision reference, verified status, timezone-aware
    timestamp, recording authority and a non-revoked record.
    """
    subject = identity_subject(ref, role)
    record = evidence_check(evidence, rec.get('evidence_id'), 'CANDIDATE_ACCEPTANCE',
                            subject, 'evidence_integrity', issues,
                            code_prefix='E-EVIDENCE')
    if record is None:
        return
    if record.get('role') != role:
        issues.append(Issue('ERROR', 'E-ACCEPTANCE-ROLE', 'evidence_integrity', role=role,
                            candidate=str(ref),
                            message='Acceptance evidence is for a different role'))
    if record.get('appointment_ref') != subject:
        issues.append(Issue('ERROR', 'E-ACCEPTANCE-APPOINTMENT', 'evidence_integrity', role=role,
                            candidate=str(ref),
                            message='Acceptance evidence is for a different appointment'))
    decision_ref = record.get('decision_ref')
    if not meaningful_text(decision_ref):
        issues.append(Issue('ERROR', 'E-ACCEPTANCE-DECISION', 'evidence_integrity', role=role,
                            candidate=str(ref),
                            message='Acceptance decision reference is missing or empty'))
    else:
        if decision_ref in used_decisions and used_decisions[decision_ref] != subject:
            issues.append(Issue('ERROR', 'E-ACCEPTANCE-DECISION-REUSED', 'evidence_integrity',
                                role=role, candidate=str(ref),
                                message='Acceptance decision reference reused for another appointment'))
        used_decisions[decision_ref] = subject


def source_registry_check(sources, issues):
    """Verify source bytes, digests and immutable content identity.

    V2.5 NEW-D05-01: content identity is the internally computed digest, not
    the mutable source_id. Identical bytes registered under a second id are
    a duplicate-content defect, not a new source artifact.
    """
    out = {}
    content_index = {}
    for sid, rec in sources.items():
        if not isinstance(rec, dict):
            issues.append(Issue('ERROR', 'E-SOURCE-RECORD', 'evidence_integrity',
                                candidate=str(sid), message='Invalid source record'))
            continue
        content = rec.get('content')
        expected = rec.get('content_hash')
        if not isinstance(content, str):
            issues.append(Issue('ERROR', 'E-SOURCE-CONTENT', 'evidence_integrity',
                                candidate=str(sid), message='Source content is not a string'))
            continue
        try:
            actual = source_digest(content)
        except UnicodeEncodeError:
            issues.append(Issue('ERROR', 'E-SOURCE-CONTENT', 'evidence_integrity',
                                candidate=str(sid), message='Source content cannot be encoded for hashing'))
            continue
        if not isinstance(expected, str) or actual != expected.upper():
            issues.append(Issue('ERROR', 'E-SOURCE-HASH-INVALID', 'evidence_integrity',
                                candidate=str(sid), message='Source digest does not match source content'))
        if rec.get('source_id') != sid:
            issues.append(Issue('ERROR', 'E-SOURCE-ID-MISMATCH', 'evidence_integrity',
                                candidate=str(sid), message='Source id field does not match registry key'))
        prior_sid = content_index.get(actual)
        if prior_sid is not None and prior_sid != sid:
            issues.append(Issue('ERROR', 'E-SOURCE-CONTENT-DUPLICATE', 'evidence_integrity',
                                candidate=str(sid),
                                message='Source bytes are identical to source %s under a different id' % prior_sid))
            if sources.get(prior_sid, {}).get('authored_at') != rec.get('authored_at'):
                issues.append(Issue('ERROR', 'E-SOURCE-REUSE-REQUIRES-REVIEW', 'evidence_integrity',
                                    candidate=str(sid),
                                    message='Duplicate content has different provenance; reuse requires recorded approval'))
        else:
            content_index[actual] = sid
        out[sid] = rec
    return out, content_index


def check_source_attribution(evidence, sources, content_index, issues):
    """Bind each source digest to one candidate/role attribution context."""
    attribution = {}
    primary = {}
    for eid, rec in evidence.items():
        if not isinstance(rec, dict) or rec.get('derived_from'):
            continue
        src = sources.get(rec.get('source_id'))
        if src is None:
            continue
        try:
            digest = source_digest(src['content']) if isinstance(src.get('content'), str) else src.get('content_hash')
        except UnicodeEncodeError:
            continue
        subject = rec.get('subject') if isinstance(rec.get('subject'), str) else ''
        candidate = subject.split(':', 1)[0] if ':' in subject else ''
        pair = (candidate, rec.get('role'))
        if digest in attribution and attribution[digest] != pair:
            issues.append(Issue('ERROR', 'E-SOURCE-ATTRIBUTION-MISMATCH', 'evidence_integrity',
                                candidate=str(candidate),
                                message='Source content is attributed to a different candidate or role in evidence %s' % eid))
        else:
            attribution[digest] = pair
            primary[digest] = eid


def check_derived_lineage(evidence, issues):
    """Reject self-reference, unverified parents and cyclic derived_from chains."""
    for eid, rec in evidence.items():
        if not isinstance(rec, dict):
            continue
        parent = rec.get('derived_from')
        if parent is None:
            continue
        if parent == eid:
            issues.append(Issue('ERROR', 'E-EVIDENCE-DERIVED-CYCLE', 'evidence_integrity',
                                message='Evidence %s derives from itself' % eid))
            continue
        parent_rec = evidence.get(parent)
        if not isinstance(parent_rec, dict):
            continue
        if parent_rec.get('verification_status') != 'VERIFIED':
            issues.append(Issue('ERROR', 'E-EVIDENCE-DERIVED-UNVERIFIED', 'evidence_integrity',
                                message='Evidence %s derives from an unverified parent' % eid))
        seen = {eid}
        node = parent
        while node is not None and node in evidence:
            if node in seen:
                issues.append(Issue('ERROR', 'E-EVIDENCE-DERIVED-CYCLE', 'evidence_integrity',
                                    message='Derived-from cycle involving evidence %s' % eid))
                break
            seen.add(node)
            node = evidence[node].get('derived_from') if isinstance(evidence[node], dict) else None


def alias_registry_check(aliases, evidence, candidates, issues):
    """Explicit, evidence-backed alias-to-canonical identity resolution."""
    out = {}
    for aid, rec in aliases.items():
        if not isinstance(rec, dict):
            issues.append(Issue('ERROR', 'E-ALIAS-RECORD', 'candidate data', candidate=str(aid),
                                message='Invalid alias record'))
            continue
        alias_ref = rec.get('alias_ref')
        canonical = rec.get('canonical_ref')
        if alias_ref != aid or not meaningful_text(alias_ref):
            issues.append(Issue('ERROR', 'E-ALIAS-REF-INVALID', 'candidate data', candidate=str(aid),
                                message='Alias reference is invalid or does not match its key'))
        if canonical not in candidates or candidates.get(canonical, {}).get('active') is not True:
            issues.append(Issue('ERROR', 'E-ALIAS-CANONICAL-UNKNOWN', 'candidate data',
                                candidate=str(alias_ref), message='Alias canonical candidate is unknown or inactive'))
        eid = rec.get('evidence_id')
        erec = evidence.get(eid) if isinstance(eid, str) else None
        if (rec.get('active') is not True or not isinstance(erec, dict) or
                erec.get('evidence_type') != 'IDENTITY_ALIAS' or
                erec.get('verification_status') != 'VERIFIED' or
                erec.get('subject') != canonical):
            issues.append(Issue('ERROR', 'E-ALIAS-UNVERIFIED', 'candidate data',
                                candidate=str(alias_ref), message='Alias lacks verified binding evidence'))
        prior = out.get(alias_ref)
        if prior is not None and prior != canonical:
            issues.append(Issue('ERROR', 'E-ALIAS-CONFLICT', 'candidate data',
                                candidate=str(alias_ref), message='Conflicting alias mappings'))
        out[alias_ref] = canonical
    return out


def resolve_identity(ref, aliases):
    """Resolve a candidate reference through explicit aliases (no inference)."""
    return aliases.get(ref, ref) if isinstance(ref, str) else ref


def candidate_registry_check(candidates, policy, issues):
    seen = {}
    collision_keys = {}
    for key, rec in candidates.items():
        if not isinstance(rec, dict):
            issues.append(Issue('ERROR','E-CANDIDATE-RECORD','candidate data',candidate=key,message='Invalid candidate record'))
            continue
        ref = rec.get('candidate_ref')
        # V2.2 N-12: identity references must be visually substantive and
        # exactly equal to their registry key; no trimming or coercion.
        if not meaningful_text(ref) or (isinstance(ref, str) and ref != ref.strip()):
            issues.append(Issue('ERROR','E-CANDIDATE-REF-INVALID','candidate data',
                                candidate=str(ref),
                                message='Candidate reference is empty, whitespace-only or padded'))
        if ref != key or not ref:
            issues.append(Issue('ERROR','E-CANDIDATE-DUPLICATE','candidate data',candidate=key,message='Candidate key/reference mismatch'))
        if ref in seen:
            issues.append(Issue('ERROR','E-CANDIDATE-DUPLICATE','candidate data',candidate=ref,message='Duplicate candidate identity'))
        for norm_key in identity_keys(ref):
            prior = collision_keys.get(norm_key)
            if prior is not None and prior != ref:
                issues.append(Issue('ERROR', 'E-CANDIDATE-IDENTITY-COLLISION', 'candidate data',
                                    candidate=str(ref),
                                    message='Candidate reference is normalization-equivalent to another identity'))
            collision_keys[norm_key] = ref
        seen[ref] = rec
        if rec.get('active') is not True:
            issues.append(Issue('ERROR','E-CANDIDATE-INACTIVE','candidate data',candidate=ref,message='Candidate registry entry inactive'))
    return seen


def validate_state(state, policy=None, schema=None):
    policy = policy or load_policy()
    schema = schema or load_schema()
    issues = []
    roles = policy['roles']
    formal_states = set(policy['formal_appointment_states'])
    dims = {k: 'PASS' for k in policy['stage_b_dimensions']}
    dims['structural_topology_validity'] = 'PASS'

    def dim(name):
        if name not in dims:
            dims[name] = 'PASS'

    def fail(dimension, code, role='', candidate='', message=''):
        issues.append(Issue('ERROR', code, dimension, role, candidate, message))
        if dimension in dims:
            dims[dimension] = 'FAIL'

    if not isinstance(state, dict):
        fail('structural_topology_validity', 'E-SCHEMA-INVALID',
             message='Assignment state is not a JSON object')
        return ValidationResult({k: 'FAIL' for k in dims}, issues, False)

    # V2.1 N-15: schema failure is terminal. Nothing below may dereference a
    # value that has not been proven to match the schema.
    schema_errors = structural_schema_errors(state, schema)
    if schema_errors:
        for err in schema_errors:
            code = 'E-SCHEMA'
            if err.startswith('E-SCHEMA-REFERENCE:'):
                code = 'E-SCHEMA-REFERENCE'
            elif err.startswith('E-SCHEMA-INVALID:'):
                code = 'E-SCHEMA-INVALID'
            fail('structural_topology_validity', code, message=err)
        return ValidationResult({k: 'FAIL' for k in dims}, issues, False)

    governance = state.get('governance', {})
    # No positive authorization may be inferred.
    if governance.get('recruitment') != 'UNAUTHORIZED' or governance.get('field_validation') != 'NOT_STARTED':
        fail('structural_topology_validity','E-AUTHORIZATION-STATE',message='Invalid authorization governance state')

    topology = state.get('topology', {})
    if topology.get('status') != 'APPROVED' and policy.get('require_topology_approved_for_stage_b'):
        fail('structural_topology_validity','E-TOPOLOGY-UNAPPROVED',message='Topology is PROPOSED; Stage B role readiness blocked')

    evidence = state.get('evidence', {}) if isinstance(state.get('evidence', {}), dict) else {}
    sources, content_index = source_registry_check(
        state.get('sources', {}) if isinstance(state.get('sources', {}), dict) else {}, issues)
    seen_evidence = {}
    seen_sources = {}
    for eid, rec in evidence.items():
        if not isinstance(rec, dict):
            fail('evidence_integrity','E-EVIDENCE-RECORD',message='Invalid evidence record %s' % eid)
            continue
        # V2.3 D-03: canonical signature uses the six fields from the canonical
        # finding. Role/appointment/decision metadata is validated separately so
        # altering an unvalidated field cannot evade duplicate detection.
        signature = (rec.get('evidence_type'), rec.get('source_ref'),
                     rec.get('recording_authority'), rec.get('timestamp'),
                     rec.get('subject'), rec.get('content_hash'))
        prior = seen_evidence.get(signature)
        if prior is not None:
            fail('evidence_integrity','E-EVIDENCE-DUPLICATE',
                 message='Evidence record %s duplicates %s' % (eid, prior))
        else:
            seen_evidence[signature] = eid

        source_id = rec.get('source_id') or rec.get('source_ref')
        source = sources.get(source_id)
        if source is None:
            fail('evidence_integrity', 'E-SOURCE-UNKNOWN',
                 message='Evidence %s references an unknown source artifact' % eid)
        else:
            if rec.get('content_hash') != source.get('content_hash'):
                fail('evidence_integrity', 'E-SOURCE-HASH-MISMATCH',
                     message='Evidence %s hash does not match its source digest' % eid)
            source_key = (source_id, source.get('content_hash'))
            if source_key in seen_sources and not rec.get('derived_from'):
                fail('evidence_integrity', 'E-EVIDENCE-CLONE',
                     message='Evidence %s clones source %s without an explicit derived_from reference'
                     % (eid, source_id))
            seen_sources[source_key] = eid
            authored = parse_timestamp(source.get('authored_at'))
            acquired = parse_timestamp(rec.get('acquired_at'))
            recorded = parse_timestamp(rec.get('recorded_at'))
            if authored is None or acquired is None or recorded is None:
                fail('evidence_integrity', 'E-EVIDENCE-TIMESTAMP-MISSING',
                     message='Evidence %s lacks authored/acquired/recorded timezone-aware timestamps' % eid)
            elif not (authored <= acquired <= recorded):
                fail('evidence_integrity', 'E-EVIDENCE-STALE',
                     message='Evidence %s has contradictory source/acquisition/recording chronology' % eid)
            if rec.get('timestamp') != rec.get('acquired_at'):
                fail('evidence_integrity', 'E-EVIDENCE-TIMESTAMP-MISMATCH',
                     message='Evidence %s timestamp differs from its acquisition time' % eid)
        derived = rec.get('derived_from')
        if derived is not None and derived not in evidence:
            fail('evidence_integrity', 'E-EVIDENCE-DERIVED-UNKNOWN',
                 message='Evidence %s derives from an unknown evidence id' % eid)

        etype = rec.get('evidence_type')
        if etype not in policy['evidence_types']:
            fail('evidence_integrity','E-EVIDENCE-TYPE',message='Unknown evidence type %s' % eid)

        # Role metadata must be a known, exact role for evidence types that bind
        # an appointment; no case folding, trimming or coercion is performed.
        role_value = rec.get('role')
        if etype in ROLE_REQUIRED_EVIDENCE_TYPES and role_value not in roles:
            fail('evidence_integrity', 'E-EVIDENCE-ROLE-INVALID',
                 message='Evidence %s has missing or unknown role metadata' % eid)
        elif role_value is not None and role_value not in roles:
            fail('evidence_integrity', 'E-EVIDENCE-ROLE-INVALID',
                 message='Evidence %s has invalid role metadata' % eid)

        appointment_ref = rec.get('appointment_ref')
        if appointment_ref is not None:
            parts = appointment_ref.split(':', 1) if isinstance(appointment_ref, str) else []
            if (len(parts) != 2 or not meaningful_text(parts[0]) or
                    parts[1] not in roles or
                    (role_value is not None and parts[1] != role_value)):
                fail('evidence_integrity', 'E-EVIDENCE-APPOINTMENT-REF-INVALID',
                     message='Evidence %s has malformed or contradictory appointment reference' % eid)
        decision_ref = rec.get('decision_ref')
        if decision_ref is not None and not meaningful_text(decision_ref):
            fail('evidence_integrity', 'E-EVIDENCE-DECISION-REF-INVALID',
                 message='Evidence %s has an empty decision reference' % eid)
        if rec.get('verification_status') not in policy['verification_statuses']:
            fail('evidence_integrity','E-EVIDENCE-UNVERIFIED',message='Unverified evidence %s' % eid)
        if not valid_timestamp(rec.get('timestamp')):
            fail('evidence_integrity','E-TIMESTAMP-INVALID',message='Evidence timestamp invalid %s' % eid)

    check_source_attribution(evidence, sources, content_index, issues)
    check_derived_lineage(evidence, issues)

    candidates = candidate_registry_check(
        state.get('candidates', {}) if isinstance(state.get('candidates', {}), dict) else {},
        policy, issues)
    if any(i.code.startswith('E-CANDIDATE-') for i in issues):
        dims['human_candidate_acceptance'] = 'FAIL'

    aliases = alias_registry_check(
        state.get('aliases', {}) if isinstance(state.get('aliases', {}), dict) else {},
        evidence, candidates, issues)

    used_acceptance_decisions = {}
    role_records = state.get('roles', {}) if isinstance(state.get('roles', {}), dict) else {}
    for role in role_records:
        if role not in roles:
            fail('structural_topology_validity','E-ROLE-UNKNOWN',role=role,message='Unknown role')
    for role in roles:
        rec = role_records.get(role, {})
        st = rec.get('state')
        if st not in policy['appointment_states']:
            fail('role_assignment_completeness','E-STATE-INVALID',role=role,message='Invalid appointment state')
        if st not in formal_states:
            fail('role_assignment_completeness','E-APPOINTMENT-MISSING',role=role,
                 message='Role is not FORMALLY_APPOINTED')
            continue
        dim('human_candidate_acceptance'); dim('formal_appointment_validity')
        dim('onboarding_readiness')
        ref = resolve_identity(rec.get('candidate_ref'), aliases)
        if ref not in candidates:
            fail('formal_appointment_validity','E-CANDIDATE-UNKNOWN',role=role,candidate=str(ref),message='Unknown candidate')
        acc = rec.get('acceptance', {})
        appr = rec.get('approval', {})
        formal = rec.get('formal', {})
        if acc.get('candidate_accepted') is not True:
            fail('human_candidate_acceptance','E-CANDIDATE-ACCEPTANCE',role=role,candidate=str(ref),message='Candidate acceptance absent')
        acceptance_evidence_check(evidence, acc, ref, role, issues, used_acceptance_decisions)
        # V2.3 D-01: PO approval and formal evidence must prove this exact
        # candidate+role appointment, not merely the candidate.
        appointment = identity_subject(ref, role)
        po_record = evidence_check(evidence, appr.get('evidence_id'), 'PRODUCT_OWNER_APPROVAL',
                                   appointment, 'evidence_integrity', issues)
        if po_record is not None and po_record.get('appointment_ref') != appointment:
            fail('formal_appointment_validity', 'E-PO-EVIDENCE-APPOINTMENT', role=role,
                 candidate=str(ref), message='PO approval evidence is for another appointment')
        formal_record = evidence_check(evidence, formal.get('evidence_id'), 'FORMAL_APPOINTMENT',
                                       appointment, 'evidence_integrity', issues)
        if formal_record is not None and formal_record.get('appointment_ref') != appointment:
            fail('formal_appointment_validity', 'E-FORMAL-EVIDENCE-APPOINTMENT', role=role,
                 candidate=str(ref), message='Formal appointment evidence is for another appointment')
        if appr.get('product_owner_approved') is not True:
            fail('formal_appointment_validity','E-PO-APPROVAL',role=role,message='Product Owner approval absent')
        if appr.get('formal') is not True:
            fail('formal_appointment_validity','E-FORMAL-APPROVAL-MISMATCH',role=role,message='FORMALLY_APPOINTED with formal=false')
        if not meaningful_text(appr.get('basis')):
            fail('formal_appointment_validity','E-DECISION-EVIDENCE-EMPTY',role=role,
                 message='Approval basis is missing, non-string or contains only whitespace')
        if formal.get('formally_appointed') is not True:
            fail('formal_appointment_validity','E-FORMAL-RECORD-MISSING',role=role,message='Formal record missing')
        for tfield in ['candidate_accepted_at','product_owner_approved_at','formal_appointed_at']:
            holder = acc if tfield == 'candidate_accepted_at' else (appr if tfield == 'product_owner_approved_at' else formal)
            if not valid_timestamp(holder.get(tfield)):
                fail('formal_appointment_validity','E-TIMESTAMP-MISSING',role=role,message='Missing timezone-aware timestamp %s' % tfield)
        ts_a = parse_timestamp(acc.get('candidate_accepted_at'))
        ts_p = parse_timestamp(appr.get('product_owner_approved_at'))
        ts_f = parse_timestamp(formal.get('formal_appointed_at'))
        if ts_a and ts_p and ts_f and not (ts_a <= ts_p <= ts_f):
            fail('formal_appointment_validity','E-TIMESTAMP-ORDER',role=role,message='Contradictory decision sequence')
        if rec.get('availability',{}).get('confirmed') is not True:
            fail('onboarding_readiness','E-AVAILABILITY',role=role,message='Availability not confirmed')
        if rec.get('conflict_disclosure',{}).get('provided') is not True:
            fail('onboarding_readiness','E-CONFLICT-DISCLOSURE',role=role,message='Conflict disclosure absent')
        if rec.get('confidentiality',{}).get('acknowledged') is not True:
            fail('onboarding_readiness','E-CONFIDENTIALITY',role=role,message='Confidentiality not acknowledged')
        if rec.get('onboarding',{}).get('completed') is not True:
            fail('onboarding_readiness','E-ONBOARDING',role=role,message='Onboarding incomplete')
        onboarding_record = evidence_check(evidence, rec.get('onboarding', {}).get('evidence_id'),
                                           'ONBOARDING', appointment, 'evidence_integrity', issues)
        if onboarding_record is not None and onboarding_record.get('appointment_ref') != appointment:
            fail('onboarding_readiness', 'E-ONBOARDING-EVIDENCE-APPOINTMENT', role=role,
                 candidate=str(ref), message='Onboarding evidence is for another appointment')
        # V2.2 N-04: a whitespace-only or invisible-only contact is not a contact.
        if not meaningful_text(rec.get('escalation', {}).get('contact')):
            fail('onboarding_readiness','E-ESCALATION-CONTACT',role=role,
                 message='Escalation contact is absent or contains no substantive content')

    appointments = state.get('appointments', []) if isinstance(state.get('appointments', []), list) else []
    seen_app = set()
    by_candidate = {}
    for ap in appointments:
        if not isinstance(ap, dict):
            fail('role_assignment_completeness','E-APPOINTMENT-RECORD',message='Invalid appointment record')
            continue
        ref = resolve_identity(ap.get('candidate_ref'), aliases); role = ap.get('role')
        key = (ref, role)
        if key in seen_app:
            fail('role_assignment_completeness','E-CANDIDATE-DUPLICATE',role=str(role),candidate=str(ref),message='Duplicate appointment')
        seen_app.add(key)
        if ref not in candidates:
            fail('human_candidate_acceptance','E-CANDIDATE-UNKNOWN',role=str(role),candidate=str(ref),message='Appointment references unknown candidate')
        if role not in roles:
            fail('structural_topology_validity','E-ROLE-UNKNOWN',role=str(role),message='Appointment references unknown role')
        if role_records.get(role,{}).get('state') not in formal_states:
            fail('role_assignment_completeness','E-UNAPPROVED-APPOINTMENT',role=str(role),candidate=str(ref),message='Appointment without formal role record')
        # V2.3 D-01: the appointment must name the same human as the formal
        # role record. No identity is inferred from names or display labels.
        role_ref = resolve_identity(role_records.get(role, {}).get('candidate_ref'), aliases)
        if role_ref != ref:
            fail('role_assignment_completeness', 'E-APPOINTMENT-IDENTITY-MISMATCH',
                 role=str(role), candidate=str(ref),
                 message='Appointment candidate does not match the formal role record')
        by_candidate.setdefault(ref, set()).add(role)
    for role in roles:
        if role_records.get(role,{}).get('state') in formal_states:
            ref = resolve_identity(role_records[role].get('candidate_ref'), aliases)
            if (ref, role) not in seen_app:
                fail('role_assignment_completeness','E-APPOINTMENT-RECORD',role=role,candidate=str(ref),message='Formal role lacks appointment record')

    approvals = state.get('combination_approvals', []) if isinstance(state.get('combination_approvals', []), list) else []
    approval_map = {}
    used_rationales = {}
    for ca in approvals:
        if not isinstance(ca, dict):
            fail('product_owner_combination_approval','E-COMBINATION-APPROVAL-RECORD',message='Invalid combination approval')
            continue
        key = (resolve_identity(ca.get('candidate_ref'), aliases), pair_key(ca.get('roles', [])))
        approval_map[key] = ca
        if ca.get('outcome') != 'APPROVED':
            fail('product_owner_combination_approval','E-COMBINATION-APPROVAL-REJECTED',candidate=str(ca.get('candidate_ref')),message='Combination not approved')
        if ca.get('product_owner_approved') is not True:
            fail('product_owner_combination_approval','E-PO-APPROVAL',candidate=str(ca.get('candidate_ref')),message='Combination lacks PO approval')
        rationale = ca.get('rationale')
        if not meaningful_text(rationale):
            fail('product_owner_combination_approval', 'E-COMBINATION-RATIONALE',
                 candidate=str(ca.get('candidate_ref')),
                 message='Combination rationale is missing, non-string or contains only whitespace')
        else:
            normalized = ' '.join(rationale.split())
            if normalized in used_rationales and used_rationales[normalized] != key:
                fail('product_owner_combination_approval', 'E-COMBINATION-RATIONALE-REUSED',
                     candidate=str(ca.get('candidate_ref')),
                     message='Rationale reused from another combination decision')
            used_rationales[normalized] = key
        evidence_check(evidence, ca.get('evidence_id'), 'COMBINATION_REVIEW',
                       '%s:%s' % (ca.get('candidate_ref'), key[1]), 'evidence_integrity', issues)
        decision_ts = parse_timestamp(ca.get('decision_timestamp'))
        if decision_ts is None:
            fail('product_owner_combination_approval','E-TIMESTAMP-INVALID',candidate=str(ca.get('candidate_ref')),message='Combination decision timestamp invalid')
        else:
            combo_evidence = evidence.get(ca.get('evidence_id'))
            if isinstance(combo_evidence, dict):
                acquired = parse_timestamp(combo_evidence.get('acquired_at'))
                if acquired is not None and decision_ts < acquired:
                    fail('product_owner_combination_approval', 'E-EVIDENCE-STALE',
                         candidate=str(key[0]),
                         message='Combination decision predates the supporting evidence acquisition')
            # V2.2 N-11: a combination decision cannot precede the acceptance
            # of any role it authorises for that candidate.
            accepted = []
            for role_name in ca.get('roles', []):
                rr = role_records.get(role_name, {})
                if rr.get('candidate_ref') != ca.get('candidate_ref'):
                    continue
                t = parse_timestamp(rr.get('acceptance', {}).get('candidate_accepted_at'))
                if t is not None:
                    accepted.append(t)
            if accepted and decision_ts < max(accepted):
                fail('product_owner_combination_approval',
                     'E-COMBINATION-APPROVAL-TIMESTAMP-ORDER',
                     candidate=str(ca.get('candidate_ref')),
                     message='Combination decision predates candidate acceptance for a held role')

    for candidate, held in by_candidate.items():
        if len(held) <= 1:
            continue
        key = (candidate, pair_key(held))
        ca = approval_map.get(key)
        if not ca:
            fail('product_owner_combination_approval','E-COMBINATION-APPROVAL-MISSING',candidate=str(candidate),
                 message='No exact Product Owner approval for combination %s' % key[1])
        for combo in policy['hard_incompatibilities']:
            if set(combo['roles']).issubset(held):
                fail('role_compatibility',combo['code'],message='Hard incompatibility cannot be approved')
        for combo in policy['discouraged_combinations']:
            if set(combo['roles']).issubset(held) and not ca:
                fail('role_compatibility',combo['code'],message='Discouraged combination lacks PO review')
        for combo in policy['conditional_combinations']:
            if not set(combo['roles']).issubset(held):
                continue
            if combo['requirement'] == 'evidence_separation':
                found = any(
                    e.get('evidence_type')=='EVIDENCE_SEPARATION' and
                    e.get('subject')=='%s:%s' % (candidate, pair_key(held)) and
                    e.get('verification_status')=='VERIFIED'
                    for e in evidence.values() if isinstance(e, dict))
                if not found:
                    fail('role_compatibility','E-COND-EVIDENCE-SEPARATION',message='Evidence separation record missing')
            if combo['requirement'] == 'explicit_additional_appointment':
                if role_records.get('CONTINUE_STOP_OWNER',{}).get('state') not in formal_states or not ca:
                    fail('role_compatibility','E-COND-EXPLICIT-CS',message='No explicit Continue/Stop appointment evidence')

    stage_b = (topology.get('status')=='APPROVED' and
               all(dims.get(k)=='PASS' for k in policy['stage_b_dimensions']) and
               not issues)
    return ValidationResult(dims, issues, stage_b, False, False)


def human_report(result, source_name):
    lines = ['M001 TEAM ASSIGNMENT VALIDATION V2', 'Source: %s' % source_name]
    for k, v in sorted(result.dimensions.items()):
        lines.append('%s: %s' % (k, v))
    lines.append('Stage B role readiness: %s' % ('YES' if result.stage_b_role_ready else 'NO'))
    lines.append('Recruitment authorized: NO')
    lines.append('Field validation authorized: NO')
    lines.append('Blocking errors: %d' % len(result.errors))
    lines.append('Warnings: %d' % len(result.warnings))
    for issue in result.sorted_issues():
        extra = []
        if issue.dimension: extra.append('dimension=%s' % issue.dimension)
        if issue.role: extra.append('role=%s' % issue.role)
        if issue.candidate: extra.append('candidate=%s' % issue.candidate)
        lines.append('%s %s%s: %s' % (issue.severity, issue.code,
                                      (' ['+', '.join(extra)+']') if extra else '', issue.message))
    lines.append('END REPORT')
    return '\n'.join(lines)


def json_result(result, source_name):
    payload = result.to_dict()
    payload['source'] = source_name
    payload['engine'] = 'M001_TEAM_ASSIGNMENT_ENGINE_V2'
    return json.dumps(payload, indent=2, sort_keys=True)
