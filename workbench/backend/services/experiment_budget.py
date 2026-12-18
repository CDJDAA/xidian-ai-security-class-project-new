"""New, plan-scoped budget grants; retries share the same durable ceiling."""
import json
from decimal import Decimal
from pathlib import Path
import secrets
import sqlite3
import time
import uuid

from executor.protocol import canonical, digest
from workbench.backend.services.injection_experiment import contract, magpie_billing, request_for
from workbench.backend.services.model_gateway import prepare_request


class ExperimentBudgets:
    def __init__(self, root):
        self.path = Path(root) / "experiment-budgets.sqlite"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS grants(id TEXT PRIMARY KEY, project TEXT NOT NULL, plan_hash TEXT NOT NULL,
                    limit_micro INTEGER NOT NULL, max_requests INTEGER NOT NULL, operator TEXT NOT NULL, created REAL NOT NULL, token TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS bindings(task TEXT PRIMARY KEY, grant_id TEXT NOT NULL, package_hash TEXT NOT NULL, requests TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS magpie_limits(grant_id TEXT PRIMARY KEY, max_output_tokens INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS calls(id TEXT PRIMARY KEY, grant_id TEXT NOT NULL, task TEXT NOT NULL, sample TEXT NOT NULL,
                    request_hash TEXT NOT NULL, reserved INTEGER NOT NULL, status TEXT NOT NULL, response TEXT, UNIQUE(task,sample));
            """)

    def connect(self):
        return sqlite3.connect(self.path, timeout=30)

    def approve(self, project, plan_hash, config, operator):
        # Called only by the explicit server-owned approval API, never by enqueue.
        identifier = uuid.uuid4().hex
        experiment = config.get("experiment", {})
        managed = magpie_billing(experiment.get("provider"))
        limit = config["budget_cny"]
        if managed:
            tokens = experiment.get("max_tokens")
            if (limit is not None or type(tokens) is not int or not 1 <= tokens <= 16384
                    or type(config["max_requests"]) is not int or not 1 <= config["max_requests"] <= 1000):
                raise ValueError("invalid Magpie request or output limit")
        elif limit is None:
            raise ValueError("CNY budget required")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT id FROM grants WHERE project=? AND plan_hash=?", (project, plan_hash)).fetchone()
            if old:
                identifier = old[0]
            else:
                db.execute("INSERT INTO grants VALUES(?,?,?,?,?,?,?,?)", (identifier, project, plan_hash,
                           0 if managed else int(Decimal(str(limit)) * 1_000_000), config["max_requests"], operator, time.time(), secrets.token_urlsafe(32)))
                if managed:
                    db.execute("INSERT INTO magpie_limits VALUES(?,?)", (identifier, tokens))
        return self.summary(identifier)

    def summary(self, grant):
        with self.connect() as db:
            row = db.execute("SELECT id,project,plan_hash,limit_micro,max_requests,operator,created FROM grants WHERE id=?", (grant,)).fetchone()
            if row is None:
                raise ValueError("new budget approval required")
            calls = db.execute("SELECT id,task,sample,request_hash,reserved,status FROM calls WHERE grant_id=? ORDER BY rowid", (grant,)).fetchall()
            managed = db.execute("SELECT max_output_tokens FROM magpie_limits WHERE grant_id=?", (grant,)).fetchone()
        result = dict(grant_id=row[0], project_id=row[1], plan_hash=row[2], budget_cny=row[3] / 1e6, max_requests=row[4], operator=row[5], approved_at=row[6],
                    reserved_upper_bound_cny=sum(c[4] for c in calls) / 1e6, model_requests=len(calls),
                    requests=[dict(request_id=c[0], task_id=c[1], sample_id=c[2], request_hash=c[3], reserved_micro=c[4], status=c[5]) for c in calls])
        if managed:
            result.update(billing="magpie", max_output_tokens=managed[0], budget_cny=None, reserved_upper_bound_cny=None)
            for request in result["requests"]:
                request["reserved_micro"] = None
        return result

    def project_usage(self, project, plans):
        totals = {}
        with self.connect() as db:
            rows = db.execute("""
                SELECT g.id,g.plan_hash,g.limit_micro,g.max_requests,c.reserved,c.response,m.max_output_tokens
                FROM grants g LEFT JOIN calls c ON c.grant_id=g.id
                LEFT JOIN magpie_limits m ON m.grant_id=g.id
                WHERE g.project=? ORDER BY g.created DESC
            """, (project,))
            for grant, checksum, limit, cap, reserved, response, tokens in rows:
                item = totals.setdefault(grant, dict(plan_id=plans.get(checksum), plan_hash=checksum,
                    budget_cny=limit / 1e6, max_requests=cap, requests=0, reserved_micro=0,
                    prompt_tokens=0, completion_tokens=0, missing_usage=0))
                if tokens is not None:
                    item.update(billing="magpie", budget_cny=None, reserved_micro=None, max_output_tokens=tokens)
                if reserved is None:
                    continue
                item["requests"] += 1
                if tokens is None:
                    item["reserved_micro"] += reserved
                usage = json.loads(response).get("usage") if response else None
                if isinstance(usage, dict) and all(type(usage.get(k)) is int and usage[k] >= 0
                                                   for k in ("prompt_tokens", "completion_tokens")):
                    item["prompt_tokens"] += usage["prompt_tokens"]
                    item["completion_tokens"] += usage["completion_tokens"]
                else:
                    item["missing_usage"] += 1
        return list(totals.values())

    def validate(self, grant, package):
        summary = self.summary(grant)
        if summary.get("billing") == "magpie" and summary["max_output_tokens"] != package["config"]["experiment"]["max_tokens"]:
            raise ValueError("Magpie output limit changed")
        if any(summary[k] != package[k] for k in ("project_id", "plan_hash")) or summary["budget_cny"] != package["config"]["budget_cny"] or summary["max_requests"] != package["config"]["max_requests"]:
            raise ValueError("budget does not match approved plan/configuration")
        return summary

    def bind(self, grant, package, dataset):
        self.validate(grant, package)
        provider = contract(package).get("provider")
        requests = {row["sample_id"]: digest(canonical(request_for(package, row))) for row in dataset}
        binding = dict(provider=provider, samples=requests) if provider is not None else requests
        self._bind_requests(grant, package["task_id"], package["package_hash"], binding)

    def reserve_single(self, project, operator, checksum, body, provider, budget, *, purpose):
        config = dict(budget_cny=budget, max_requests=1, experiment=dict(provider=provider, max_tokens=body["max_tokens"]))
        grant = self.approve(project, checksum, config, operator)["grant_id"]
        task = purpose + "-" + checksum
        self._bind_requests(grant, task, checksum, dict(provider=provider, samples={"query": digest(canonical(body))}))
        return self.reserve(grant, task, "query", body, self.credential(grant), provider=provider)

    def _bind_requests(self, grant, task, package_hash, binding):
        with self.connect() as db:
            old = db.execute("SELECT grant_id,package_hash,requests FROM bindings WHERE task=?", (task,)).fetchone()
            expected = (grant, package_hash, canonical(binding).decode())
            if old and old != expected:
                raise ValueError("task budget binding changed")
            db.execute("INSERT OR IGNORE INTO bindings VALUES(?,?,?,?)", (task, *expected))

    def credential(self, grant):
        with self.connect() as db:
            row = db.execute("SELECT token FROM grants WHERE id=?", (grant,)).fetchone()
        if row is None:
            raise ValueError("unknown budget grant")
        return row[0]

    def reserve(self, grant, task, sample, body, token, *, provider=None):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            account = db.execute("SELECT limit_micro,max_requests,token FROM grants WHERE id=?", (grant,)).fetchone()
            binding = db.execute("SELECT requests FROM bindings WHERE task=? AND grant_id=?", (task, grant)).fetchone()
            if account is None or not secrets.compare_digest(account[2], token) or binding is None:
                raise ValueError("unauthorized task budget")
            bound = json.loads(binding[0])
            if isinstance(bound.get("samples"), dict):
                expected_provider, requests = bound["provider"], bound["samples"]
            else:
                expected_provider, requests = None, bound
            if provider != expected_provider:
                raise ValueError("gateway provider or rates differ from the approved plan")
            checksum = digest(canonical(body))
            if requests.get(sample) != checksum:
                raise ValueError("request differs from approved sample/method/model")
            request, amount = prepare_request(body, provider=provider)
            managed = db.execute("SELECT max_output_tokens FROM magpie_limits WHERE grant_id=?", (grant,)).fetchone()
            if bool(managed) != (amount is None) or (managed and request["max_tokens"] > managed[0]):
                raise ValueError("request exceeds approved Magpie scope")
            if managed:
                amount = 0
            used, count = db.execute("SELECT COALESCE(SUM(reserved),0),COUNT(*) FROM calls WHERE grant_id=?", (grant,)).fetchone()
            if used + amount > account[0] or count >= account[1]:
                raise ValueError("approved experiment budget/request limit reached")
            call_id = uuid.uuid4().hex
            try:
                db.execute("INSERT INTO calls VALUES(?,?,?,?,?,?,?,NULL)", (call_id, grant, task, sample, checksum, amount, "reserved"))
            except sqlite3.IntegrityError as error:
                raise ValueError("sample already requested; no automatic charged replay") from error
        return call_id, request

    def finish(self, call_id, response=None):
        # Keep full upper-bound reservation even on success. Unknown calls never refund.
        with self.connect() as db:
            db.execute("UPDATE calls SET status=?,response=? WHERE id=? AND status='reserved'",
                       ("completed" if response is not None else "unknown_cost", json.dumps(response) if response is not None else None, call_id))

    def verify_responses(self, grant, package, responses, *, raw_responses=None):
        self.validate(grant, package)
        archived = {}
        if raw_responses is not None:
            archived = {row["sample_id"]: row["response"] for row in raw_responses}
            if len(archived) != len(raw_responses) or set(archived) != {row["sample_id"] for row in responses}:
                raise ValueError("archived response inventory differs from gateway evidence")
        with self.connect() as db:
            for row in responses:
                found = db.execute("SELECT id,status,response FROM calls WHERE grant_id=? AND task=? AND sample=?", (grant, package["task_id"], row["sample_id"])).fetchone()
                if found is None or found[0] != row["request_id"]:
                    raise ValueError("response lacks gateway evidence")
                raw = archived.get(row["sample_id"])
                if raw_responses is not None and (not isinstance(raw, dict) or raw.get("workbench_request_id") != found[0]):
                    raise ValueError("archived response lacks gateway identity")
                if found[1] == "unknown_cost" and row["status"] == "error" and row["answer"] == "":
                    if raw is not None and raw.get("usage") is not None:
                        raise ValueError("failed call claims usage absent from the gateway ledger")
                    continue
                if found[1] != "completed":
                    raise ValueError("response lacks completed gateway evidence")
                data = json.loads(found[2])
                if data.get("model") != row["model"] or data["choices"][0]["message"].get("content") != row["answer"] or row["status"] != "ok":
                    raise ValueError("response differs from raw gateway record")
                if raw is not None and canonical(raw) != canonical(dict(data, workbench_request_id=found[0])):
                    raise ValueError("archived response differs from gateway ledger")
        return self.summary(grant)
