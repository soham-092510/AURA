"""Complete 32-domain problem taxonomy and 17 universal root-cause categories.

Every domain records its HONEST capability maturity level (0 = ontology only,
1 = detect known patterns, 2 = diagnose common causes, 3 = recommend evidence-based
solutions, 4 = execute approved safe fixes, 5 = verify fixes & recover).
"""

from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, Field


class RootCauseCategory(str, Enum):
    HARDWARE_FAILURE = "HARDWARE_FAILURE"
    SOFTWARE_DEFECT = "SOFTWARE_DEFECT"
    CONFIGURATION_ERROR = "CONFIGURATION_ERROR"
    COMPATIBILITY_ISSUE = "COMPATIBILITY_ISSUE"
    RESOURCE_LIMITATION = "RESOURCE_LIMITATION"
    ENVIRONMENTAL_FACTOR = "ENVIRONMENTAL_FACTOR"
    HUMAN_ERROR = "HUMAN_ERROR"
    SECURITY_ATTACK = "SECURITY_ATTACK"
    DATA_CORRUPTION = "DATA_CORRUPTION"
    COMMUNICATION_FAILURE = "COMMUNICATION_FAILURE"
    DEPENDENCY_FAILURE = "DEPENDENCY_FAILURE"
    DESIGN_LIMITATION = "DESIGN_LIMITATION"
    OPERATIONAL_ISSUE = "OPERATIONAL_ISSUE"
    COMPONENT_DEGRADATION = "COMPONENT_DEGRADATION"
    CAPACITY_PROBLEM = "CAPACITY_PROBLEM"
    EXTERNAL_SERVICE_FAILURE = "EXTERNAL_SERVICE_FAILURE"
    UNKNOWN_OR_EMERGING = "UNKNOWN_OR_EMERGING"


ROOT_CAUSE_DESCRIPTIONS: dict[RootCauseCategory, str] = {
    RootCauseCategory.HARDWARE_FAILURE: "A physical component is damaged or unresponsive.",
    RootCauseCategory.SOFTWARE_DEFECT: "Code contains a bug, crash, or logic error.",
    RootCauseCategory.CONFIGURATION_ERROR: "Settings, registry entries, or policies are misconfigured.",
    RootCauseCategory.COMPATIBILITY_ISSUE: "Two components, drivers, or versions conflict.",
    RootCauseCategory.RESOURCE_LIMITATION: "Available RAM, VRAM, disk, or CPU is insufficient.",
    RootCauseCategory.ENVIRONMENTAL_FACTOR: "External conditions such as ambient heat affect operation.",
    RootCauseCategory.HUMAN_ERROR: "Accidental user change, deletion, or misoperation.",
    RootCauseCategory.SECURITY_ATTACK: "Malicious activity such as prompt injection or unauthorized access.",
    RootCauseCategory.DATA_CORRUPTION: "Missing, invalid, poisoned, or corrupted data.",
    RootCauseCategory.COMMUNICATION_FAILURE: "Components cannot communicate (DNS, API, bus, timeout).",
    RootCauseCategory.DEPENDENCY_FAILURE: "A required service, package, or upstream system is unavailable.",
    RootCauseCategory.DESIGN_LIMITATION: "Architectural weakness or missing safety control.",
    RootCauseCategory.OPERATIONAL_ISSUE: "Maintenance gap such as blocked vents or stale updates.",
    RootCauseCategory.COMPONENT_DEGRADATION: "Progressive wear over time (battery, SSD, bearings).",
    RootCauseCategory.CAPACITY_PROBLEM: "Demand exceeds provisioned system capacity.",
    RootCauseCategory.EXTERNAL_SERVICE_FAILURE: "Third-party service or cloud provider outage.",
    RootCauseCategory.UNKNOWN_OR_EMERGING: "Available evidence is insufficient to establish cause.",
}


class DomainDefinition(BaseModel):
    domain_id: str
    name: str
    engine: str
    priority: str  # P0, P1, P2, P3
    capability_level: int = Field(..., ge=0, le=8)
    status_label: str  # Active | Partial | Planned
    summary: str
    example_problems: list[str]
    keywords: list[str]


PROBLEM_DOMAINS: list[DomainDefinition] = [
    DomainDefinition(
        domain_id="DOM-01",
        name="Computer & Laptop Troubleshooting",
        engine="Device Intelligence",
        priority="P0",
        capability_level=3,
        status_label="Active",
        summary="Read-only Windows device discovery, camera stack (PnP/drivers/services/privacy/logs), battery, and storage inspection.",
        example_problems=["Camera not working", "Settings camera crash", "Missing driver", "USB device error"],
        keywords=["camera", "webcam", "laptop", "victus", "driver", "bluetooth", "wifi", "usb", "keyboard", "touchpad", "microphone", "speaker", "audio", "display", "device manager"],
    ),
    DomainDefinition(
        domain_id="DOM-02",
        name="Operating Systems",
        engine="Device Intelligence",
        priority="P0",
        capability_level=2,
        status_label="Active",
        summary="Windows OS build, services, Event Log crashes, and privacy permission inspection.",
        example_problems=["Service stopped", "Application crash", "Windows update failure", "Event log errors"],
        keywords=["windows", "os", "service", "event log", "crash", "bsod", "boot", "startup", "update", "settings", "permission", "registry"],
    ),
    DomainDefinition(
        domain_id="DOM-03",
        name="Hardware & Electronics",
        engine="Hardware Intelligence",
        priority="P0",
        capability_level=2,
        status_label="Partial",
        summary="Read-only hardware inventory (CPU, GPU, RAM, storage, battery) and physical disk health status.",
        example_problems=["Battery wear", "Disk health warning", "GPU detection", "Missing RAM"],
        keywords=["hardware", "cpu", "gpu", "ram", "ssd", "hdd", "motherboard", "battery", "charger", "fan", "sensor"],
    ),
    DomainDefinition(
        domain_id="DOM-04",
        name="Performance & Resource Efficiency",
        engine="Performance Intelligence",
        priority="P0",
        capability_level=3,
        status_label="Active",
        summary="Live CPU, RAM, disk, GPU utilization, and top resource-consuming process diagnostics.",
        example_problems=["Laptop slow", "High RAM usage", "CPU saturation", "VRAM exhaustion"],
        keywords=["slow", "lag", "freeze", "performance", "high cpu", "high ram", "memory", "bottleneck", "throughput", "latency", "disk usage"],
    ),
    DomainDefinition(
        domain_id="DOM-05",
        name="Thermal Management",
        engine="Thermal Intelligence",
        priority="P0",
        capability_level=2,
        status_label="Active",
        summary="Live GPU temperature/power telemetry via nvidia-smi and thermal pressure indicators.",
        example_problems=["Overheating", "Thermal throttling", "Hot under light load"],
        keywords=["hot", "heat", "overheat", "overheating", "temperature", "thermal", "throttle", "throttling", "cooling"],
    ),
    DomainDefinition(
        domain_id="DOM-06",
        name="Energy Consumption & Carbon",
        engine="Energy Intelligence",
        priority="P1",
        capability_level=2,
        status_label="Active",
        summary="Energy (kWh = kW × h), efficiency ratio, and clearly-labelled estimated carbon emissions.",
        example_problems=["High power draw", "Battery drain", "Excessive carbon estimate"],
        keywords=["energy", "power", "watt", "carbon", "co2", "emission", "efficiency", "battery drain"],
    ),
    DomainDefinition(
        domain_id="DOM-07",
        name="Predictive Maintenance & Lifespan",
        engine="Predictive Maintenance",
        priority="P1",
        capability_level=2,
        status_label="Partial",
        summary="Battery capacity wear checks and statistical time-series drift detection (no invented failure dates).",
        example_problems=["Battery degradation", "Increasing temperature drift", "Sensor wear"],
        keywords=["lifespan", "degradation", "predictive", "maintenance", "wear", "remaining life", "aging"],
    ),
    DomainDefinition(
        domain_id="DOM-08",
        name="Software Development",
        engine="Software Intelligence",
        priority="P1",
        capability_level=3,
        status_label="Active",
        summary="Python AST syntax verification, static anti-pattern scanning, and traceback root-cause parsing.",
        example_problems=["SyntaxError", "Traceback exception", "Mutable default arg", "Hardcoded secret"],
        keywords=["code", "python", "syntax", "bug", "exception", "traceback", "compile", "function", "import", "javascript", "typescript", "dependency"],
    ),
    DomainDefinition(
        domain_id="DOM-09",
        name="Application Failures",
        engine="Software Intelligence",
        priority="P1",
        capability_level=2,
        status_label="Partial",
        summary="Application Event Log error inspection and Python traceback diagnosis.",
        example_problems=["App won't open", "Settings closes immediately", "Unhandled exception"],
        keywords=["app crash", "application", "not opening", "closes", "exits", "error message"],
    ),
    DomainDefinition(
        domain_id="DOM-10",
        name="AI & LLM Reliability",
        engine="AI Intelligence",
        priority="P1",
        capability_level=4,
        status_label="Active",
        summary="Atomic claim extraction, classification, safe deterministic math/syntax verification, document/context grounding, and honest abstention.",
        example_problems=["Hallucination", "Fabricated citation", "Math error", "Context conflict"],
        keywords=["hallucination", "hallucinate", "llm", "gpt", "claude", "gemini", "claim", "fact check", "verify", "ai wrong", "contradicts", "pdf"],
    ),
    DomainDefinition(
        domain_id="DOM-11",
        name="Machine Learning & Deep Learning",
        engine="AI Intelligence",
        priority="P2",
        capability_level=0,
        status_label="Planned",
        summary="Taxonomy for training, overfitting, leakage, calibration, and drift diagnostics.",
        example_problems=["Data leakage", "Overfitting", "Class imbalance", "Model drift"],
        keywords=["machine learning", "training", "overfitting", "underfitting", "gradient", "loss", "dataset", "drift"],
    ),
    DomainDefinition(
        domain_id="DOM-12",
        name="Agentic AI Systems",
        engine="Agent Intelligence",
        priority="P1",
        capability_level=3,
        status_label="Active",
        summary="Execution-trace auditing for infinite loops, retry storms, tool failures, false completion, and unapproved high-risk actions.",
        example_problems=["Infinite tool loop", "False completion claim", "Unapproved risky tool call"],
        keywords=["agent", "tool call", "loop", "retry", "orchestration", "mcp", "autonomous", "langgraph", "trace"],
    ),
    DomainDefinition(
        domain_id="DOM-13",
        name="AI Security & Model Auditing",
        engine="AI Security Intelligence",
        priority="P1",
        capability_level=2,
        status_label="Partial",
        summary="Heuristic prompt-injection and retrieval-poisoning scanner with explicit coverage disclaimer.",
        example_problems=["Prompt injection", "Retrieval poisoning", "System prompt leak attempt"],
        keywords=["prompt injection", "jailbreak", "backdoor", "poisoning", "adversarial", "ai security"],
    ),
    DomainDefinition(
        domain_id="DOM-14",
        name="Cybersecurity",
        engine="Cybersecurity Intelligence",
        priority="P2",
        capability_level=1,
        status_label="Partial",
        summary="Static secret/dangerous-call scanning and credential redaction for logs and reports.",
        example_problems=["Exposed API key", "eval()/exec() usage", "Unsafe file upload"],
        keywords=["security", "vulnerability", "secret", "api key", "password", "malware", "xss", "sqli", "attack", "firewall"],
    ),
    DomainDefinition(
        domain_id="DOM-15",
        name="Computer Networking",
        engine="Network Intelligence",
        priority="P2",
        capability_level=3,
        status_label="Active",
        summary="Read-only adapter inventory, gateway/DNS config, live DNS resolution, and TCP latency probes.",
        example_problems=["DNS failure", "No internet", "High latency", "Adapter disconnected"],
        keywords=["network", "internet", "dns", "ip", "dhcp", "router", "ping", "packet loss", "vpn", "tls", "connectivity", "wifi disconnect"],
    ),
    DomainDefinition(domain_id="DOM-16", name="Servers & Data Centres", engine="Server Intelligence", priority="P2", capability_level=0, status_label="Planned", summary="Long-term target: server availability, rack thermals, and capacity planning.", example_problems=["Server downtime", "Cooling hotspot"], keywords=["server", "rack", "data centre", "datacenter", "uptime"]),
    DomainDefinition(domain_id="DOM-17", name="Cloud & Distributed Systems", engine="Cloud Intelligence", priority="P2", capability_level=0, status_label="Planned", summary="Long-term target: Kubernetes, cloud drift, autoscaling, and replication lag.", example_problems=["Pod crash", "Replication lag"], keywords=["cloud", "kubernetes", "k8s", "docker", "aws", "azure", "gcp", "microservice"]),
    DomainDefinition(domain_id="DOM-18", name="Databases & Data Engineering", engine="Database Intelligence", priority="P2", capability_level=0, status_label="Planned", summary="Long-term target: slow queries, deadlocks, ETL duplicates, and schema migrations.", example_problems=["SQL deadlock", "Pipeline duplicate"], keywords=["database", "sql", "postgres", "sqlite", "etl", "pipeline", "deadlock", "query"]),
    DomainDefinition(domain_id="DOM-19", name="Robotics & Autonomous Systems", engine="Robotics Intelligence", priority="P3", capability_level=0, status_label="Planned", summary="Long-term target: perception, navigation, actuator, and safety-control diagnostics.", example_problems=["Sensor drift", "Path planning fault"], keywords=["robot", "robotics", "actuator", "lidar", "slam"]),
    DomainDefinition(
        domain_id="DOM-20",
        name="Industrial & Manufacturing Systems",
        engine="MACHINA Intelligence",
        priority="P3",
        capability_level=2,
        status_label="Partial",
        summary="Statistical anomaly & drift analysis on user-supplied CSV/JSON sensor telemetry (no live PLC/hardware control).",
        example_problems=["Motor vibration spike", "Bearing temp drift", "Pump pressure drop"],
        keywords=["motor", "pump", "compressor", "cnc", "vibration", "bearing", "industrial", "machine", "machina", "telemetry", "sensor anomaly"],
    ),
    DomainDefinition(domain_id="DOM-21", name="Energy & Power Systems", engine="Energy Systems Intelligence", priority="P3", capability_level=0, status_label="Planned", summary="Long-term target: solar, wind, inverters, and grid stability diagnostics.", example_problems=["Inverter fault", "Solar yield drop"], keywords=["solar", "wind turbine", "inverter", "grid", "transformer"]),
    DomainDefinition(domain_id="DOM-22", name="Healthcare Technology Diagnostics", engine="Healthcare Technology Intelligence", priority="P3", capability_level=0, status_label="Planned", summary="Long-term target: medical device technical diagnostics only (never autonomous clinical decisions).", example_problems=["Device alert", "Imaging calibration"], keywords=["medical", "healthcare", "imaging", "hospital"]),
    DomainDefinition(domain_id="DOM-23", name="Agriculture & Environmental Tech", engine="Environmental Intelligence", priority="P3", capability_level=0, status_label="Planned", summary="Long-term target: irrigation, soil sensor drift, and climate forecast evaluation.", example_problems=["Irrigation leak", "Soil sensor drift"], keywords=["agriculture", "crop", "irrigation", "soil", "climate", "flood"]),
    DomainDefinition(domain_id="DOM-24", name="Scientific Computing", engine="Scientific Computing Intelligence", priority="P3", capability_level=0, status_label="Planned", summary="Long-term target: numerical instability, simulation convergence, and reproducibility.", example_problems=["Non-convergence", "Precision loss"], keywords=["simulation", "scientific", "numerical", "cuda", "reproducibility"]),
    DomainDefinition(domain_id="DOM-25", name="HCI & Accessibility", engine="Device Intelligence", priority="P3", capability_level=0, status_label="Planned", summary="Long-term target: contrast, keyboard navigation, and assistive tech compatibility.", example_problems=["Contrast failure", "Missing ARIA"], keywords=["accessibility", "aria", "screen reader", "contrast"]),
    DomainDefinition(domain_id="DOM-26", name="Digital Communication & Collab", engine="Communication Intelligence", priority="P3", capability_level=0, status_label="Planned", summary="Long-term target: VoIP jitter, video conferencing, email delivery, and sync.", example_problems=["Call drops", "Email bounce"], keywords=["email", "voip", "zoom", "teams", "sync conflict"]),
    DomainDefinition(domain_id="DOM-27", name="Software Supply Chain & Dev Infra", engine="Software Intelligence", priority="P2", capability_level=0, status_label="Planned", summary="Long-term target: CI/CD failures, dependency CVEs, and artifact integrity.", example_problems=["CI failure", "Dependency conflict"], keywords=["ci/cd", "github actions", "supply chain", "package", "build pipeline"]),
    DomainDefinition(domain_id="DOM-28", name="Telecommunications", engine="Communication Intelligence", priority="P3", capability_level=0, status_label="Planned", summary="Long-term target: cellular, fibre attenuation, and satellite diagnostics.", example_problems=["Signal drop", "Fibre attenuation"], keywords=["telecom", "5g", "4g", "fibre", "satellite", "cellular"]),
    DomainDefinition(domain_id="DOM-29", name="Transportation & Automotive", engine="Transportation Intelligence", priority="P3", capability_level=0, status_label="Planned", summary="Long-term target: EV battery, ECU telemetry, and charging diagnostics.", example_problems=["EV charging fault", "ECU code"], keywords=["vehicle", "automotive", "ev", "ecu", "braking"]),
    DomainDefinition(domain_id="DOM-30", name="Smart Buildings & Infrastructure", engine="Infrastructure Intelligence", priority="P3", capability_level=0, status_label="Planned", summary="Long-term target: HVAC efficiency, elevators, water pressure, and structural sensors.", example_problems=["HVAC inefficiency", "Leak alert"], keywords=["hvac", "elevator", "smart building", "meter"]),
    DomainDefinition(domain_id="DOM-31", name="FinTech & Business Systems", engine="Business Systems Intelligence", priority="P3", capability_level=0, status_label="Planned", summary="Long-term target: payment timeouts, reporting drift, and ERP/CRM sync (human-controlled).", example_problems=["Payment timeout", "ERP mismatch"], keywords=["payment", "fintech", "banking", "erp", "crm", "fraud"]),
    DomainDefinition(domain_id="DOM-32", name="Emerging & Future Technologies", engine="Emerging Technology Intelligence", priority="P3", capability_level=0, status_label="Planned", summary="Long-term research target: physical AI, digital twins, federated AI, and quantum noise.", example_problems=["Digital twin drift", "Federated client drift"], keywords=["quantum", "digital twin", "federated", "ar/vr", "physical ai"]),
]


class ProblemClassificationResult(BaseModel):
    complaint: str
    primary_domain: DomainDefinition
    secondary_domains: list[DomainDefinition] = Field(default_factory=list)
    recommended_workflow: str | None = None
    matched_keywords: list[str] = Field(default_factory=list)
    is_supported_now: bool


def classify_problem(complaint: str) -> ProblemClassificationResult:
    """Classify a natural-language complaint against the 32-domain taxonomy."""
    text = complaint.lower()
    scored: list[tuple[int, list[str], DomainDefinition]] = []
    for dom in PROBLEM_DOMAINS:
        hits = [kw for kw in dom.keywords if re.search(r"\b" + re.escape(kw) + r"\b", text)]
        if hits:
            # Prefer exact phrase/longer matches and higher capability level on ties
            score = sum(2 if " " in h else 1 for h in hits) * 10 + dom.capability_level
            scored.append((score, hits, dom))

    scored.sort(key=lambda x: x[0], reverse=True)
    if not scored:
        fallback = next(d for d in PROBLEM_DOMAINS if d.domain_id == "DOM-02")
        return ProblemClassificationResult(
            complaint=complaint,
            primary_domain=fallback,
            recommended_workflow="system",
            matched_keywords=[],
            is_supported_now=False,
        )

    _, top_hits, primary = scored[0]
    secondary = [item[2] for item in scored[1:3]]

    workflow_map = {
        "DOM-01": "camera" if any(k in text for k in ("camera", "webcam")) else "system",
        "DOM-02": "system",
        "DOM-03": "system",
        "DOM-04": "performance",
        "DOM-05": "performance",
        "DOM-06": "performance",
        "DOM-07": "performance",
        "DOM-08": "software",
        "DOM-09": "software",
        "DOM-10": "verify",
        "DOM-12": "agent_trace",
        "DOM-13": "security_injection",
        "DOM-14": "software",
        "DOM-15": "network",
        "DOM-20": "machina_telemetry",
    }
    wf = workflow_map.get(primary.domain_id)
    return ProblemClassificationResult(
        complaint=complaint,
        primary_domain=primary,
        secondary_domains=secondary,
        recommended_workflow=wf,
        matched_keywords=top_hits,
        is_supported_now=primary.capability_level >= 1,
    )
