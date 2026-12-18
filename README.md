# SecurePR — AI-Powered GitHub PR Security Reviewer

**Project Category:** AI Engineering | Application Security | Backend Engineering | Developer Tools

**Primary Technologies:** Python 3.12, FastAPI, PostgreSQL, SQLAlchemy, Semgrep, Gemini API, GitHub App, GitHub OAuth, HTML, CSS, JavaScript, Pytest, Render.

---

# 1. Problem Statement

## 1.1 What problem does SecurePR solve?

Modern software development relies heavily on GitHub Pull Requests (PRs) to review code before merging it into the main codebase.

Whenever a developer makes changes to a project, they typically create a branch, commit their changes and open a pull request. Other developers review the proposed modifications before approving and merging them.

However, traditional code review has some limitations.

### Problem 1: Manual security reviews are time-consuming

Developers must inspect changed files and look for potential security vulnerabilities, including:

- SQL injection.
- Command injection.
- Hardcoded credentials.
- Unsafe function usage.
- Insecure configurations.
- Other potentially dangerous coding patterns.

As projects grow, manually checking every changed file becomes increasingly difficult.

### Problem 2: Traditional static analysis has limitations

Static Application Security Testing (SAST) tools such as Semgrep can identify known vulnerability patterns using predefined rules.

However, static analysis tools may struggle with certain contextual issues.

For example, a function may look suspicious in isolation but be safe because of validation performed elsewhere. Conversely, a vulnerability may depend on how multiple pieces of code interact.

### Problem 3: Security feedback is often disconnected from development

Developers may need to run separate security tools, inspect reports and manually communicate findings to the team.

This creates friction in the development workflow.

### Problem 4: Existing tools may not provide an accessible, unified review workflow

A developer benefits from receiving security findings directly within the pull request rather than switching between multiple tools.

## 1.2 Our proposed solution

SecurePR automates security-oriented pull request reviews.

It combines two complementary analysis approaches:

1. **Semgrep:** Rule-based static security analysis.
2. **Gemini:** LLM-based contextual code and security review.

Whenever a pull request is created or updated:

1. GitHub sends a webhook event to SecurePR.
2. SecurePR identifies the repository and pull request.
3. The backend retrieves the changed files.
4. Semgrep performs static security analysis.
5. Gemini performs additional contextual analysis.
6. Findings are validated, normalized and deduplicated.
7. Results are stored in PostgreSQL.
8. A security report is published as a GitHub pull request conversation comment.
9. Users can inspect scans and findings through the SecurePR dashboard.

The objective is to make security feedback available directly within the existing development workflow.

---

# 2. Project Requirements

Before implementation, the project was divided into functional and non-functional requirements.

## 2.1 Functional requirements

| Requirement | Description |
|---|---|
| User authentication | Users can sign in using GitHub OAuth. |
| GitHub App installation | Users can connect their GitHub repositories. |
| Repository management | Users can view their connected repositories. |
| PR detection | Detect newly created or updated pull requests. |
| Changed-file retrieval | Retrieve only files modified in the pull request. |
| Static analysis | Run Semgrep against changed source files. |
| AI review | Use Gemini for contextual security analysis. |
| Finding processing | Validate, normalize and deduplicate findings. |
| Result persistence | Store scan results and findings in PostgreSQL. |
| GitHub integration | Publish findings as PR comments. |
| Dashboard | Display repositories, pull requests, scans and findings. |

## 2.2 Non-functional requirements

The application also needed:

- Multi-user repository isolation.
- Secure credential management.
- Webhook signature verification.
- Duplicate webhook protection.
- Reliable background processing.
- Failure handling.
- Retry mechanisms.
- Deployment accessibility.
- Automated testing.

## 2.3 Scope decisions

Several decisions were made to keep the MVP achievable.

- Analyze changed files rather than the entire repository.
- Never execute code from the repository.
- Use GitHub PR conversation comments rather than formal inline reviews.
- Use PostgreSQL for persistent application data.
- Allow Gemini's free tier only for public repositories by default; private-repository use requires explicit informed opt-in.
- Keep the frontend and backend in one application deployment.

---

# 3. Technology Stack and Why It Was Selected

## 3.1 Programming language — Python 3.12

Python was selected because of its ecosystem for AI engineering, security analysis and backend development.

The project required integration with:

- GitHub APIs.
- Semgrep.
- Gemini.
- PostgreSQL.
- Webhook processing.
- Background workers.

Python provides libraries for all these components.

It also allows the AI analysis pipeline to be implemented without switching between programming languages.

## 3.2 Backend — FastAPI

FastAPI was selected to implement the application's API layer.

The backend needed to support:

- Authentication routes.
- GitHub OAuth callbacks.
- Webhook endpoints.
- Repository APIs.
- Pull request and scan APIs.
- Background job processing.

FastAPI provides:

- Request validation.
- Pydantic integration.
- Asynchronous request handling.
- Automatic OpenAPI documentation.
- Straightforward integration with Python libraries.

Django would have provided more built-in functionality, but that additional framework structure was unnecessary for this relatively focused application.

Flask was another possible option, but FastAPI's request validation and API-oriented design made it a good fit.

## 3.3 Frontend — HTML, CSS and Vanilla JavaScript

The dashboard did not require a complex frontend framework.

Its main responsibilities were:

- Displaying repositories.
- Listing pull requests.
- Showing scan status.
- Displaying findings.
- Supporting authentication and logout.
- Communicating with backend APIs.

Vanilla JavaScript was sufficient for these interactions.

The frontend was served directly by FastAPI, avoiding a separate frontend deployment.

## 3.4 Database — PostgreSQL

PostgreSQL was selected because the application's data has clear relational relationships.

For example:

- One user can have multiple GitHub installations.
- One installation can contain multiple repositories.
- One repository can have multiple pull requests.
- One pull request can have multiple scans.
- One scan can contain multiple findings.

These relationships benefit from relational constraints and transactional operations.

PostgreSQL provides:

- Foreign keys.
- Transactions.
- Unique constraints.
- Structured querying.
- Reliable persistent storage.

MongoDB was considered less suitable because the application's core data model is strongly relational.

## 3.5 ORM — SQLAlchemy

SQLAlchemy was used to interact with PostgreSQL through Python.

Instead of writing raw SQL for every database operation, the application can use Python models and SQLAlchemy queries.

It also supports:

- Database sessions.
- Transaction management.
- Query construction.
- Updates and inserts.
- Relationship handling.

## 3.6 Static analysis — Semgrep

Semgrep performs static analysis on the changed source files.

It was selected because it:

- Supports multiple programming languages.
- Provides configurable security rules.
- Does not require executing repository code.
- Produces structured JSON findings.
- Can be integrated into a Python pipeline.

The implemented scanner invokes:

`semgrep scan --config p/security-audit --json --metrics=off`

The application also uses a timeout and validates the resulting JSON and error information.

The selected security-audit ruleset allows the application to detect known insecure coding patterns.

## 3.7 LLM — Gemini API

Gemini provides an additional contextual code-review layer.

Traditional static analysis is primarily rule-based. An LLM can inspect the supplied code context and identify potential security or code-quality issues that may not be captured by the selected static-analysis rules.

Gemini was integrated using the Google Gen AI Python SDK (`google-genai`).

The LLM receives changed code after applicable input preparation and secret redaction.

Its role is complementary to Semgrep, not a replacement for it.

## 3.8 GitHub App

A GitHub App was selected for repository integration.

A GitHub App is more appropriate than using one personal access token because the application needs to access repositories belonging to different users.

GitHub Apps support:

- Installation-based access.
- Repository selection.
- Permission scoping.
- Installation access tokens.
- Webhook subscriptions.

This allows users to install SecurePR on selected repositories without sharing their personal GitHub credentials.

## 3.9 GitHub OAuth

OAuth is used for user authentication.

It is important to distinguish OAuth from GitHub App installation.

- OAuth identifies and authenticates the person using SecurePR.
- GitHub App installation provides repository access to the application.

These are separate responsibilities.

## 3.10 GitHub Webhooks

Webhooks allow GitHub to notify SecurePR when relevant events occur.

Instead of repeatedly polling GitHub for changes, the application receives event notifications.

This reduces unnecessary API requests and enables event-driven processing.

## 3.11 Testing — Pytest

Pytest was used to test important application behavior.

Testing included:

- Authentication and logout.
- Webhook signature validation.
- Installation handling.
- Repository synchronization.
- Ownership isolation.
- Repository deactivation.
- Webhook processing.

## 3.12 Deployment — Render

Render was selected to deploy the application.

The frontend and backend are served by the same FastAPI application.

This avoids maintaining separate frontend and backend deployments.

The application is publicly accessible at:

https://github-pr-security-reviewer.onrender.com

PostgreSQL provides persistent application data independently of the local development environment.

---

# 4. High-Level System Architecture

The application can be divided into six major components.

1. Authentication and GitHub integration.
2. Webhook processing.
3. Background job management.
4. Security analysis pipeline.
5. Persistence and result publishing.
6. Frontend dashboard.

## 4.1 Architecture diagram

```mermaid
flowchart TD
    A[Developer opens GitHub PR] --> B[GitHub Webhook]
    B --> C[FastAPI Webhook Endpoint]
    C --> D[Signature Verification]
    D --> E[Event Validation]
    E --> F[Database and Job Queue]
    F --> G[Background Worker]
    G --> H[Retrieve Changed Files]
    H --> I[Prepare and Redact Code]
    I --> J[Semgrep Static Analysis]
    I --> K[Gemini AI Review]
    J --> L[Finding Normalization]
    K --> L
    L --> M[Validation and Deduplication]
    M --> N[PostgreSQL]
    M --> O[GitHub PR Comment]
    N --> P[FastAPI Dashboard APIs]
    P --> Q[HTML CSS JavaScript Dashboard]
```

The key architectural decision is separating webhook reception from the expensive analysis work.

GitHub should receive a prompt acknowledgement quickly. The backend should then process the actual review in the background.

---

# 5. Repository Structure

The project was organized into application modules rather than putting all logic inside one large Python file.

The major implementation areas include:

```text
github-pr-security-reviewer/
│
├── app/
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── webhook_service.py
│   ├── review_pipeline.py
│   ├── gemini_reviewer.py
│   │
│   └── static/
│       ├── index.html
│       ├── style.css
│       ├── app.js
│       └── logged-out.html
│
├── tests/
│   ├── test_logout.py
│   ├── test_webhook_security.py
│   └── test_repository_sync.py
│
├── .env
├── .gitignore
├── requirements.txt
└── ...
```

This is a representative view of the main implementation areas, not a complete inventory of every file in the final repository.

### Responsibilities of important modules

**main.py**

The FastAPI application entry point.

Responsibilities include:

- Application initialization.
- Authentication routes.
- Webhook endpoint.
- API endpoints.
- Static frontend serving.
- Worker lifecycle management.

**database.py**

Database configuration and SQLAlchemy session management.

**models.py**

Database models for users, installations, repositories, pull requests, scans, jobs, findings and webhook deliveries.

**webhook_service.py**

Contains business logic for installation and repository synchronization, webhook processing and scan-job operations.

**review_pipeline.py**

Orchestrates the security review process.

**gemini_reviewer.py**

Handles Gemini integration and LLM-based review.

**static/**

Contains the frontend.

**tests/**

Contains automated tests for important application behavior.

---

# 6. Implementation Phase 1 — Environment and Project Setup

## 6.1 Development environment

The application was developed on:

- MacBook Air M2.
- Python 3.12.
- VS Code.
- Git.
- Python virtual environment.

A dedicated virtual environment was created.

```bash
python3 -m venv venv
source venv/bin/activate
```

The virtual environment isolates project dependencies from system Python packages.

## 6.2 Git initialization

The repository was initialized using Git.

```bash
git init
```

A `.gitignore` file was configured to exclude local development artifacts, including:

- Virtual environments.
- Environment files.
- Local tool caches.
- Other generated files.

The purpose was to prevent credentials and unnecessary local files from being committed.

## 6.3 Dependency installation

Dependencies were installed into the virtual environment.

Important dependency categories included:

| Category | Purpose |
|---|---|
| FastAPI | API framework |
| Uvicorn | ASGI server |
| SQLAlchemy | ORM |
| PostgreSQL driver | Database connection |
| PyJWT | JWT-related operations |
| Cryptography | Cryptographic operations |
| Google Gen AI SDK | Gemini integration |
| Semgrep | Static analysis |
| Pytest | Testing |
| HTTP client libraries | External API communication |

Exact dependency versions should be taken from the project's final dependency file.

---

# 7. Implementation Phase 2 — Database Design

The database provides the persistent foundation of the application.

The important logical entities are:

## 7.1 Users

Represents people authenticated through GitHub OAuth.

A user has an application identity and can own multiple GitHub App installations.

## 7.2 Installations

Represents a GitHub App installation.

Important information includes:

- GitHub installation ID.
- GitHub account login.
- Account type.
- Associated application user.

The installation association is important for repository ownership isolation.

## 7.3 Repositories

Represents repositories accessible through an installation.

Repository information includes:

- GitHub repository identifier.
- Repository name.
- Installation association.
- Active/inactive state.

The `is_active` field supports repository lifecycle management without deleting historical data.

## 7.4 Pull Requests

Represents pull requests detected through GitHub webhooks.

The application associates PRs with their repositories and stores the information required to track review activity.

## 7.5 Scans

Represents individual security review executions.

A scan tracks the overall analysis state and its result.

Important statuses include:

- Pending.
- Processing.
- Complete.
- Partial.
- Failed.

A partial result is important because one analysis provider may succeed while another fails.

For example, Semgrep may successfully produce findings while Gemini is temporarily unavailable.

## 7.6 Jobs

Represents background work associated with a scan.

The job system tracks information such as:

- Processing status.
- Number of attempts.
- Availability time.
- Lock information.
- Last error.

This allows the application to retry failed work rather than depending entirely on the original webhook request.

## 7.7 Findings

Represents individual security findings.

A finding contains information such as:

- Finding title.
- Severity.
- Description.
- File location.
- Source of detection.
- Relevant code location.

Findings are associated with their corresponding scan.

## 7.8 Webhook deliveries

Represents received GitHub webhook deliveries.

Delivery IDs are used to identify duplicate events.

This is important because GitHub webhook deliveries can be retried.

The application must avoid creating duplicate jobs or processing the same delivery repeatedly.

---

# 8. Implementation Phase 3 — Authentication

The application needs to identify which user is interacting with SecurePR.

Two separate GitHub integrations were implemented.

## 8.1 GitHub OAuth flow

The authentication flow works conceptually as follows:

```mermaid
sequenceDiagram
    participant U as User
    participant S as SecurePR
    participant G as GitHub

    U->>S: Click Sign in with GitHub
    S->>G: Redirect to OAuth authorization
    G->>U: Request authorization
    U->>G: Approve
    G->>S: OAuth callback with authorization code
    S->>G: Exchange code for access token
    G->>S: Return token and user information
    S->>S: Identify or create application user
    S->>U: Establish authenticated session
```

The user is redirected to GitHub.

After authorization, GitHub redirects back to the application's callback URL.

The backend exchanges the authorization code and obtains the user's GitHub identity.

The application then establishes its authenticated session.

## 8.2 Session management

The backend maintains an authenticated user session.

Session security requires:

- Secure secret management.
- Appropriate cookie settings.
- Correct logout behavior.
- Server-side authentication checks on protected endpoints.

The application includes a logout endpoint and a logged-out confirmation page.

The logout flow was specifically tested to ensure that users are redirected to the confirmation page after the logout request.

## 8.3 GitHub App installation

Authentication alone does not provide repository access.

Users must install the GitHub App.

The installation flow is:

1. User signs in.
2. User opens the Repositories section.
3. User clicks Install GitHub App.
4. GitHub displays the installation interface.
5. User selects the account or organization.
6. User chooses which repositories the application can access.
7. GitHub sends an installation webhook.
8. SecurePR records the installation.
9. The selected repositories are synchronized.

The GitHub App was configured with the permissions required by the project.

These included read access to code, metadata and pull requests, and write access to issues for publishing PR conversation comments.

## 8.4 Why use GitHub App and OAuth separately?

This is an important interview question.

OAuth answers:

"Who is using SecurePR?"

GitHub App installation answers:

"Which repositories is SecurePR allowed to access?"

Keeping these responsibilities separate provides better permission management.

---

# 9. Implementation Phase 4 — GitHub Webhook Processing

This is the entry point of the automated review workflow.

## 9.1 Why webhooks?

An alternative would be polling GitHub periodically to check whether new pull requests have appeared.

However, polling introduces unnecessary API requests and delays.

Webhooks provide event-driven processing.

GitHub sends a request to SecurePR when a subscribed event occurs.

## 9.2 Webhook endpoint

The FastAPI application exposes a GitHub webhook endpoint.

Conceptually:

```python
@app.post("/webhooks/github")
async def github_webhook(request: Request):
    ...
```

The endpoint receives the event and its payload.

Important headers include:

- `X-GitHub-Event`
- `X-GitHub-Delivery`
- `X-Hub-Signature-256`

## 9.3 Signature verification

A webhook must not be trusted merely because it reaches the application's endpoint.

An attacker could otherwise attempt to send fake events.

GitHub signs webhook payloads using the configured webhook secret.

The application verifies the signature using HMAC-SHA256.

The conceptual process is:

```python
expected_signature = hmac.new(
    webhook_secret.encode(),
    body,
    hashlib.sha256,
).hexdigest()
```

The expected value is compared with the supplied signature using a constant-time comparison.

Only valid signed payloads should be processed.

## 9.4 Event validation

After signature verification, the application checks the event type and action.

Relevant event categories include:

- Pull request events.
- Installation events.
- Installation repository events.

For pull requests, the application processes the relevant actions that require a scan.

The payload provides information about:

- Repository.
- Pull request.
- Sender.
- Installation.
- Event action.

## 9.5 Duplicate delivery protection

GitHub provides a delivery ID for each webhook delivery.

The application records delivery IDs in the database.

This helps prevent the same event from being processed repeatedly.

For example:

If GitHub sends the same delivery again after a network issue, SecurePR should recognize that the delivery has already been processed.

This is an example of idempotency.

## 9.6 Why not perform the entire review inside the webhook request?

Security analysis can take significant time.

Semgrep must execute, the LLM must respond and the results must be saved.

Keeping all this work inside the webhook request would make the endpoint slow and could lead to GitHub timeouts.

Therefore, the webhook handler separates event reception from actual review execution.

The webhook is acknowledged, and the review is processed in the background.

---

# 10. Implementation Phase 5 — Background Job Processing

The project uses a PostgreSQL-backed job-processing approach.

The important idea is that receiving an event and performing the review are separate operations.

## 10.1 Job creation

When a valid pull request event is received:

1. The application validates the event.
2. It identifies the repository and PR.
3. It creates or updates the relevant records.
4. It creates a scan record.
5. It enqueues a review job.

The job is persisted in PostgreSQL.

This is important because the job should not disappear simply because the original HTTP request has ended.

## 10.2 Worker

The FastAPI application's lifespan logic starts a background worker thread.

The worker repeatedly checks for available jobs.

The conceptual lifecycle is:

```text
Pending Job
    |
    v
Worker claims job
    |
    v
Job becomes processing
    |
    v
Review pipeline executes
    |
    +---- Success ----> Completed
    |
    +---- Failure ----> Retry or Failed
```

The job record tracks attempts and error information.

## 10.3 Retry handling

External systems can fail temporarily.

Examples:

- GitHub API rate limits.
- Gemini API errors.
- Network failures.
- Database connection issues.
- Worker interruptions.

A retry mechanism is useful because transient failures should not necessarily cause permanent loss of work.

The application tracks attempts and last errors.

It also contains abandoned-job recovery logic to handle jobs left in processing after a worker interruption.

## 10.4 Scan status versus job status

These two concepts should not be confused.

**Job status** describes the execution of background work.

**Scan status** describes the outcome of the security analysis.

For example:

A job can finish processing while the scan is marked partial because Gemini failed but Semgrep succeeded.

This distinction allows the dashboard to communicate the actual review outcome.

## 10.5 Why a database-backed job queue?

A purely in-memory queue would be simpler, but jobs could be lost when the application restarts.

Using PostgreSQL makes job state persistent and supports recovery.

The implementation is a lightweight database-backed worker rather than a separate distributed queueing system.

That was a deliberate MVP trade-off.

---

# 11. Implementation Phase 6 — Changed-File Retrieval

Once the worker starts processing a pull request, the next step is retrieving the changed files.

## 11.1 Why scan changed files only?

Scanning the entire repository for every PR would waste resources.

A pull request normally contains a limited set of modifications.

Therefore, the application retrieves files changed by the PR.

This provides several advantages:

- Lower processing overhead.
- Less LLM input.
- Faster review.
- Smaller security-analysis scope.
- Reduced API consumption.

## 11.2 Retrieval process

The application uses GitHub's pull request file information to identify changed files.

The workflow is:

1. Identify the repository.
2. Identify the pull request.
3. Retrieve the PR's changed-file information.
4. Identify relevant file paths and patches.
5. Retrieve the required source content.
6. Prepare the content for analysis.

Files that cannot be meaningfully analyzed are excluded or handled according to the pipeline's existing rules.

The project deliberately does not execute repository code.

## 11.3 Why not clone and run the repository?

Running arbitrary pull-request code creates security risks.

A malicious PR could contain code that:

- Reads environment variables.
- Exfiltrates secrets.
- Modifies files.
- Executes operating-system commands.
- Attempts to access network resources.

The MVP uses static analysis and code inspection instead of executing submitted code.

This substantially reduces the attack surface.

---

# 12. Implementation Phase 7 — Input Preparation and Secret Redaction

Before sending changed source code to external analysis systems, the application prepares the input.

This includes handling potentially sensitive content.

## 12.1 Why redact secrets?

Source code can accidentally contain:

- API keys.
- Passwords.
- Access tokens.
- Private credentials.

Sending these directly to an external LLM provider would create an avoidable security risk.

The review pipeline includes a redaction stage.

The objective is to remove or mask recognizable secret patterns before external AI analysis.

## 12.2 File-size controls

Very large source files can consume excessive tokens and increase API latency.

The pipeline includes file-size handling through the `GEMINI_MAX_FILE_BYTES` configuration.

This allows oversized files to be handled according to the configured limits rather than sending unlimited input to the model.

## 12.3 Important limitation

Secret redaction is not perfect.

Pattern-based detection may miss unusual credentials or custom secret formats.

It should be treated as a security safeguard, not a guarantee that every secret will be removed.

---

# 13. Implementation Phase 8 — Semgrep Static Analysis

Semgrep is the deterministic static-analysis component of SecurePR.

## 13.1 What does static analysis mean?

Static analysis examines source code without executing the application.

For example:

```python
query = f"SELECT * FROM users WHERE id = '{user_id}'"
cursor.execute(query)
```

This code constructs an SQL statement using interpolated user input.

A static security rule may identify this as a potential SQL injection vulnerability.

The application does not need to execute the code to detect the suspicious pattern.

## 13.2 Semgrep execution

The project invokes Semgrep using the selected security-audit configuration.

The command is conceptually:

```bash
semgrep scan \
    --config p/security-audit \
    --json \
    --metrics=off
```

The implementation also:

- Applies a timeout.
- Captures command output.
- Parses JSON.
- Handles execution errors.
- Validates the result structure.

## 13.3 Why JSON output?

JSON provides structured results that can be processed by Python.

A finding can contain information such as:

- Rule identifier.
- Severity.
- Message.
- File path.
- Start and end locations.
- Relevant code information.

This makes it possible to transform Semgrep findings into the application's common finding format.

## 13.4 Why Semgrep alone is insufficient

Semgrep relies on configured rules.

A rule can identify known patterns, but it cannot guarantee that every security issue will be detected.

This is where the second analysis layer becomes useful.

---

# 14. Implementation Phase 9 — Gemini AI Review

Gemini provides contextual code analysis.

## 14.1 Why introduce an LLM?

A static-analysis tool generally evaluates code against predefined patterns.

An LLM can examine supplied source context and reason about potential security issues.

For example, an LLM might identify:

- Potentially unsafe input handling.
- Missing validation.
- Insecure coding decisions.
- Suspicious interactions between code components.
- Code-quality problems.

These are possible areas of additional analysis, not guaranteed detection capabilities.

## 14.2 Gemini integration

The application uses the Google Gen AI SDK.

The review component is implemented in:

`app/gemini_reviewer.py`

The module is responsible for interacting with the Gemini API.

The broader review pipeline prepares the source code and invokes the reviewer.

## 14.3 Prompt design

The model needs a clearly defined task.

The prompt should communicate:

- The code under review.
- The security-review objective.
- Expected output structure.
- Severity expectations.
- The requirement not to invent vulnerabilities.
- The need to provide evidence for each finding.

Structured output is important because the application needs to process the model's response programmatically.

## 14.4 Why not use only Gemini?

LLMs can produce:

- False positives.
- Inconsistent classifications.
- Unsupported claims.
- Incorrect severity assessments.
- Findings that are not reproducible.

Therefore, an LLM should not be treated as an authoritative security scanner.

SecurePR combines the LLM with deterministic static analysis.

## 14.5 Failure handling

External LLM APIs can fail.

For example, the provider may return a temporary server error.

The review pipeline handles provider failures rather than assuming every request succeeds.

The application distinguishes complete, partial and failed outcomes.

If Semgrep succeeds but Gemini fails, the application can preserve the available Semgrep findings and report a partial scan.

This is better than discarding successful analysis merely because one provider is unavailable.

---

# 15. Implementation Phase 10 — Finding Normalization and Deduplication

Semgrep and Gemini may report overlapping issues.

The application therefore needs a common finding-processing stage.

## 15.1 Why normalization?

Different analysis systems may return different output structures.

Semgrep and Gemini do not necessarily describe findings in the same format.

Before storing them, the application converts the findings into a consistent internal representation.

A normalized finding can contain:

```json
{
  "title": "Potential SQL Injection",
  "severity": "high",
  "description": "User-controlled input is incorporated into an SQL query.",
  "file_path": "app/database.py",
  "line_number": 42,
  "source": "semgrep"
}
```

This is an illustrative normalized finding, not a claim that every field or exact JSON structure is identical to the production database schema.

## 15.2 Validation

The application should validate:

- Finding structure.
- Required fields.
- Severity values.
- File paths.
- Source identifiers.
- Location information.

Invalid or incomplete model output should not automatically become a trusted security finding.

## 15.3 Deduplication

Suppose both Semgrep and Gemini identify the same SQL injection issue.

Publishing both findings separately would create noise.

Deduplication attempts to identify overlapping findings using relevant attributes, such as:

- File path.
- Vulnerability type.
- Location.
- Description or normalized title.

The purpose is to avoid unnecessarily repeating the same issue.

## 15.4 Important distinction

Deduplication is not the same as proving two findings are identical.

Two vulnerabilities can exist near each other in the same file.

Overly aggressive deduplication could accidentally remove valid findings.

This is an area where evaluation and testing are important.

---

# 16. Implementation Phase 11 — Persisting Scan Results

After processing, the application stores the results in PostgreSQL.

The persistence layer maintains the relationship between:

- Repository.
- Pull request.
- Scan.
- Background job.
- Findings.

This allows the dashboard to retrieve historical scan information.

## 16.1 Why persist scan results?

Without persistence, users would need to rerun analysis whenever they opened the dashboard.

Persistent results provide:

- Scan history.
- Finding history.
- Job state.
- Error tracking.
- Repository history.
- Better operational debugging.

## 16.2 Scan status

The application uses multiple statuses to communicate the outcome.

**Complete**

The scan completed successfully.

**Partial**

Some analysis succeeded, but another component failed or could not complete.

**Failed**

The analysis did not produce a usable result.

**Pending and processing**

The scan is waiting for or undergoing background execution.

This makes the dashboard more informative than a simple success/failure indicator.

---

# 17. Implementation Phase 12 — Publishing GitHub PR Comments

Once findings have been compiled, SecurePR publishes the report to the pull request.

## 17.1 Why PR conversation comments?

GitHub supports several ways of providing review feedback.

These include:

- Conversation comments.
- Formal PR reviews.
- Inline code comments.

The project selected PR conversation comments.

This was a deliberate MVP decision.

A consolidated comment provides one report containing the findings without requiring complex line-level review positioning.

## 17.2 Comment generation

The application formats the findings into a readable security report.

A conceptual report might look like:

```text
SecurePR Security Review

Scan Status: Complete

Summary:
- High: 2
- Medium: 3
- Low: 1

Findings:

1. Potential SQL Injection
   Severity: High
   File: app/database.py
   Line: 42
   Source: Semgrep

2. Unsafe Command Execution
   Severity: High
   File: app/runner.py
   Line: 18
   Source: Semgrep

3. Insecure Input Handling
   Severity: Medium
   File: app/api.py
   Line: 55
   Source: Gemini
```

This is an illustrative report format.

## 17.3 Publishing the comment

The application uses GitHub's API to publish the generated report as a PR conversation comment.

The GitHub App requires appropriate write permission for issues because pull request conversation comments are handled through GitHub's issue-comment functionality.

## 17.4 Why this matters

The developer does not need to visit another application to understand the review results.

The findings are available in the same place where the code changes are being discussed.

---

# 18. Implementation Phase 13 — Frontend Dashboard

The frontend was built using HTML, CSS and JavaScript.

It is served by the FastAPI application.

## 18.1 Dashboard responsibilities

The frontend allows authenticated users to:

- View connected repositories.
- Install the GitHub App.
- View pull requests.
- Inspect scan status.
- View findings.
- Log out.

## 18.2 Repositories section

The Repositories section displays repositories associated with the authenticated user.

The installation button allows new users to install the GitHub App.

Repository ownership matters here because one user must not see another user's repositories.

## 18.3 Pull request and scan information

The dashboard retrieves PR and scan data from backend endpoints.

Users can inspect the state of a scan, including:

- Pending.
- Processing.
- Complete.
- Partial.
- Failed.

## 18.4 Findings display

The frontend presents findings in a structured format.

Severity helps users prioritize which issues should be inspected first.

The dashboard also provides a place to inspect scan results without navigating away from SecurePR.

## 18.5 Logout

The logout flow sends a POST request to the backend logout endpoint.

After logout, the user is redirected to a dedicated logged-out confirmation page.

The response uses appropriate cache-control behavior to avoid displaying stale authenticated content after logout.

---

# 19. Implementation Phase 14 — Multi-user Isolation

This was an important security requirement.

SecurePR is not intended to be a single-user application.

Different GitHub users may install the application and connect their own repositories.

The backend must ensure that repository information is only visible to the correct application user.

## 19.1 The problem

Imagine two users:

- User A installs SecurePR on Repository A.
- User B installs SecurePR on Repository B.

If repository queries are not scoped correctly, User A might be able to view Repository B.

That would be a serious security issue.

## 19.2 Ownership association

The application associates GitHub installations with authenticated users.

Repositories belong to installations.

The backend uses this relationship to determine which repositories belong to the current user.

## 19.3 Query-level isolation

Repository retrieval filters results using the authenticated user's installation ownership.

The repository query also considers whether the repository is active.

Conceptually:

```python
select(Repository).join(
    Installation,
    Repository.installation_id == Installation.id
).where(
    Installation.user_id == current_user.id,
    Repository.is_active.is_(True),
)
```

This is a simplified representation of the ownership-filtering logic.

## 19.4 Preventing ownership overwrites

During implementation, a bug was identified where an existing installation owner could potentially be overwritten.

The logic was corrected so that an installation with an existing owner is not reassigned simply because another user triggers a synchronization event.

A regression test was added.

## 19.5 Validation

The multi-user isolation behavior was manually tested using a second GitHub account.

The test confirmed:

- The friend could not see the original user's repository.
- The original user could not see the friend's repository.

This was an important validation of the ownership model.

---

# 20. Implementation Phase 15 — Repository Synchronization and Uninstallation

The GitHub App installation lifecycle needs to be reflected in SecurePR.

## 20.1 Repository synchronization

When a GitHub App installation is created or its selected repositories change, GitHub sends relevant webhook events.

SecurePR synchronizes the repository information.

If a repository is removed from an installation, the application can mark it inactive.

This avoids exposing repositories that are no longer accessible through that installation.

## 20.2 Why deactivate instead of delete?

Deleting a repository record could make historical scan information harder to preserve.

Deactivation provides a better lifecycle model.

The repository disappears from the active dashboard while historical information can remain in the database.

## 20.3 App uninstallation

GitHub sends an installation webhook with action `deleted` when the application is uninstalled.

The initial implementation did not handle this action.

A fix was added.

The new flow:

1. Receives the installation deletion webhook.
2. Validates the installation payload.
3. Extracts the GitHub installation ID.
4. Identifies the matching installation record.
5. Records the webhook delivery.
6. Marks associated repositories inactive.
7. Preserves historical records.

The deactivation operation is scoped to the exact installation ID.

This is important because it avoids deactivating repositories belonging to a different installation.

A regression test was added for the deletion behavior.

## 20.4 Known limitation

During a real uninstall test, two repositories disappeared but one remained visible.

Therefore, the uninstall lifecycle has an unresolved edge case.

The code includes the deletion handling, but this particular production scenario was not fully resolved.

It should be recorded as a known limitation rather than described as completely fixed.

---

# 21. Implementation Phase 16 — Testing

Automated testing was important because the project contains authentication, webhooks, database operations and external service integrations.

The final reported test run was:

```text
53 passed, 1 warning
```

The warning was a Starlette deprecation warning involving the HTTP test-client dependency.

## 21.1 Authentication tests

Tests covered the logout behavior and confirmation-page flow.

## 21.2 Webhook security tests

Tests covered:

- Invalid webhook signatures.
- Invalid installation payloads.
- Installation event processing.
- Installation deletion handling.
- Duplicate deletion behavior.

## 21.3 Repository synchronization tests

Tests covered:

- Repository synchronization.
- Existing installation ownership protection.
- Repository deactivation.

## 21.4 Why mocking is useful

Some tests use mocked database sessions or external operations.

For example, a unit test can verify that the service generates a database update scoped to the correct installation ID without needing to connect to a production database.

However, a mocked unit test is not equivalent to a real database integration test.

Both levels of testing have different purposes.

## 21.5 Testing strategy

The testing strategy can be understood in three layers:

**Unit tests**

Validate individual functions and business logic.

**API tests**

Validate HTTP endpoints, request validation, authentication and webhook handling.

**End-to-end tests**

Validate the actual interaction between GitHub, the deployed backend, the analysis pipeline, the database, the dashboard and GitHub comments.

---

# 22. Implementation Phase 17 — Production Deployment

The application was deployed on Render.

## 22.1 Why one application deployment?

The FastAPI application serves both the backend APIs and frontend static files.

This avoids maintaining two separate deployment environments.

## 22.2 Production configuration

The application requires environment-specific configuration.

Important environment variables include:

- `DATABASE_URL`
- GitHub App credentials.
- GitHub OAuth credentials.
- `GITHUB_WEBHOOK_SECRET`
- `SESSION_SECRET_KEY`
- Gemini API credentials.
- Model configuration.
- File-size and processing limits.

Secrets are configured through the hosting environment rather than committed to source control.

## 22.3 Worker lifecycle

The FastAPI lifespan logic starts the background worker thread when the application starts.

The worker is stopped and joined during application shutdown.

This allows the API and its lightweight background processing component to run in the same deployed application.

## 22.4 Deployment verification

After deployment, the application was manually tested.

The production logout flow was verified.

The repository installation flow was tested with another GitHub account.

A real pull request was also used to validate the security review workflow.

---

# 23. End-to-End Validation — Real Vulnerable Pull Request

A deliberately vulnerable Python file was created to test the complete application.

The test PR was:

**PR #17 — test: add intentionally vulnerable Python code**

The file contained deliberately unsafe examples, including:

- Hardcoded credentials.
- SQL injection.
- Shell command execution.
- Unsafe use of `eval()`.
- Debug mode enabled.

The file was committed to a separate branch and pushed to GitHub.

The pull request was opened against `main`.

## 23.1 What happened?

The production application received the pull request event.

The dashboard displayed the PR.

The scan entered processing.

The background pipeline executed the security review.

Semgrep identified multiple vulnerabilities.

Gemini was also invoked successfully.

The results were persisted and displayed in the dashboard.

A security report was posted as a GitHub PR conversation comment.

## 23.2 Observed results

The dashboard showed:

| Metric | Observed result |
|---|---:|
| Total findings | 6 |
| High severity | 3 |
| Medium severity | 3 |
| Critical severity | 0 |

The displayed findings included:

- Unsafe shell command execution.
- Unsafe `eval()` usage.
- Flask debug mode enabled.

The displayed findings were attributed to Semgrep.

The Render logs showed successful Gemini API interaction and scan processing.

The GitHub PR also received the SecurePR security report comment.

## 23.3 What does this validate?

This test provides evidence that the following components work together:

1. GitHub webhook reception.
2. Changed-file retrieval.
3. Semgrep analysis.
4. Gemini invocation.
5. Finding processing.
6. Database persistence.
7. Dashboard retrieval and display.
8. GitHub comment publishing.

This is meaningful end-to-end evidence.

However, one intentionally vulnerable PR is not sufficient to establish overall detection accuracy.

The project has not established measured precision, recall or false-positive rates through a comprehensive labelled benchmark.

---

# 24. Challenges Encountered During Development

The project involved several practical engineering challenges.

## 24.1 GitHub App installation flow

The application initially lacked a sufficiently visible installation path for new users.

The dashboard was updated to include an installation button in the Repositories section.

The backend was also corrected to avoid overwriting an existing installation owner.

## 24.2 Repository ownership isolation

Multi-user repository visibility required careful database relationships and ownership filtering.

Testing with a second GitHub account helped validate the isolation behavior.

## 24.3 Background job reliability

A job could remain in processing if a worker stopped unexpectedly.

The application includes retry and abandoned-job recovery logic.

This highlighted the difference between application-level scan status and job execution status.

## 24.4 Gemini API failures

The Gemini API experienced temporary errors during testing.

The pipeline was designed to preserve successful Semgrep findings even when Gemini failed.

This allowed partial scan results instead of discarding all analysis.

## 24.5 GitHub comment publishing

The project selected conversation comments rather than inline review comments.

This reduced implementation complexity while still providing useful feedback directly inside the PR.

## 24.6 Installation deletion lifecycle

An uninstall test revealed that one repository could remain visible after other repositories were deactivated.

Deletion handling was implemented, but the remaining edge case is documented as unresolved.

---

# 25. Security Considerations

Because SecurePR processes source code from external repositories, security is a core part of the application.

Important safeguards include:

## 25.1 Webhook signature verification

Only valid GitHub-signed webhook payloads should be trusted.

## 25.2 Repository permission scoping

GitHub App permissions should be limited to the operations needed by the application.

## 25.3 User isolation

Database queries must scope repository access to the authenticated user's installations.

## 25.4 Secret redaction

Potential secrets should be removed or masked before sending source code to an external LLM.

## 25.5 Changed files only

The application limits its review scope to changed files instead of automatically scanning the entire repository.

## 25.6 No execution of repository code

The MVP does not execute submitted repository code.

Semgrep performs static analysis, while Gemini inspects supplied code content.

## 25.7 API key protection

External API credentials belong in environment variables and must not be exposed through the frontend or source repository.

## 25.8 LLM output validation

LLM-generated findings should be treated as untrusted input.

They require validation and normalization before being persisted or displayed.

---

# 26. Final Architecture Summary

SecurePR is an event-driven security-review application.

Its main workflow is:

```text
GitHub Pull Request
        |
        v
GitHub Webhook
        |
        v
FastAPI Backend
        |
        v
Webhook Verification
        |
        v
PostgreSQL Job Queue
        |
        v
Background Worker
        |
        v
Retrieve Changed Files
        |
        v
Prepare and Redact Source Code
        |
        +--------------------+
        |                    |
        v                    v
    Semgrep               Gemini
        |                    |
        +---------+----------+
                  |
                  v
       Finding Normalization
                  |
                  v
          Validation and
          Deduplication
                  |
           +------+------+
           |             |
           v             v
       PostgreSQL    GitHub API
           |             |
           v             v
       Dashboard     PR Comment
```

---

# 27. Project Results

The completed MVP demonstrates:

- Integration with GitHub App and OAuth.
- Event-driven pull request processing.
- Static security analysis using Semgrep.
- LLM-based contextual code review using Gemini.
- Multi-source finding processing.
- PostgreSQL-backed scan and job persistence.
- Multi-user repository ownership isolation.
- Automated GitHub PR security comments.
- A deployed web dashboard.
- Automated tests.

### Validation evidence

| Item | Result |
|---|---|
| Automated tests | 53 passed |
| Real vulnerable PR | Successfully processed |
| Findings displayed | 6 |
| High-severity findings | 3 |
| Medium-severity findings | 3 |
| Gemini API invocation | Successful |
| GitHub security comment | Published |
| Production deployment | Live |

---

# 28. Known Limitations and Future Improvements

The project is an MVP, not a replacement for enterprise-grade application security platforms.

The following improvements were not part of the completed scope.

## 28.1 More comprehensive security evaluation

Build a labelled vulnerability dataset and measure:

- Precision.
- Recall.
- False-positive rate.
- Detection coverage.
- Severity classification quality.

## 28.2 Better job reliability

A more mature deployment could use a dedicated worker process and stronger distributed job-queue infrastructure.

## 28.3 Improved LLM reliability

Potential improvements include:

- Explicit API timeouts.
- Better retry policies.
- Structured output validation.
- More robust prompt evaluation.
- Token and cost optimization.

## 28.4 More advanced finding deduplication

Finding similarity could incorporate vulnerability categories, source locations, normalized descriptions and code context.

## 28.5 Installation lifecycle

The remaining repository visibility edge case should be investigated and corrected.

## 28.6 Inline review comments

The application could eventually support inline comments attached to exact changed lines.

This would require reliable mapping between findings and GitHub diff positions.

These are future improvements, not claims about the current implementation.

---

# 29. How to Explain SecurePR in an Interview

## 30-second explanation

"SecurePR is an AI-powered GitHub pull request security reviewer. Whenever a developer opens or updates a PR, GitHub sends a webhook to my FastAPI application. The application retrieves changed files and runs Semgrep for rule-based static security analysis. It also uses Gemini for contextual code review. I then normalize and deduplicate findings, store the results in PostgreSQL and publish a consolidated security report directly on the GitHub PR. I also built a dashboard for repository management and scan inspection, with multi-user repository isolation."

## Two-minute explanation

"I identified a problem in the traditional development workflow: security reviews can be time-consuming, and static analysis tools alone may not provide sufficient contextual feedback.

I designed SecurePR to combine deterministic static analysis with LLM-based code review.

The application uses GitHub App integration and OAuth. Users authenticate through GitHub and install the GitHub App on selected repositories.

When a pull request is created or updated, GitHub sends a signed webhook to the FastAPI backend. The backend validates the signature and records the event. It then creates a background review job in PostgreSQL.

A worker retrieves the changed files and prepares the source code for analysis. The application runs Semgrep using a security-audit ruleset and also sends prepared code to Gemini for additional contextual analysis.

The outputs are converted into a common finding format, validated and deduplicated. Results are saved in PostgreSQL and published as a consolidated GitHub PR conversation comment.

I also implemented a dashboard using HTML, CSS and JavaScript, multi-user repository isolation and repository lifecycle handling.

Finally, I deployed the application on Render and validated the complete workflow using a deliberately vulnerable pull request. The test produced six findings, and the report was successfully published on GitHub. The automated test suite passed 53 tests."

---

# 30. Final Interview Preparation Checklist

Before attending an interview, make sure you can explain the following without reading this document.

### Problem and architecture
- What problem does SecurePR solve?
- Why is security review important in pull requests?
- Explain the complete system architecture.
- Why use event-driven processing?

### GitHub integration
- What is a GitHub App?
- How is it different from OAuth?
- How does a GitHub webhook work?
- How do you validate webhook signatures?
- What is webhook idempotency?

### Backend engineering
- Why FastAPI?
- Why PostgreSQL?
- Why SQLAlchemy?
- Why use a background worker?
- How do you handle retries?
- What happens when a worker stops?

### AI and security
- What is SAST?
- How does Semgrep work?
- Why combine Semgrep and Gemini?
- How do you handle LLM failures?
- Why normalize findings?
- How does deduplication work?
- How do you reduce false positives?

### Security and deployment
- How do you isolate different users?
- How do you protect API credentials?
- Why do you avoid executing repository code?
- How did you deploy the application?
- What are the known limitations?

### Testing
- What do the 53 tests validate?
- What did your real vulnerable PR test prove?
- Why is one successful PR not enough to establish detection accuracy?

---

# Conclusion

SecurePR was built to automate part of the pull request security-review process by combining static analysis and contextual LLM-based review.

The project demonstrates the integration of AI capabilities into a practical software-engineering workflow.

Its strongest engineering aspects are:

1. Event-driven GitHub integration.
2. Separation of webhook reception and background analysis.
3. Combination of deterministic and LLM-based security analysis.
4. Multi-user repository isolation.
5. Persistent scan and job management.
6. Automated reporting inside GitHub.
7. Production deployment and end-to-end validation.

The most important lesson from this project is that integrating an LLM into an application is not sufficient by itself. A useful AI engineering system also requires input preparation, validation, error handling, persistence, security controls, evaluation and a reliable user workflow.
