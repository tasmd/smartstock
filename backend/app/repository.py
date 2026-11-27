"""Workspace-scoped SQL and DTO projections shared by HTTP and ingestion."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from psycopg import sql

from contracts import models as m

from .domain.measurement import stock_condition

MODELS = {
    "products": m.Product,
    "locations": m.Location,
    "bins": m.Bin,
    "devices": m.Device,
    "movements": m.Movement,
    "measurements": m.Measurement,
    "alerts": m.Alert,
}


def identifier():
    return uuid4().hex


class Problem(Exception):
    def __init__(self, status, code, message, fields=None):
        self.status, self.code, self.message = status, code, message
        self.fields = fields or {}


def connectivity(device, now):
    if device["last_seen_at"] is None:
        return "never_seen"
    age = (now - device["last_seen_at"]).total_seconds()
    interval = float(device["expected_interval_s"])
    if age >= max(10, interval * 5):
        return "offline"
    if age >= interval * 3:
        return "stale"
    return "online"


class Repository:
    def __init__(self, connection, workspace_id, now=None):
        self.conn, self.workspace = connection, workspace_id
        self.now = now or datetime.now(UTC)

    def lock(self):
        # One lock order for HTTP, ingest and sweeper. Serializes a workspace's writes.
        # Reads use repeatable-read snapshots and do not block device updates.
        self.conn.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE", (self.workspace,))

    def raw(self, table, resource_id):
        if table not in MODELS and table != "assignments":
            raise ValueError("Unsupported table")
        row = self.conn.execute(
            sql.SQL("SELECT * FROM {} WHERE workspace_id=%s AND id=%s").format(
                sql.Identifier(table)
            ),
            (self.workspace, resource_id),
        ).fetchone()
        if not row:
            raise Problem(404, "not_found", "Resource was not found")
        return row

    def rows(self, table):
        if table not in MODELS:
            raise ValueError("Unsupported table")
        return self.conn.execute(
            sql.SQL("SELECT * FROM {} WHERE workspace_id=%s").format(sql.Identifier(table)),
            (self.workspace,),
        ).fetchall()

    def insert(self, table, values):
        if table not in MODELS and table not in ("assignments", "calibrations"):
            raise ValueError("Unsupported table")
        values = {"id": identifier(), "workspace_id": self.workspace, **values}
        self.conn.execute(
            sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                sql.Identifier(table),
                sql.SQL(",").join(map(sql.Identifier, values)),
                sql.SQL(",").join(sql.Placeholder() for _ in values),
            ),
            list(values.values()),
        )
        return values["id"]

    def update(self, table, resource_id, values):
        if table not in MODELS:
            raise ValueError("Unsupported table")
        self.conn.execute(
            sql.SQL("UPDATE {} SET {} WHERE workspace_id=%s AND id=%s").format(
                sql.Identifier(table),
                sql.SQL(",").join(sql.SQL("{}=%s").format(sql.Identifier(key)) for key in values),
            ),
            [*values.values(), self.workspace, resource_id],
        )

    def assignment(self, bin_id):
        return self.conn.execute(
            """SELECT * FROM assignments WHERE workspace_id=%s
            AND bin_id=%s AND closed_at IS NULL""",
            (self.workspace, bin_id),
        ).fetchone()

    def dto(self, table, row):
        data = dict(row)
        if table == "locations":
            data["bin_count"] = self.conn.execute(
                """SELECT count(*) AS n FROM bins
                WHERE workspace_id=%s AND location_id=%s""",
                (self.workspace, row["id"]),
            ).fetchone()["n"]
        elif table == "devices":
            assignment = self.conn.execute(
                """SELECT bin_id FROM assignments WHERE
                workspace_id=%s AND device_id=%s AND closed_at IS NULL""",
                (self.workspace, row["id"]),
            ).fetchone()
            data["bin_id"] = assignment["bin_id"] if assignment else None
            contact = connectivity(row, self.now)
            data["status"] = (
                "fault"
                if contact == "online" and row["quality"] not in ("unknown", "valid", "unstable")
                else contact
            )
        elif table == "bins":
            assignment = self.assignment(row["id"])
            data.update(
                product_id=None,
                product_name=None,
                device_id=None,
                device_label=None,
                source=None,
                tare_g=0,
                unit_mass_g=None,
                minimum=0,
                assignment_revision=None,
                calibration_revision=None,
                freshness="never_seen",
            )
            data["location_name"] = self.raw("locations", row["location_id"])["name"]
            if assignment:
                device = self.raw("devices", assignment["device_id"])
                data.update(
                    product_id=assignment["product_id"],
                    product_name=self.raw("products", assignment["product_id"])["name"],
                    device_id=device["id"],
                    device_label=device["label"],
                    source=device["source"],
                    tare_g=assignment["tare_g"],
                    unit_mass_g=assignment["unit_mass_g"],
                    minimum=assignment["minimum"],
                    assignment_revision=assignment["revision"],
                    calibration_revision=assignment["calibration_revision"],
                )
                data["freshness"] = {"online": "current"}.get(
                    connectivity(device, self.now), connectivity(device, self.now)
                )
                # Current contact cannot make an old valid stock estimate current.
                if row["measured_at"] is not None:
                    age = (self.now - row["measured_at"]).total_seconds()
                    if age >= max(10, float(device["expected_interval_s"]) * 5):
                        data["freshness"] = "offline"
                    elif age >= float(device["expected_interval_s"]) * 3:
                        data["freshness"] = "stale"
            data["stock_status"] = stock_condition(row["quantity"], data["minimum"])
        elif table == "products":
            bins = self.conn.execute(
                """SELECT b.* FROM bins b JOIN assignments a
                ON a.workspace_id=b.workspace_id AND a.bin_id=b.id AND a.closed_at IS NULL
                WHERE b.workspace_id=%s AND a.product_id=%s""",
                (self.workspace, row["id"]),
            ).fetchall()
            known = [b["quantity"] for b in bins if b["quantity"] is not None]
            data.update(
                quantity=sum(known) if known else None,
                assigned_bins=len(bins),
                unknown_bins=sum(b["quantity"] is None for b in bins),
                stale_bins=sum(self.dto("bins", b).freshness != "current" for b in bins),
            )
        elif table in ("movements", "measurements", "alerts"):
            data["bin_code"] = self.raw("bins", row["bin_id"])["code"] if row["bin_id"] else None
            if table == "movements":
                data["product_name"] = self.raw("products", row["product_id"])["name"]
        model = MODELS[table]
        return model.model_validate(
            {key: value for key, value in data.items() if key in model.model_fields}
        )

    def get(self, table, resource_id):
        return self.dto(table, self.raw(table, resource_id))

    def page(self, table, query):
        """Bound SQL by scope, date and page. Derived status filters use bounded DB DTO views.

        Configuration rows may need computed stock/connectivity; event history is always
        filtered and paged in SQL before projection.
        """
        params = [self.workspace]
        where = [sql.SQL("workspace_id=%s")]
        for key in ("bin_id", "product_id", "device_id", "location_id"):
            if query.get(key):
                target = {
                    "bin_id": "bins",
                    "product_id": "products",
                    "device_id": "devices",
                    "location_id": "locations",
                }[key]
                self.raw(target, query[key])
                where.append(sql.SQL("{}=%s").format(sql.Identifier(key)))
                params.append(query[key])
        time_field = {
            "movements": "occurred_at",
            "measurements": "measured_at",
            "alerts": "opened_at",
        }.get(table)
        if time_field:
            for operator, key in ((">=", "from"), ("<", "to")):
                where.append(
                    sql.SQL("{} {} %s").format(sql.Identifier(time_field), sql.SQL(operator))
                )
                params.append(query[key])
        if table == "products" and query["status"] != "all":
            where.append(
                sql.SQL(
                    "archived_at IS " + ("NOT NULL" if query["status"] == "archived" else "NULL")
                )
            )
        if table == "alerts" and query["state"] != "all":
            where.append(sql.SQL("state=%s"))
            params.append(query["state"])
        search_fields = {
            "products": ("sku", "name", "category"),
            "locations": ("code", "name"),
            "bins": ("code", "name"),
            "devices": ("external_id", "label"),
            "movements": ("reason",),
            "measurements": ("quality",),
            "alerts": ("title", "message"),
        }[table]
        if query.get("search"):
            # Literal substring, with SQL LIKE metacharacters escaped.
            needle = query["search"].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            clauses = [sql.SQL("{} ILIKE %s").format(sql.Identifier(key)) for key in search_fields]
            params.extend([f"%{needle}%"] * len(clauses))
            if table == "bins":
                clauses.append(
                    sql.SQL("""id IN (SELECT a.bin_id FROM assignments a JOIN products p
                    ON p.workspace_id=a.workspace_id AND p.id=a.product_id WHERE
                    a.workspace_id=%s AND a.closed_at IS NULL AND p.name ILIKE %s)""")
                )
                params.extend([self.workspace, f"%{needle}%"])
            where.append(sql.SQL("({})").format(sql.SQL(" OR ").join(clauses)))
        base = sql.SQL("FROM {} WHERE {}").format(
            sql.Identifier(table), sql.SQL(" AND ").join(where)
        )
        order = (
            sql.SQL("{} DESC,id DESC").format(sql.Identifier(time_field))
            if time_field
            else sql.SQL("lower({}),id").format(
                sql.Identifier({"products": "sku", "devices": "external_id"}.get(table, "code"))
            )
        )
        derived = table in ("bins", "devices") and query["status"] != "all"
        if derived:
            rows = self.conn.execute(sql.SQL("SELECT * {} ORDER BY {}").format(base, order), params)
            items = [self.dto(table, row) for row in rows]
            items = [
                item
                for item in items
                if getattr(item, "stock_status" if table == "bins" else "status") == query["status"]
            ]
            total = len(items)
            offset = (query["page"] - 1) * query["page_size"]
            items = items[offset : offset + query["page_size"]]
        else:
            total = self.conn.execute(
                sql.SQL("SELECT count(*) AS n {}").format(base), params
            ).fetchone()["n"]
            rows = self.conn.execute(
                sql.SQL("SELECT * {} ORDER BY {} LIMIT %s OFFSET %s").format(base, order),
                [*params, query["page_size"], (query["page"] - 1) * query["page_size"]],
            )
            items = [self.dto(table, row) for row in rows]
        return m.Page[MODELS[table]](
            items=items, total=total, page=query["page"], page_size=query["page_size"]
        )

    def create(self, table, body):
        data = body.model_dump()
        if table == "bins":
            self.raw("locations", body.location_id)
        return self.get(table, self.insert(table, data))

    def change_product(self, resource_id, body, expected_revision, archive=False):
        old = self.raw("products", resource_id)
        if old["revision"] != expected_revision:
            raise Problem(409, "stale_revision", "Product changed; refresh before saving")
        assigned = self.conn.execute(
            """SELECT id FROM assignments WHERE workspace_id=%s
            AND product_id=%s AND closed_at IS NULL LIMIT 1""",
            (self.workspace, resource_id),
        ).fetchone()
        if assigned and (archive or body.unit_mass_g != float(old["unit_mass_g"])):
            raise Problem(
                409, "active_assignment", "Assigned product requires a guarded rebaseline"
            )
        if old["archived_at"]:
            raise Problem(409, "archived", "Archived products cannot be edited")
        values = {"archived_at": self.now} if archive else body.model_dump()
        self.update("products", resource_id, {**values, "revision": expected_revision + 1})
        return self.get("products", resource_id)

    def assign(self, resource_id, body):
        bin_row = self.raw("bins", resource_id)
        product = self.raw("products", body.product_id)
        device = self.raw("devices", body.device_id)
        if body.expected_revision != bin_row["revision"]:
            raise Problem(409, "stale_revision", "Bin changed; refresh before saving")
        if product["archived_at"]:
            raise Problem(409, "archived", "Product is archived")
        if device["calibration_status"] != "verified":
            raise Problem(409, "uncalibrated", "Device needs saved calibration evidence")
        if body.tare_g >= bin_row["capacity_g"]:
            raise Problem(
                422, "invalid_tare", "Tare must be below gross capacity", {"tare_g": "Too large"}
            )
        bound = self.conn.execute(
            """SELECT bin_id FROM assignments WHERE workspace_id=%s
            AND device_id=%s AND closed_at IS NULL""",
            (self.workspace, body.device_id),
        ).fetchone()
        if bound and bound["bin_id"] != resource_id:
            raise Problem(409, "device_assigned", "Device is already assigned")
        revision = bin_row["revision"] + 1
        self.conn.execute(
            """UPDATE assignments SET closed_at=%s WHERE workspace_id=%s
            AND bin_id=%s AND closed_at IS NULL""",
            (self.now, self.workspace, resource_id),
        )
        self.insert(
            "assignments",
            {
                "bin_id": resource_id,
                "product_id": product["id"],
                "device_id": device["id"],
                "revision": revision,
                "calibration_revision": device["calibration_revision"],
                "unit_mass_g": product["unit_mass_g"],
                "tare_g": body.tare_g,
                "minimum": body.minimum,
                "reason": body.reason,
            },
        )
        self.update(
            "bins",
            resource_id,
            {
                "revision": revision,
                "quantity": None,
                "gross_weight_g": None,
                "net_weight_g": None,
                "measured_at": None,
                "candidate": None,
                "consecutive": 0,
                "quality": "unknown",
                "current_boot": None,
                "last_sequence": None,
                "last_order_at": None,
            },
        )
        self.conn.execute(
            """UPDATE alerts SET state='resolved',resolved_at=%s
            WHERE workspace_id=%s AND bin_id=%s AND state='active'""",
            (self.now, self.workspace, resource_id),
        )
        return self.get("bins", resource_id)

    def acknowledge(self, resource_id, actor):
        self.raw("alerts", resource_id)
        self.conn.execute(
            """UPDATE alerts SET acknowledged_at=%s,acknowledged_by=%s
            WHERE workspace_id=%s AND id=%s AND acknowledged_at IS NULL""",
            (self.now, actor, self.workspace, resource_id),
        )
        return self.get("alerts", resource_id)

    def service_status(self):
        worker = self.conn.execute("SELECT * FROM worker_status WHERE id='mqtt'").fetchone()
        recent = worker and (self.now - worker["heartbeat_at"]).total_seconds() < 15
        workspace = self.conn.execute(
            "SELECT * FROM workspaces WHERE id=%s", (self.workspace,)
        ).fetchone()
        last = self.conn.execute(
            """SELECT max(received_at) AS value FROM measurements
            WHERE workspace_id=%s""",
            (self.workspace,),
        ).fetchone()["value"]
        return m.Settings(
            workspace_name=workspace["name"],
            timezone=workspace["timezone"],
            locale=workspace["locale"],
            api_version="1.0.0",
            database="healthy",
            broker="healthy" if recent and worker["broker_connected"] else "unavailable",
            ingestion="healthy" if recent and worker["broker_connected"] else "unavailable",
            last_ingest_at=last,
        )

    def overview(self):
        bins = [
            self.dto("bins", b)
            for b in sorted(self.rows("bins"), key=lambda b: (b["code"], b["id"]))
        ]
        devices = [self.dto("devices", d) for d in self.rows("devices")]
        products = self.conn.execute(
            """SELECT count(*) AS n FROM products
            WHERE workspace_id=%s AND archived_at IS NULL""",
            (self.workspace,),
        ).fetchone()["n"]
        active = self.conn.execute(
            """SELECT count(*) AS n FROM alerts
            WHERE workspace_id=%s AND state='active'""",
            (self.workspace,),
        ).fetchone()["n"]
        query = {
            "page": 1,
            "page_size": 6,
            "from": self.now - timedelta(hours=24),
            "to": self.now,
            "state": "active",
        }
        movements = self.page("movements", query).items
        alerts = self.page("alerts", {**query, "page_size": 5}).items
        history = (
            self.page("measurements", {**query, "page_size": 48, "bin_id": bins[0].id}).items
            if bins
            else []
        )
        return m.Overview(
            summary=m.Summary(
                product_count=products,
                bin_count=len(bins),
                assigned_bin_count=sum(b.product_id is not None for b in bins),
                low_bin_count=sum(b.stock_status == "low" for b in bins),
                out_bin_count=sum(b.stock_status == "out" for b in bins),
                unknown_bin_count=sum(b.quantity is None for b in bins),
                online_device_count=sum(d.status == "online" for d in devices),
                device_count=len(devices),
                active_alert_count=active,
                updated_at=self.now,
            ),
            bins=bins[:6],
            alerts=alerts,
            movements=movements,
            history=list(reversed(history)),
        )
