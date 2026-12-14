"""Synthetic frame-detector adapter for #832's tests: fails on import."""

NAME = "ct1_test_broken_import"
EVENT_FILES = ("ct1_test_broken_import.rule.jsonl",)

raise RuntimeError("ct1_test_broken_import fails on import")
