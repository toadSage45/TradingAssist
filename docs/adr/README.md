# Architecture Decision Records

Written from plan Appendix F (Phase 0A research, 2026-11-28) with the later supersessions from Appendix H. Status of every ADR: **Accepted**. A changed decision gets a new ADR that supersedes the old one; old ADRs are not rewritten.

| ADR | Decision | Confidence |
|---|---|---|
| [ADR-001](ADR-001.md) | Runtime: CPython 3.14 | High |
| [ADR-002](ADR-002.md) | Packaging and tasks: uv + just | High |
| [ADR-003](ADR-003.md) | Lint, types, architecture: ruff + mypy strict + import-linter + AST guard | High |
| [ADR-004](ADR-004.md) | Config and market rules: pydantic-settings + ruamel.yaml | High |
| [ADR-005](ADR-005.md) | Money: integer paise | High |
| [ADR-006](ADR-006.md) | Time and calendar: injectable Clock, custom scheduler, own NSE calendar | High (Clock), Medium (calendar upkeep is manual) |
| [ADR-007](ADR-007.md) | Instruments: canonical ISIN-keyed master with an invariant gate | Medium |
| [ADR-008](ADR-008.md) | Databases: Postgres 18 OLTP on exec, pgvector on research | High |
| [ADR-009](ADR-009.md) | Audit and lake: hash-chained event log + Parquet archive | High |
| [ADR-010](ADR-010.md) | State, bus, serialisation: Valkey + in-process priority bus | High |
| [ADR-011](ADR-011.md) | Resilience: tri-layer halt latch, bounded restarts | High |
| [ADR-012](ADR-012.md) | Observability: structlog + Prometheus, off-host alerting | Medium |
| [ADR-013](ADR-013.md) | Security and CI/CD: sops+age secrets, two-target image, SHA-pinned CI | High |
| [ADR-014](ADR-014.md) | Engine architecture: custom hexagonal asyncio engine | Medium |
