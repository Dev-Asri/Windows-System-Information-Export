"""Collect MS SQL Server and ODBC configuration information."""

import winreg
import wmi
import pyodbc


class DataCollector:
    """Collect SQL Server instance details and ODBC DSN/driver information."""

    def __init__(self):
        self._wmi = None

    def _get_wmi(self):
        """Lazy-initialize and return the WMI connection."""
        if self._wmi is None:
            self._wmi = wmi.WMI()
        return self._wmi

    def get_sql_instances(self):
        """Return list of installed SQL Server instances from registry."""
        instances = []
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"SOFTWARE\Microsoft\Microsoft SQL Server\Instance Names\SQL") as key:
                i = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(key, i)
                        instances.append({"name": name, "instance_id": value})
                        i += 1
                    except OSError:
                        break
        except FileNotFoundError:
            pass
        result = []
        for inst in instances:
            row = {"name": inst["name"], "instance_id": inst["instance_id"]}
            setup_path = "SOFTWARE\\Microsoft\\Microsoft SQL Server\\" + inst["instance_id"] + "\\Setup"
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, setup_path) as sk:
                    for attr, reg_name in [("edition", "Edition"),
                                           ("version", "Version"),
                                           ("product_code", "ProductCode")]:
                        try:
                            row[attr] = winreg.QueryValueEx(sk, reg_name)[0]
                        except FileNotFoundError:
                            pass
            except FileNotFoundError:
                pass
            result.append(row)
        return result

    def get_sql_services(self):
        """Return list of SQL Server-related Windows services."""
        services = []
        try:
            wmi_conn = self._get_wmi()
            for svc in wmi_conn.Win32_Service(Name="MSSQL$*"):
                services.append({
                    "name": svc.Name,
                    "display_name": svc.DisplayName,
                    "state": svc.State,
                    "start_mode": svc.StartMode,
                })
            for svc in wmi_conn.Win32_Service(Name__like="SQL Server %"):
                services.append({
                    "name": svc.Name,
                    "display_name": svc.DisplayName,
                    "state": svc.State,
                    "start_mode": svc.StartMode,
                })
        except Exception:
            pass
        # Deduplicate by name
        seen = set()
        deduped = []
        for s in services:
            if s["name"] not in seen:
                seen.add(s["name"])
                deduped.append(s)
        return deduped

    def _get_odbc_dsns(self, hive, subkey_root):
        """Return ODBC DSN entries from a given registry hive."""
        dsns = []
        try:
            with winreg.OpenKey(hive, f"{subkey_root}\\ODBC Data Sources") as key:
                i = 0
                while True:
                    try:
                        name, driver, _ = winreg.EnumValue(key, i)
                        dsn = {"name": name, "driver": driver}
                        # Try to read connection details
                        try:
                            with winreg.OpenKey(hive,
                                                f"{subkey_root}\\{name}") as dsn_key:
                                for attr, reg_name in [("server", "Server"),
                                                       ("database", "Database"),
                                                       ("trusted", "Trusted_Connection")]:
                                    try:
                                        dsn[attr] = winreg.QueryValueEx(dsn_key, reg_name)[0]
                                    except FileNotFoundError:
                                        pass
                        except FileNotFoundError:
                            pass
                        dsns.append(dsn)
                        i += 1
                    except OSError:
                        break
        except FileNotFoundError:
            pass
        return dsns

    def get_odbc_system_dsns(self):
        """Return system-wide ODBC DSN entries."""
        return self._get_odbc_dsns(winreg.HKEY_LOCAL_MACHINE,
                                   r"SOFTWARE\ODBC\ODBC.INI")

    def get_odbc_user_dsns(self):
        """Return user-specific ODBC DSN entries."""
        return self._get_odbc_dsns(winreg.HKEY_CURRENT_USER,
                                   r"SOFTWARE\ODBC\ODBC.INI")

    def get_odbc_drivers(self):
        """Return list of installed ODBC drivers from registry."""
        drivers = []
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"SOFTWARE\ODBC\ODBCINST.INI\ODBC Drivers") as key:
                i = 0
                while True:
                    try:
                        name, val, _ = winreg.EnumValue(key, i)
                        drivers.append({"name": name, "installed": "Yes" if val else "No"})
                        i += 1
                    except OSError:
                        break
        except FileNotFoundError:
            pass
        return drivers

    def _build_conn_str(self, instance_name):
        """Build a trusted connection string for a SQL Server instance."""
        if instance_name and instance_name.upper() not in ("", "MSSQLSERVER"):
            server = f"localhost\\{instance_name}"
        else:
            server = "localhost"
        # ODBC 18+ requires TrustServerCertificate
        for driver in ("ODBC Driver 18 for SQL Server",):
            if driver in pyodbc.drivers():
                return (f"DRIVER={{{driver}}};SERVER={server};Trusted_Connection=Yes;"
                        f"TrustServerCertificate=Yes;Encrypt=optional;Connection Timeout=5")
        for driver in ("ODBC Driver 17 for SQL Server", "ODBC Driver 13 for SQL Server",
                        "ODBC Driver 11 for SQL Server", "SQL Server Native Client 11.0", "SQL Server"):
            if driver in pyodbc.drivers():
                return f"DRIVER={{{driver}}};SERVER={server};Trusted_Connection=Yes;Connection Timeout=5"
        return f"DRIVER={{SQL Server}};SERVER={server};Trusted_Connection=Yes;Connection Timeout=5"

    def _script_table(self, cursor, db_name, schema, table_name):
        """Generate a full SSMS-style CREATE TABLE script."""
        obj_name = f"[{schema}].[{table_name}]"
        # Column definitions
        cursor.execute("""
            SELECT c.name, t.name AS type_name,
                   c.max_length, c.precision, c.scale, c.is_nullable,
                   i.is_identity, c.is_computed, cc.definition AS comp_def,
                   dc.definition AS default_def, dc.name AS default_name,
                   OBJECTPROPERTY(c.object_id, 'TableHasIdentity') AS has_identity
            FROM sys.columns c
            JOIN sys.types t ON t.system_type_id = c.system_type_id AND t.user_type_id = c.user_type_id
            LEFT JOIN sys.identity_columns i ON i.object_id = c.object_id AND i.column_id = c.column_id
            LEFT JOIN sys.computed_columns cc ON cc.object_id = c.object_id AND cc.column_id = c.column_id
            LEFT JOIN sys.default_constraints dc ON dc.parent_object_id = c.object_id AND dc.parent_column_id = c.column_id
            WHERE c.object_id = OBJECT_ID(?)
            ORDER BY c.column_id
        """, (obj_name,))
        col_defs = []
        for row in cursor.fetchall():
            col = f"\t[{row.name}] [{row.type_name}]"
            # Length/precision
            if row.type_name in ("nvarchar", "nchar", "varchar", "char", "varbinary", "binary"):
                if row.max_length == -1:
                    col += "(MAX)"
                elif row.max_length > 0:
                    col += f"({row.max_length if row.type_name.startswith('n') else row.max_length})"
            elif row.type_name in ("decimal", "numeric"):
                col += f"({row.precision}, {row.scale})"
            elif row.type_name in ("datetime2", "datetimeoffset", "time"):
                col += f"({row.scale})"
            if row.is_identity:
                col += " IDENTITY(1,1)"
            if row.is_computed and row.comp_def:
                col += f" AS {row.comp_def}"
            if not row.is_nullable and not row.is_computed:
                col += " NOT NULL"
            if not row.is_computed and row.default_def:
                col += f" DEFAULT {row.default_def}"
            col_defs.append(col)

        # Primary key
        cursor.execute("""
            SELECT i.name, c.name AS col_name
            FROM sys.indexes i
            JOIN sys.index_columns ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
            JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
            WHERE i.object_id = OBJECT_ID(?) AND i.is_primary_key = 1
            ORDER BY ic.index_column_id
        """, (obj_name,))
        pk_rows = cursor.fetchall()
        pk_constraint = ""
        if pk_rows:
            pk_cols = ", ".join(f"[{r.col_name}]" for r in pk_rows)
            pk_name = pk_rows[0].name
            pk_constraint = f"  CONSTRAINT [{pk_name}] PRIMARY KEY ({pk_cols})"

        body = ",\n".join(col_defs)
        if pk_constraint:
            body += ",\n" + pk_constraint

        from datetime import datetime
        now = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
        return (f"USE [{db_name}]\nGO\n\n"
                f"/****** Object:  Table {obj_name}    Script Date: {now} ******/\n"
                f"SET ANSI_NULLS ON\nGO\n\n"
                f"SET QUOTED_IDENTIFIER ON\nGO\n\n"
                f"CREATE TABLE {obj_name}(\n{body}\n) ON [PRIMARY]\nGO\n")

    def _script_database(self, cursor, db_name):
        """Generate a full CREATE DATABASE script."""
        cursor.execute("""
            SELECT name, collation_name, compatibility_level, recovery_model_desc,
                   user_access_desc, is_auto_close_on, is_auto_shrink_on,
                   state_desc, create_date
            FROM sys.databases WHERE name = ?
        """, (db_name,))
        row = cursor.fetchone()
        if not row:
            return f"CREATE DATABASE [{db_name}]"
        lines = [f"CREATE DATABASE [{row.name}]"]
        if row.collation_name:
            lines.append(f" COLLATE {row.collation_name}")
        return "".join(lines)

    def _query_databases(self, cursor, instance_name):
        """Query all databases with scripts. Returns list of {name, create_script, tables: [{name, script}], ...}."""
        databases = []
        cursor.execute("SELECT name, database_id, create_date, collation_name, compatibility_level FROM sys.databases WHERE database_id > 4 ORDER BY name")
        for db_row in cursor.fetchall():
            db = {
                "name": db_row.name,
                "create_date": str(db_row.create_date) if db_row.create_date else "",
                "collation": db_row.collation_name or "",
                "compatibility_level": str(db_row.compatibility_level),
                "create_script": "",
                "tables": [],
                "views": [],
                "procedures": [],
            }
            try:
                db["create_script"] = self._script_database(cursor, db_row.name)
            except Exception:
                pass
            # Tables
            try:
                cursor.execute(f"USE [{db_row.name}]")
                cursor.execute("SELECT SCHEMA_NAME(schema_id) AS schema_name, name, create_date, modify_date FROM sys.tables ORDER BY schema_name, name")
                for tbl in cursor.fetchall():
                    info = {"name": f"[{tbl.schema_name}].[{tbl.name}]", "script": ""}
                    try:
                        info["script"] = self._script_table(cursor, db_row.name, tbl.schema_name, tbl.name)
                    except Exception:
                        pass
                    db["tables"].append(info)
            except Exception:
                pass
            # Views
            try:
                cursor.execute(f"USE [{db_row.name}]")
                cursor.execute("SELECT SCHEMA_NAME(schema_id) AS schema_name, name, OBJECT_DEFINITION(object_id) AS definition FROM sys.views ORDER BY schema_name, name")
                for vw in cursor.fetchall():
                    db["views"].append({
                        "name": f"[{vw.schema_name}].[{vw.name}]",
                        "script": vw.definition or "",
                    })
            except Exception:
                pass
            # Stored procedures
            try:
                cursor.execute(f"USE [{db_row.name}]")
                cursor.execute("SELECT SCHEMA_NAME(schema_id) AS schema_name, name, OBJECT_DEFINITION(object_id) AS definition FROM sys.procedures ORDER BY schema_name, name")
                for sp in cursor.fetchall():
                    db["procedures"].append({
                        "name": f"[{sp.schema_name}].[{sp.name}]",
                        "script": sp.definition or "",
                    })
            except Exception:
                pass
            databases.append(db)
        return databases

    def get_sql_databases(self):
        """Connect to each installed SQL instance. Returns list of {instance, edition, databases: [{name, create_date, collation, compatibility_level}]}."""
        instances = self.get_sql_instances()
        result = []
        for inst in instances:
            try:
                conn_str = self._build_conn_str(inst["name"])
                conn = pyodbc.connect(conn_str, timeout=5)
                cursor = conn.cursor()
                raw_dbs = self._query_databases(cursor, inst["name"])
                cursor.close()
                conn.close()
                databases = []
                for db in raw_dbs:
                    databases.append({
                        "name": db["name"],
                        "create_date": db["create_date"],
                        "collation": db["collation"],
                        "compatibility_level": db["compatibility_level"],
                    })
                result.append({
                    "instance": inst["name"],
                    "edition": inst.get("edition", ""),
                    "version": inst.get("version", ""),
                    "databases": databases,
                })
            except Exception:
                pass
        return result

    def get_db_scripts(self):
        """Return scripts nested as Instance/Database/Items for checkbox hierarchy."""
        instances = self.get_sql_instances()
        result = []
        for inst in instances:
            try:
                conn_str = self._build_conn_str(inst["name"])
                conn = pyodbc.connect(conn_str, timeout=5)
                cursor = conn.cursor()
                raw_dbs = self._query_databases(cursor, inst["name"])
                cursor.close()
                conn.close()
                dbs = []
                for db in raw_dbs:
                    items = []
                    if db.get("create_script"):
                        items.append({"name": f"DATABASE: [{db['name']}]", "script": db["create_script"]})
                    for t in db.get("tables", []):
                        if t.get("script"):
                            items.append({"name": f"TABLE: {t['name']}", "script": t["script"]})
                    for v in db.get("views", []):
                        if v.get("script"):
                            items.append({"name": f"VIEW: {v['name']}", "script": v["script"]})
                    for p in db.get("procedures", []):
                        if p.get("script"):
                            items.append({"name": f"PROCEDURE: {p['name']}", "script": p["script"]})
                    dbs.append({"name": db["name"], "create_date": db.get("create_date", ""),
                                "collation": db.get("collation", ""), "items": items})
                result.append({"name": inst["name"], "edition": inst.get("edition", ""), "databases": dbs})
            except Exception:
                pass
        return {"instances": result}

    def collect(self):
        """Collect all database/ODBC data and return as a dict."""
        return {
            "sql_instances": self.get_sql_instances(),
            "sql_services": self.get_sql_services(),
            "sql_databases": self.get_sql_databases(),
            "odbc_system_dsns": self.get_odbc_system_dsns(),
            "odbc_user_dsns": self.get_odbc_user_dsns(),
            "odbc_drivers": self.get_odbc_drivers(),
        }
