"""Synthetic frame-detector adapter for #832's tests: its factory fails."""

NAME = "ct1_test_broken_create"
EVENT_FILES = ("ct1_test_broken_create.rule.jsonl",)


def create():
    raise RuntimeError("ct1_test_broken_create fails in create()")
