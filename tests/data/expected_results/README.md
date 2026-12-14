# Expected Results

This directory contains the expected outputs used when testing the system.

## Purpose

Expected results are used to compare the actual output of the system with the output that should be produced.

A typical test flow is:

Test input → System under test → Actual result → Compare with expected result

Files in this directory should describe what the system is expected to produce for a specific test case.

## Guidelines

- Use clear file names that connect the expected result to its corresponding test or input.
- Keep expected results deterministic.
- Update expected results only when the intended system behaviour changes.
- Review changes carefully, since changing an expected result can affect what a test considers correct.
- Do not include sensitive or production data.