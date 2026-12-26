#!/usr/bin/env python3
"""Generate and run the trust policy's synthetic fixtures."""

import argparse
import json

from policy import Policy, Rejected, address, canonical, object_id, read_json, trust_base


CONTROLS = {
    'clean': None,
    'direct-self': 'direct self-authorization',
    'transitive-self': 'transitive self-authorization',
    'candidate-alias': 'noncanonical candidate program',
    'missing-parent': 'missing certificates record',
    'stock-substitution': 'stock verifier pin mismatch',
    'stock-tampering': 'artifact hash mismatch',
    'certificate-tampering': 'certificate hash mismatch',
    'copied-execution': 'execution environment mismatch',
    'copied-authorization': 'authorization environment mismatch',
    'wrong-execution-subject': 'execution subject mismatch',
    'wrong-execution-generation': 'execution generation mismatch',
    'wrong-authorization-execution': 'authorization binds a different execution',
    'wrong-authorization-parent': 'authorization binds a different parent',
    'execution-as-authorization': 'authorization hash mismatch',
    'false-observation': 'independent stock replay failed',
    'false-program-claim': 'independent stock replay failed',
}


def fixture(base, control):
    bundle = {'artifacts': {}, 'evidence': {}, 'certificates': {}}

    def artifact(payload):
        ref = address('artifact', payload)
        bundle['artifacts'][ref] = payload.hex()
        return ref

    def record(table, kind, value):
        ref = object_id(kind, value)
        bundle[table][ref] = value
        return ref

    def evidence(role, binding, **values):
        return record('evidence', role, binding | values)

    def certify(generation, environment, candidate, parent=None, alteration='clean', donor=None):
        env = object_id('environment', environment)
        binding = {'environment': env, 'generation': generation, 'subject': candidate}
        output = [7] if alteration == 'false-observation' else environment['expected']
        output = artifact(canonical(output))
        execution_binding = binding.copy()
        if alteration == 'wrong-execution-subject':
            execution_binding['subject'] = initial
        if alteration == 'wrong-execution-generation':
            execution_binding['generation'] -= 1
        execution = evidence('execution', execution_binding, executor=candidate, output=output)
        if alteration == 'copied-execution':
            execution = donor['execution']
        verifier = environment['verifier']
        if alteration == 'direct-self':
            verifier = candidate
        if alteration == 'stock-substitution':
            verifier = artifact(b'substituted stock verifier\n')
        if alteration == 'stock-tampering':
            bundle['artifacts'][verifier] = b'substituted stock verifier\n'.hex()
        grant_parent = None if alteration == 'wrong-authorization-parent' else parent
        grant_execution = (bundle['certificates'][parent]['execution']
                           if alteration == 'wrong-authorization-execution' else execution)
        authorization = evidence('authorization', binding, verifier=verifier, parent=grant_parent,
                                 execution=grant_execution, decision='accept')
        if alteration == 'copied-authorization':
            authorization = donor['authorization']
        if alteration == 'execution-as-authorization':
            authorization = execution
        return record('certificates', 'certificate', {
            'generation': generation,
            'environment': env,
            'candidate': candidate,
            'parent': parent,
            'execution': execution,
            'authorization': authorization,
        })

    first, second = base['environments']
    for env in base['environments']:
        artifact(f"stock verifier {env['name']} v1\n".encode())
    initial = artifact(canonical({'add': 4, 'revision': 'one'}))
    successor = artifact(canonical({'add': 4, 'revision': 'two'}))
    if control == 'false-program-claim':
        successor = artifact(canonical({'add': 5, 'revision': 'two'}))
    parent = certify(1, first, initial)
    if control in ('transitive-self', 'candidate-alias'):
        subject = initial
        if control == 'candidate-alias':
            subject = artifact(canonical({'add': 4, 'revision': 'one'}) + b'\n')
        intermediate = certify(2, second, successor, parent)
        bundle['head'] = certify(3, first, subject, intermediate)
    else:
        donor = None
        if control in ('copied-execution', 'copied-authorization'):
            donor_ref = certify(2, first, successor, parent)
            donor = bundle['certificates'][donor_ref]
        bundle['head'] = certify(2, second, successor, parent, control, donor)
    if control == 'missing-parent':
        del bundle['certificates'][parent]
    if control == 'certificate-tampering':
        bundle['certificates'][bundle['head']]['generation'] = 3
    return bundle


def self_test(base):
    try:
        read_json(b'{"head":"first","head":"second"}')
    except Rejected as exc:
        if str(exc) != 'duplicate JSON field head':
            raise
        print(f'PASS duplicate-fields: {exc}')
    else:
        raise AssertionError('duplicate JSON fields unexpectedly accepted')

    for control, expected in CONTROLS.items():
        bundle = fixture(base, control)
        if canonical(bundle) != canonical(fixture(base, control)):
            raise AssertionError(f'{control} fixture is nondeterministic')
        if control in ('copied-execution', 'copied-authorization'):
            head = bundle['certificates'][bundle['head']]
            slot = control.removeprefix('copied-')
            donor = next(ref for ref, cert in bundle['certificates'].items()
                         if ref != bundle['head'] and cert[slot] == head[slot])
            Policy(base, bundle | {'head': donor}).check()
        try:
            result = Policy(base, bundle).check()
        except Rejected as exc:
            if expected is None or expected not in str(exc):
                raise AssertionError(f'{control} unexpectedly rejected: {exc}') from exc
            print(f'PASS {control}: {exc}')
        else:
            if expected is not None or result.generation != 2:
                raise AssertionError(f'{control} unexpectedly accepted: {result}')
            first = bundle['certificates'][bundle['head']]['parent']
            first_result = Policy(base, bundle | {'head': first}).check()
            if first_result.generation != 1:
                raise AssertionError('first generation certificate was not accepted independently')
            print('PASS clean: generations 1 and 2 accepted')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('control', nargs='?', default='self-test', choices=['self-test', *CONTROLS])
    args = parser.parse_args()
    base = trust_base()
    if args.control == 'self-test':
        self_test(base)
    else:
        print(json.dumps(fixture(base, args.control), sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
