#!/usr/bin/env python3
"""Deterministic admission for the synthetic bootstrap trust profile."""

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path


class Rejected(ValueError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def address(kind, payload):
    return hashlib.sha256(kind.encode() + b'\0' + payload).hexdigest()


def object_id(kind, record):
    return address(kind, canonical(record))


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Rejected(f'duplicate JSON field {key}')
        result[key] = value
    return result


def reject_constant(value):
    raise Rejected(f'invalid JSON scalar {value}')


def read_json(raw):
    return json.loads(raw, object_pairs_hook=unique_fields, parse_constant=reject_constant)


def require(condition, reason):
    if not condition:
        raise Rejected(reason)


def fields(record, *names):
    require(isinstance(record, dict) and record.keys() == set(names), 'invalid record fields')


@dataclass(frozen=True)
class Admission:
    generation: int
    authority: frozenset


class Policy:
    def __init__(self, base, bundle):
        fields(base, 'profile', 'environments')
        require(base['profile'] == 'synthetic-add-v1', 'unsupported trust profile')
        self.environments = {object_id('environment', env): env for env in base['environments']}
        self.stock = {env['verifier'] for env in self.environments.values()}
        fields(bundle, 'artifacts', 'evidence', 'certificates', 'head')
        self.bundle = bundle
        self.active = set()
        self.checked = {}

    def lookup(self, table, ref):
        require(isinstance(ref, str), f'invalid {table} reference')
        records = self.bundle[table]
        require(isinstance(records, dict) and ref in records, f'missing {table} record {ref}')
        return records[ref]

    def artifact(self, ref):
        encoded = self.lookup('artifacts', ref)
        require(isinstance(encoded, str), 'invalid artifact bytes')
        try:
            payload = bytes.fromhex(encoded)
        except ValueError as exc:
            raise Rejected('invalid artifact bytes') from exc
        require(payload.hex() == encoded and address('artifact', payload) == ref, 'artifact hash mismatch')
        return payload

    def record(self, table, kind, ref):
        record = self.lookup(table, ref)
        require(object_id(kind, record) == ref, f'{kind} hash mismatch')
        return record

    def bound_evidence(self, ref, role, certificate, *specific_fields):
        record = self.record('evidence', role, ref)
        fields(record, 'environment', 'generation', 'subject', *specific_fields)
        require(record['environment'] == certificate['environment'], f'{role} environment mismatch')
        require(type(record['generation']) is int and record['generation'] == certificate['generation'],
                f'{role} generation mismatch')
        require(record['subject'] == certificate['candidate'], f'{role} subject mismatch')
        return record

    def certificate(self, ref):
        require(isinstance(ref, str), 'invalid certificate reference')
        require(ref not in self.active, 'cyclic certificate authority')
        if ref not in self.checked:
            self.active.add(ref)
            try:
                self.checked[ref] = self.check_certificate(ref)
            finally:
                self.active.remove(ref)
        return self.checked[ref]

    def check_certificate(self, ref):
        cert = self.record('certificates', 'certificate', ref)
        fields(cert, 'generation', 'environment', 'candidate', 'execution', 'authorization', 'parent')
        generation = cert['generation']
        require(type(generation) is int and generation >= 1, 'invalid certificate generation')
        require(isinstance(cert['environment'], str) and cert['environment'] in self.environments,
                'unapproved environment')
        env = self.environments[cert['environment']]
        subject = self.artifact(cert['candidate'])
        require(cert['candidate'] not in self.stock, 'candidate is a stock authority')

        execution = self.bound_evidence(cert['execution'], 'execution', cert, 'executor', 'output')
        require(execution['executor'] == cert['candidate'], 'execution subject and executor differ')
        output = self.artifact(execution['output'])

        grant = self.bound_evidence(cert['authorization'], 'authorization', cert,
                                    'verifier', 'execution', 'parent', 'decision')
        require(grant['execution'] == cert['execution'], 'authorization binds a different execution')
        require(grant['parent'] == cert['parent'], 'authorization binds a different parent')
        require(grant['decision'] == 'accept', 'authorization did not accept')
        require(grant['verifier'] != cert['candidate'], 'direct self-authorization')
        require(grant['verifier'] == env['verifier'], 'stock verifier pin mismatch')
        self.artifact(grant['verifier'])

        authority = frozenset({grant['verifier']})
        if generation == 1:
            require(cert['parent'] is None, 'generation one must have no parent')
        else:
            require(cert['parent'] is not None, 'prior certificate required')
            previous = self.certificate(cert['parent'])
            require(previous.generation == generation - 1, 'parent must be from the previous generation')
            authority |= previous.authority
        require(cert['candidate'] not in authority, 'transitive self-authorization')
        self.replay_stock(env, subject, output)
        return Admission(generation, authority | {cert['candidate']})

    @staticmethod
    def replay_stock(environment, candidate, output):
        # The fixture verifier interprets data in a tiny fixed language. A real
        # trust profile would dispatch to its independently installed stock tool.
        try:
            program = read_json(candidate)
        except (UnicodeError, ValueError) as exc:
            raise Rejected('invalid candidate program') from exc
        fields(program, 'add', 'revision')
        require(type(program['add']) is int and isinstance(program['revision'], str),
                'invalid candidate program')
        require(candidate == canonical(program), 'noncanonical candidate program')
        expected = environment['expected']
        replayed = [value + program['add'] for value in environment['inputs']]
        require(replayed == expected and output == canonical(expected), 'independent stock replay failed')

    def check(self):
        return self.certificate(self.bundle['head'])


def trust_base():
    return read_json(Path(__file__).with_name('trust-base.json').read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    args = parser.parse_args()
    try:
        bundle = read_json(args.bundle.read_bytes())
        result = Policy(trust_base(), bundle).check()
    except (OSError, ValueError, UnicodeError, RecursionError, TypeError) as exc:
        parser.exit(1, f'REJECT {exc}\n')
    print(f"ACCEPT generation {result.generation} {bundle['head']}")


if __name__ == '__main__':
    main()
