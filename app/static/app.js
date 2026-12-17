
const API = {
    me: "/auth/me",
    dashboard: "/api/dashboard",
    repositories: "/api/repositories",
    logout: "/auth/logout",
};

const elements = {
    loading: document.getElementById("loading-state"),
    error: document.getElementById("error-state"),
    errorMessage: document.getElementById("error-message"),
    content: document.getElementById("dashboard-content"),
    retry: document.getElementById("retry-btn"),
    logout: document.getElementById("logout-btn"),
};

let repositories = [];

async function apiRequest(url, options = {}) {
    const response = await fetch(url, {
        credentials: "same-origin",
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...options.headers,
        },
    });

    if (response.status === 401) {
        window.location.href = "/auth/login";
        throw new Error("Authentication required.");
    }

    if (!response.ok) {
        throw new Error(`Request failed (${response.status}).`);
    }

    return response.json();
}

function showLoading() {
    elements.loading.hidden = false;
    elements.error.hidden = true;
    elements.content.hidden = true;
}

function showError(message) {
    elements.loading.hidden = true;
    elements.content.hidden = true;
    elements.error.hidden = false;
    elements.errorMessage.textContent = message;
}

function showContent() {
    elements.loading.hidden = true;
    elements.error.hidden = true;
    elements.content.hidden = false;
}

function createElement(tag, className, text) {
    const element = document.createElement(tag);

    if (className) {
        element.className = className;
    }

    if (text !== undefined) {
        element.textContent = text;
    }

    return element;
}

function formatDate(value) {
    if (!value) return "—";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) return "—";

    return date.toLocaleString();
}

function safeStatus(status) {
    const allowed = ["completed", "failed", "pending", "running"];

    return allowed.includes(String(status).toLowerCase())
        ? String(status).toLowerCase()
        : "unknown";
}

// Load GitHub profile.
async function loadUser() {
    const data = await apiRequest(API.me);
    const user = data.user;

    document.getElementById("user-name").textContent =
        user.name || user.username || "GitHub User";

    document.getElementById("user-login").textContent =
        user.username ? `@${user.username}` : "";

    const avatar = document.getElementById("user-avatar");

    if (user.avatar_url) {
        avatar.src = user.avatar_url;
        avatar.hidden = false;
    }
}

// Load dashboard statistics.
async function loadDashboard() {
    const data = await apiRequest(API.dashboard);

    document.getElementById("repo-count").textContent =
        data.repositories;

    document.getElementById("scan-count").textContent =
        data.scans;

    document.getElementById("finding-count").textContent =
        data.findings.total;

    document.getElementById("critical-count").textContent =
        data.findings.by_severity.CRITICAL || 0;

    renderSeverity(data.findings.by_severity);
}

// Render severity breakdown.
function renderSeverity(severities) {
    const container = document.getElementById("severity-breakdown");
    container.replaceChildren();

    const categories = [
        ["CRITICAL", "critical"],
        ["HIGH", "high"],
        ["MEDIUM", "medium"],
        ["LOW", "low"],
    ];

    categories.forEach(([label, className]) => {
        const card = createElement("div", `severity-item ${className}`);

        card.appendChild(createElement("span", "", label));
        card.appendChild(
            createElement("strong", "", severities[label] || 0)
        );

        container.appendChild(card);
    });
}

// Load repositories.
async function loadRepositories() {
    const data = await apiRequest(API.repositories);

    repositories = data.repositories;
    renderRepositories();
}

// Render repository table.
function renderRepositories() {
    const tbody = document.getElementById("repositories-table");
    tbody.replaceChildren();

    if (repositories.length === 0) {
        const row = createElement("tr");
        const cell = createElement(
            "td",
            "",
            "No repositories connected yet. Install the GitHub App and select the repositories you want SecurePR to monitor."
        );
        cell.colSpan = 5;
        row.appendChild(cell);
        tbody.appendChild(row);
        return;
    }

    repositories.forEach((repository) => {
        const row = createElement("tr");

        const nameCell = createElement(
            "td",
            "repository-name",
            repository.full_name
        );

        const visibilityCell = createElement("td");
        visibilityCell.appendChild(
            createElement(
                "span",
                "visibility-badge",
                repository.is_private ? "Private" : "Public"
            )
        );

        const scanCell = createElement(
            "td",
            "",
            repository.scan_count
        );

        const latestCell = createElement("td");

        if (repository.latest_scan) {
            const status = safeStatus(repository.latest_scan.status);

            latestCell.appendChild(
                createElement(
                    "span",
                    `scan-badge ${status}`,
                    repository.latest_scan.status
                )
            );
        } else {
            latestCell.textContent = "Not scanned";
        }

        const actionCell = createElement("td");
        const button = createElement("button", "action-button", "View scans");

        button.type = "button";
        button.dataset.repositoryId = repository.id;

        actionCell.appendChild(button);

        row.append(
            nameCell,
            visibilityCell,
            scanCell,
            latestCell,
            actionCell
        );

        tbody.appendChild(row);
    });
}

// Load scan history for a repository.
async function loadScans(repositoryId) {
    const container = document.getElementById("scan-history");

    container.replaceChildren(
        createElement("p", "empty-message", "Loading scan history...")
    );

    document.getElementById("scans").scrollIntoView({
        behavior: "smooth",
    });

    try {
        const data = await apiRequest(
            `/api/repositories/${repositoryId}/scans`
        );

        container.replaceChildren();

        if (data.scans.length === 0) {
            container.appendChild(
                createElement("p", "empty-message", "No scans found.")
            );
            return;
        }

        data.scans.forEach((scan) => {
            const item = createElement("div", "scan-item");
            const details = createElement("div");

            details.appendChild(
                createElement("strong", "", `Pull Request #${scan.pr_number}`)
            );

            details.appendChild(
                createElement(
                    "p",
                    "",
                    `Commit: ${scan.commit_sha.slice(0, 8)} · ${formatDate(scan.started_at)}`
                )
            );

            const right = createElement("div", "scan-item-right");
            const status = safeStatus(scan.status);

            right.appendChild(
                createElement("span", `scan-badge ${status}`, scan.status)
            );

            right.appendChild(
                createElement(
                    "span",
                    "",
                    `${scan.finding_count} findings`
                )
            );

            const button = createElement(
                "button",
                "action-button",
                "View findings"
            );

            button.type = "button";
            button.dataset.scanId = scan.id;

            right.appendChild(button);

            item.append(details, right);
            container.appendChild(item);
        });

    } catch (error) {
        container.replaceChildren(
            createElement("p", "empty-message", error.message)
        );
    }
}

// Load findings for a scan.
async function loadFindings(scanId) {
    const section = document.getElementById("findings");
    const container = document.getElementById("findings-list");

    section.hidden = false;

    container.replaceChildren(
        createElement("p", "empty-message", "Loading findings...")
    );

    section.scrollIntoView({ behavior: "smooth" });

    try {
        const data = await apiRequest(
            `/api/scans/${scanId}/findings`
        );

        container.replaceChildren();

        document.getElementById("findings-subtitle").textContent =
            `Detailed findings from scan #${scanId}.`;

        if (data.findings.length === 0) {
            container.appendChild(
                createElement("p", "empty-message", "No security findings.")
            );
            return;
        }

        data.findings.forEach((finding) => {
            const card = createElement("article", "finding-card");
            const header = createElement("div", "finding-header");

            const severity = String(finding.severity).toUpperCase();
            const allowedSeverities = [
                "CRITICAL", "HIGH", "MEDIUM", "LOW"
            ];

            const severityClass = allowedSeverities.includes(severity)
                ? severity
                : "UNKNOWN";

            header.appendChild(
                createElement(
                    "span",
                    `severity-tag ${severityClass}`,
                    severity
                )
            );

            header.appendChild(
                createElement("h3", "", finding.title)
            );

            card.appendChild(header);

            card.appendChild(
                createElement("p", "", finding.description)
            );

            const location = [
                finding.file_path || "Unknown file",
                finding.line_number ? `Line ${finding.line_number}` : null,
            ].filter(Boolean).join(" · ");

            card.appendChild(
                createElement("div", "finding-meta", location)
            );

            card.appendChild(
                createElement(
                    "div",
                    "finding-meta",
                    `Source: ${finding.source} · Rule: ${finding.rule_id || "N/A"}`
                )
            );

            container.appendChild(card);
        });

    } catch (error) {
        container.replaceChildren(
            createElement("p", "empty-message", error.message)
        );
    }
}

// Handle repository and scan buttons.
document.addEventListener("click", (event) => {
    const repositoryButton = event.target.closest("[data-repository-id]");

    if (repositoryButton) {
        loadScans(repositoryButton.dataset.repositoryId);
        return;
    }

    const scanButton = event.target.closest("[data-scan-id]");

    if (scanButton) {
        loadFindings(scanButton.dataset.scanId);
    }
});

// Load all dashboard data.
async function initializeDashboard() {
    showLoading();

    try {
        await loadUser();

        await Promise.all([
            loadDashboard(),
            loadRepositories(),
        ]);

        showContent();

    } catch (error) {
        if (error.message !== "Authentication required.") {
            showError(error.message);
        }
    }
}

// Logout.

// Logout.
elements.logout.addEventListener("click", async () => {
    elements.logout.disabled = true;

    try {
        const response = await fetch(API.logout, {
            method: "POST",
            credentials: "same-origin",
            cache: "no-store",
        });

        if (!response.ok) {
            throw new Error("Logout failed");
        }

        window.location.replace("/logged-out");

    } catch (error) {
        elements.logout.disabled = false;
        showError("Unable to sign out. Please try again.");
    }
});


// Retry loading.
elements.retry.addEventListener("click", initializeDashboard);

// Start.
initializeDashboard();
