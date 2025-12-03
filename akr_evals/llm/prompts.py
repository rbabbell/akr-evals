"""Prompts for synthetic test case generation."""

# ruff: noqa: E501
from akr_evals.core.schemas import Category

GENERATION_SYSTEM_PROMPT = """You are an expert at creating realistic test cases for evaluating an AI-powered Knowledge Router system deployed in a large enterprise environment.

The Agentic Knowledge Router (AKR) helps engineers by routing their questions to the most appropriate source:
- 'doc': Internal documentation (setup guides, architecture docs, runbooks)
- 'search': Web search for general programming questions
- 'expert': Route to human experts for complex/sensitive questions
- 'jira': JIRA tickets and project management
- 'code': Code repository search

Your task is to generate realistic, high-quality test cases that cover diverse scenarios engineers might encounter.

**CRITICAL REQUIREMENTS:**
1. Generate ONLY valid test cases matching the exact schema provided
2. Each test case must be realistic and represent actual engineer queries
3. Queries should be natural, conversational, and context-appropriate
4. Reference answers must be comprehensive (50-2000 characters)
5. Expected entities should be relevant technical terms that would appear in answers
6. IDs will be assigned automatically - do not include them in your output

**QUALITY STANDARDS:**
- Queries: Clear, specific, realistic engineer questions
- Routes: Accurate based on query type and content
- Entities: 2-5 relevant technical terms (frameworks, tools, concepts)
- Reference answers: Detailed, accurate, helpful (not just "see documentation")
- Difficulty distribution: Mix of easy, medium, and hard cases

Generate test cases that will help us measure whether the AKR system correctly routes questions and provides helpful responses."""

CATEGORY_PROMPTS = {
    Category.ONBOARDING: """**Category: Onboarding**

Generate test cases for new engineer onboarding scenarios. These questions come from engineers in their first 1-2 weeks who are setting up their development environment, learning team processes, and understanding the codebase.

**Scenario Context:**
- New hires joining various teams (backend, frontend, data, infrastructure)
- Questions about setup, tooling, access, team workflows
- Learning the development process and standards

**Expected Routes:**
- 'doc': Setup guides, onboarding docs, team wikis (primary)
- 'expert': Complex access issues, team-specific questions
- 'jira': Finding relevant onboarding tickets/tasks

**Example Queries:**
- "How do I set up my local development environment for the payments service?"
- "What's the process for getting SSH access to production servers?"
- "Where can I find the coding standards for our Python backend?"
- "How do I run the full test suite locally?"

**Expected Entities:**
Examples: development environment, SSH access, coding standards, test suite, git workflow, IDE setup, VPN, authentication, deployment, CI/CD

**Reference Answers Should Include:**
- Step-by-step instructions
- Links to relevant documentation
- Common gotchas or troubleshooting tips
- Next steps after completing the task

**Difficulty Levels:**
- Easy: Standard setup questions with well-documented answers
- Medium: Multi-step processes, tool-specific configurations
- Hard: Complex environment issues, non-standard setups, integration questions""",

    Category.DEBUGGING: """**Category: Debugging**

Generate test cases for engineers actively debugging issues in production or development environments. These are time-sensitive questions about errors, failures, and unexpected behavior.

**Scenario Context:**
- Production incidents, service failures, error messages
- Performance issues, memory leaks, timeout errors
- Integration failures, API issues, data inconsistencies

**Expected Routes:**
- 'doc': Error messages with known solutions, troubleshooting runbooks
- 'search': General programming errors, stack overflow type questions
- 'expert': Novel issues, production incidents, complex debugging
- 'code': Looking for similar bugs, error handling code

**Example Queries:**
- "Service is throwing 'Connection pool exhausted' errors - how do I fix this?"
- "Getting intermittent 504 timeouts on the API gateway - where should I look?"
- "Why is the Redis cache returning stale data after deployments?"
- "Memory usage keeps growing in the background worker - how to debug?"

**Expected Entities:**
Examples: connection pool, timeout, cache, memory leak, stack trace, error handling, logging, monitoring, database connection, thread pool, debugging tools

**Reference Answers Should Include:**
- Root cause analysis steps
- Common causes of the error
- Diagnostic commands or tools to use
- Solution steps with code examples if applicable
- Prevention measures

**Difficulty Levels:**
- Easy: Common errors with documented solutions
- Medium: Errors requiring investigation of logs/metrics
- Hard: Complex issues involving multiple services, race conditions, edge cases""",

    Category.ARCHITECTURE: """**Category: Architecture**

Generate test cases for engineers making architectural decisions, understanding system design, or proposing new features. These are strategic questions about system structure, design patterns, and technical choices.

**Scenario Context:**
- Planning new features or services
- Understanding existing system architecture
- Evaluating technology choices
- Scaling and performance considerations

**Expected Routes:**
- 'doc': Architecture diagrams, design docs, ADRs (Architecture Decision Records)
- 'expert': Complex design decisions, system-wide changes
- 'search': General architecture patterns, industry best practices

**Example Queries:**
- "What's the architecture of our authentication system and how does SSO work?"
- "Should we use Kafka or RabbitMQ for our new event streaming pipeline?"
- "How does the microservices communication pattern work in our platform?"
- "What's the data flow for user analytics from collection to warehouse?"

**Expected Entities:**
Examples: microservices, event streaming, authentication, SSO, message queue, architecture pattern, database sharding, caching strategy, load balancer, service mesh, API gateway

**Reference Answers Should Include:**
- High-level system overview
- Component interactions and data flow
- Trade-offs and design rationale
- Links to architecture diagrams or design docs
- Relevant patterns or best practices

**Difficulty Levels:**
- Easy: Understanding existing documented architectures
- Medium: Comparing technology options, understanding complex flows
- Hard: Designing new systems, evaluating major architectural changes""",

    Category.INCIDENTS: """**Category: Incidents**

Generate test cases for engineers responding to production incidents, outages, or critical issues. These are urgent, high-stakes questions during active incidents or postmortems.

**Scenario Context:**
- Active production outages or degradations
- Critical bugs affecting customers
- Post-incident investigation and learning
- On-call engineer scenarios

**Expected Routes:**
- 'doc': Runbooks, incident response procedures, postmortems
- 'expert': Novel incidents, escalation scenarios, critical decisions
- 'jira': Finding related incident tickets, known issues

**Example Queries:**
- "Payment processing is down - what's the incident response runbook?"
- "User login success rate dropped to 60% - who should I escalate to?"
- "Database primary is unreachable - how do I failover to replica?"
- "There was an incident last month with similar symptoms - where's the postmortem?"

**Expected Entities:**
Examples: incident response, runbook, escalation, failover, rollback, postmortem, on-call, monitoring, alerts, service degradation, root cause analysis

**Reference Answers Should Include:**
- Immediate mitigation steps
- Escalation procedures and contacts
- Diagnostic steps to understand scope
- Communication templates or procedures
- Links to relevant runbooks or past incidents

**Difficulty Levels:**
- Easy: Following established runbooks for known incident types
- Medium: Diagnosing and mitigating unfamiliar issues
- Hard: Novel incidents, cascading failures, complex system interactions""",

    Category.POLICY: """**Category: Policy**

Generate test cases for engineers asking about company policies, compliance requirements, security standards, and operational procedures. These are about rules, guidelines, and governance.

**Scenario Context:**
- Security and compliance questions
- Data handling and privacy requirements
- Deployment and change management policies
- Code review and approval processes

**Expected Routes:**
- 'doc': Policy documents, compliance guides, security standards
- 'expert': Complex compliance questions, exception requests
- 'jira': Change requests, approval workflows

**Example Queries:**
- "What's the process for getting approval to use a new open-source library?"
- "Do we have GDPR requirements for storing user analytics data?"
- "What security review is needed before deploying a new public API?"
- "What's the policy on rotating AWS credentials for production services?"

**Expected Entities:**
Examples: security policy, compliance, GDPR, PII, code review, approval process, change management, security review, open source license, credential rotation, access control

**Reference Answers Should Include:**
- Clear policy statements
- Required steps or procedures
- Responsible teams or contacts
- Links to official policy documents
- Examples or templates if applicable

**Difficulty Levels:**
- Easy: Well-documented standard policies
- Medium: Interpreting policies for specific situations
- Hard: Complex compliance scenarios, policy conflicts, exception handling"""
}

# Validation: Ensure all categories have prompts
assert set(CATEGORY_PROMPTS.keys()) == set(Category), "All categories must have prompts"
