# agentic-fitness

An **agentic architecture fitness-function framework**: a Google ADK agent that sits *above* deterministic
architecture checks as a **judgment layer**, turning architectural intent (ADRs, ownership maps, contract
diffs, code evidence) into a structured, auditable fitness signal.

Aligned with *Building Evolutionary Architectures*: a fitness function gives an objective integrity
assessment of an architectural characteristic. Deterministic checks stay **hard gates**; agentic checks are
**advisory until calibrated**.

## Layout

```text
agentic-fitness/
  pyproject.toml
  .env                     # model provider config (API key / Vertex)
  fitness_policy.yaml      # architecture intent manifest (services, boundaries, contracts, rubrics)
  agentic_fitness/
    __init__.py
    agent.py               # root_agent (ADK judge)
    tools.py               # evidence-gathering tools (deterministic checks)
    verdict_schema.py      # structured verdict contract
  .github/workflows/
    architecture-fitness.yml
```

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install google-adk pyyaml
# then set GOOGLE_API_KEY in .env
```

## Run

```bash
adk run agentic_fitness   # CLI
adk web                   # local web UI
```

Example prompt:

```text
Run an agentic architecture fitness assessment for repo_path="." and policy_path="fitness_policy.yaml".
1. Call collect_fitness_evidence.
2. Evaluate AFF-001 through AFF-004 using the policy rubrics.
3. Produce only the structured JSON verdict.
4. Call write_fitness_report with the final JSON.
```

## Fitness functions

| Fitness function        | Deterministic evidence                | Agentic judgment                                               |
| ----------------------- | ------------------------------------- | ------------------------------------------------------------- |
| Boundary fidelity       | Forbidden imports, changed files      | Is the coupling intentional, accidental, or boundary drift?   |
| Contract semantic drift | OpenAPI/event-contract diffs          | Does the contract still preserve domain meaning/consumer intent? |
| Workflow coupling       | Direct HTTP/gRPC call scan            | Does the change bypass orchestration / create unhealthy coupling? |
| Data ownership          | Policy-owned state map, changed files | Do references preserve service ownership vs shared-database coupling? |

## Notes

- The tools in `tools.py` are intentionally simple. In a real setup, plug in ArchUnit, OpenAPI diff, Pact,
  SonarQube, Datadog, dependency-cruiser, or service-mesh telemetry as evidence sources.
- The model in `agent.py` is `gemini-flash-latest`; change it in one place if you need a pinned version.
- Keep the CI gate **advisory first**. Once calibrated, fail the build only on deterministic violations or
  an explicit `overall_status=fail`.
