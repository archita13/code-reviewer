# The orchestrator dispatches work and synthesizes results.
# Uses a stronger model — it does the hardest reasoning.

import asyncio
import os

from dotenv import load_dotenv
from agents import run_workers_parallel
from base_agent import get_client
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client 

load_dotenv()  # Load environment variables from .env file

client =get_client()

ORCHESTRATOR_SYSTEM = """
You are a principal engineer synthesizing findings from multiple
specialist agents who reviewed the same code changes.

You will receive reports from:
- security-auditor: security vulnerabilities
- performance-analyst: performance issues
- test-reviewer: test coverage gaps
- architect: architecture concerns

Your job:
1. Deduplicate overlapping findings
2. Prioritize by combined business risk
3. Identify cross-cutting themes (e.g. "3 agents flagged DB issues")
4. Produce a unified REVIEW DECISION: APPROVE | REQUEST CHANGES | BLOCK

Format:
## Review Decision: [APPROVE/REQUEST CHANGES/BLOCK]
### Reason (one sentence)
## Critical Findings (must fix before merge)
## Important Findings (should fix soon)
## Minor Findings (nice to have)
## Cross-cutting Themes
""".strip()

async def orchestrate_code_review(code_diff: str)-> dict:
    """
    Full orchestrator-worker flow:
    1. Dispatch to specialist workers in parallel
    2. Collect all results
    3. Feed to orchestrator for synthesis
    """
    print("Orchestrator: Starts dispathching to specialist workers...")

    #Step 1 : run all workers in paralell
    worker_results = await run_workers_parallel(code_diff)

    # Step 2: format worker outputs for the orchestrator
    combined = "\n\n".join([
        f"=== {agent_name.upper()} REPORT ===\n{result.content}"
        for agent_name, result in worker_results.items()
    ])

    # Step 3: orchestrator synthesizes
    print("Orchestrator: synthesizing results...")
    response = await client.messages.create(
        model="claude-sonnet-4-5",   # stonger model for synthesis
        max_tokens=600,
        system=ORCHESTRATOR_SYSTEM,
        messages=[{
            "role": "user",
            "content": f"Code diff under review:\n{code_diff}\n\n"
                       f"Specialist reports:\n{combined}"
        }]
    )

    synthesis = response.content[0].text

    # Compute total cost across all agents
    total_in  = sum(r.metadata.get("input_tokens",0)  for r in worker_results.values())
    total_out = sum(r.metadata.get("output_tokens",0) for r in worker_results.values())
    total_in  += response.usage.input_tokens
    total_out += response.usage.output_tokens

    return {
        "synthesis": synthesis,
        "worker_reports": {k: v.content for k, v in worker_results.items()},
        "total_input_tokens":  total_in,
        "total_output_tokens": total_out,
    }


async def fetch_pr_diff(owner: str, repo: str, pr_number: int) -> str:
      server_params = StdioServerParameters(                                                                                                                      
          command="npx",                    
          args=["-y", "@modelcontextprotocol/server-github"],
          env={"GITHUB_PERSONAL_ACCESS_TOKEN": os.environ["GITHUB_TOKEN"]}                                                                                        
      )                                                                   
      async with stdio_client(server_params) as (read, write):                                                                                                    
          async with ClientSession(read, write) as session:   
              await session.initialize()                                                                                                                          
              # Get list of changed files with patches
              result = await session.call_tool("get_pull_request_files", {
                  "owner": owner,
                  "repo": repo,
                  "pull_number": pr_number
              })                                                                                                                                                  
              # result.content contains the file diffs/patches
            #   return result.content[0].text
              return "\n\n".join(item.text for item in result.content)

# Entry point
async def main():
    # code_diff = """
    # # payments/processor.py
    # def process_payment(user_id, amount, card_token):
    #     user = db.execute(
    #         f"SELECT * FROM users WHERE id = {user_id}"  # SQL injection
    #     ).fetchone()
    #     orders = []
    #     for order in user.pending_orders:            # N+1: one query per order
    #         orders.append(db.get_order(order.id))
    #     result = stripe.charge(card_token, amount)
    #     return result
    # # No tests added for this function
    # """ 

    owner = "archita13"
    repo = "llm-playground"
    pr_number = 1
    code_diff = await fetch_pr_diff(owner, repo, pr_number)

    result = await orchestrate_code_review(code_diff)
    print(result["synthesis"])

asyncio.run(main())