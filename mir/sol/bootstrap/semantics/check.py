#!/usr/bin/env python3
"""Replay golden execution and image round-trips."""

import json
from pathlib import Path

from reference import Program, Span, SpecializationRequest, WORDS, evaluate


def main():
    fixtures = json.loads(Path(__file__).with_name("fixtures.json").read_text())
    assert fixtures["version"] == 1
    images = {name: Program.from_json(image) for name, image in fixtures["images"].items()}
    for name, program in images.items():
        words = program.to_words()
        assert Program.from_words(words) == program, name
        for malformed in (words[:-1], [*words, 0], [2, *words[1:]]):
            try:
                Program.from_words(malformed)
            except ValueError:
                continue
            raise AssertionError(f"accepted malformed image derived from {name}")

    request = SpecializationRequest(
        images["staged_call"], ((0, images["static_client"]), (1, 10)), 32, 4
    )
    self_request = SpecializationRequest(
        images["self_forward"], ((0, images["self_forward"]),), 32, 4
    )
    for packet in (request, self_request):
        words = packet.to_words()
        assert SpecializationRequest.from_words(words) == packet
        for malformed in (words[:-1], [*words, 0], [2, *words[1:]], [*words[:4], 0, *words[5:]]):
            try:
                SpecializationRequest.from_words(malformed)
            except ValueError:
                continue
            raise AssertionError("accepted malformed specialization packet")
    partial = SpecializationRequest(images["staged_call"], ((1, 10),), 32, 4)
    assert SpecializationRequest.from_words(partial.to_words()) == partial

    for case in fixtures["cases"]:
        program = images[case["program"]]
        memory = [0] * WORDS
        for index, value in case["arena"]:
            memory[index] = value
        static = [images[arg["program"]] if isinstance(arg, dict) else arg
                  for arg in case["static"]]
        expected = case["expected"]
        expected_memory = memory.copy()
        first, _ = case["write"]
        expected_memory[first:first + expected["written"]] = expected["output"]
        actual = evaluate(program, static, case["dynamic"], memory, Span(*case["read"]),
                          Span(*case["write"]), steps=case["steps"])
        assert (actual.code, actual.written, actual.value) == (
            expected["code"], expected["written"], expected["value"]
        ), (case["name"], actual)
        assert memory == expected_memory, case["name"]
    print(f"PASS {len(images)} image codecs and {len(fixtures['cases'])} semantic fixtures")


if __name__ == "__main__":
    main()
