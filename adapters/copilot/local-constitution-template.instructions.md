---
applyTo: '**'
description: MLLC effective constitution — local layer (this project's context, cross-cutting restrictions, and tooling). Composed with the base charter to govern the whole MLLC cycle.
---

# MLLC constitution — local (this project)

This is the local layer of the effective constitution. Together with the base charter (`mllc-constitution.instructions.md`) it governs the whole MLLC cycle in this project.

This layer owns the project's **context, cross-cutting restrictions, and tooling**. The base charter's "Composition and precedence" section resolves how the two layers compose.

Fill in the sections below for this project. Leaving a section empty means the base charter applies unchanged.

## Context

<!-- What an agent should know about this project to work within it: the domain, the data landscape, the people and their roles, standing conventions. -->

## Cross-cutting restrictions

<!-- Constraints that hold across every stage: data-handling limits, access boundaries, compliance obligations, things never to do here. -->
<!-- Data sources excluded from exploration (for example a layer that holds model outputs), with the reason. -->

## Tooling

<!-- The tools, environments, and access this project uses; how to reach them; local defaults that differ from the base. -->
<!-- Data access for data-explorer: where the data lives and the engine. Default: DuckDB in memory over files (CSV, parquet) queried by path. Optionally DATA_SETUP_SQL (a .sql that names the files as views), DATA_DUCKDB_PATH, or DATA_ENGINE=sqlalchemy with DATA_URL set in the environment (never the credentials here). -->
<!-- For pipeline deployment, also the stable facts the deployment skill reads instead of asking: bucket names (dev, prod, inbound, Athena staging), AWS account, container base image, team conventions, and contacts or alert channels. -->
