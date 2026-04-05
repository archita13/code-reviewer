from base_agent import Agent, AgentMessage, run_worker_async
import asyncio

class SecurityAuditAgent(Agent):
    """Scans code changes for security issues."""
    name = "security-auditor"
    model = "claude-haiku-4-5"
    system_prompt = """
    You are a security engineer. Review the code changes for:
    - SQL injection, XSS, CSRF vulnerabilities
    - Hardcoded secrets or credentials
    - Insecure dependencies
    - Authentication/authorization bypasses
    - Unsafe deserialization

    Output: ## Critical | ## High | ## Medium | ## Low
    Each finding: issue, location, remediation.
    If no issues: "PASS: No security issues found."
    """.strip()

class PerformanceAgent(Agent):
    """Analyzes code and metrics for performance issues."""
    name = "performance-analyst"
    model = "claude-haiku-4-5"
    system_prompt = """
    You are a performance engineer. Analyze for:
    - N+1 query patterns
    - Missing indexes on hot paths
    - Synchronous calls that should be async
    - Memory leaks or unbounded collections
    - Inefficient algorithms (O(n²) where O(n log n) exists)

    For each issue: severity, estimated impact, fix suggestion.
    """.strip()

class TestCoverageAgent(Agent):
    """Reviews test quality and coverage gaps."""
    name = "test-reviewer"
    model = "claude-haiku-4-5"   # simple task, use cheap model
    system_prompt = """
    You are a QA engineer. Review the code changes for:
    - Missing test coverage on new code paths
    - Tests that don't actually test the behavior
    - Missing edge cases (empty inputs, error paths, boundaries)
    - Integration tests that should exist but don't

    Output a coverage report with specific missing test cases.
    """.strip()

class ArchitectureAgent(Agent):
    """Reviews for architecture and design issues."""
    name = "architect"
    model = "claude-haiku-4-5"
    system_prompt = """
    You are a principal engineer reviewing for architectural concerns:
    - Violations of service boundaries
    - Tight coupling between services
    - Missing circuit breakers on external calls
    - Scalability bottlenecks
    - Consistency/availability tradeoffs

    Focus on structural issues, not implementation details.
    """.strip()

async def run_workers_parallel(task: str) -> dict[str, AgentMessage]:
    """Dispatch same task to all workers simultaneously."""
    workers = [
        SecurityAuditAgent(),
        PerformanceAgent(),
        TestCoverageAgent(),
        ArchitectureAgent(),
    ]
    print(f"  Dispatching to {len(workers)} workers in parallel...")

    results = await asyncio.gather(*[
        run_worker_async(w, task) for w in workers
    ])

    return {r.agent: r for r in results}