This project uses multi-agentic system to create a code-reviewer. 3 agents run in parallel, controlled by an orchestrator to thoroughly review a code PR from github.

1. It uses GitHub's MCP server to access the public PRs.
2. It uses parallel multi-agent pattern.
3. Multi-agents help in dividing a complex task and assigning appropriate model as per the agent's need.