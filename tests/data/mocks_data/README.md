# Mocks

This directory contains mock data used to replace external systems or dependencies during testing.

## Purpose

Mock data allows tests to run without depending on real external services.

Examples of systems that can be mocked include:

- External APIs
- Databases
- Authentication services
- Third-party services

Mocks should provide predictable responses so that tests are repeatable and independent of external systems.

## Guidelines

- Keep mock data deterministic and predictable.
- Structure mock responses similarly to the real service they represent.
- Include both successful and unsuccessful responses when needed.
- Do not include real credentials, API keys, or sensitive data.
- Update mocks when the corresponding external interface changes.