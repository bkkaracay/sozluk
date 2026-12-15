"""Application and Microsoft SQL Server (MSSQL) configuration."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass


@dataclass
class Config:
    SECRET_KEY: str = "degistirin-cok-gizli-oturum-anahtari-2026"
    FLASK_ENV: str = "development"
    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = 5000

    MSSQL_CONNECTION_STRING: str = ""
    MSSQL_DRIVER: str = "ODBC Driver 18 for SQL Server"
    MSSQL_SERVER: str = "localhost,1433"
    MSSQL_DATABASE: str = "DijitalSozlukDB"
    MSSQL_USER: str = "sa"
    MSSQL_PASSWORD: str = "YourStrong!Passw0rd"
    MSSQL_TRUST_CERT: str = "yes"
    MSSQL_TRUSTED_CONNECTION: str = "no"

    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            SECRET_KEY=os.getenv("SECRET_KEY", cls.SECRET_KEY),
            FLASK_ENV=os.getenv("FLASK_ENV", cls.FLASK_ENV),
            APP_HOST=os.getenv("APP_HOST", cls.APP_HOST),
            APP_PORT=int(os.getenv("APP_PORT", str(cls.APP_PORT))),
            MSSQL_CONNECTION_STRING=os.getenv("MSSQL_CONNECTION_STRING", "").strip(),
            MSSQL_DRIVER=os.getenv("MSSQL_DRIVER", cls.MSSQL_DRIVER).strip(),
            MSSQL_SERVER=os.getenv("MSSQL_SERVER", cls.MSSQL_SERVER).strip(),
            MSSQL_DATABASE=os.getenv("MSSQL_DATABASE", cls.MSSQL_DATABASE).strip(),
            MSSQL_USER=os.getenv("MSSQL_USER", cls.MSSQL_USER).strip(),
            MSSQL_PASSWORD=os.getenv("MSSQL_PASSWORD", cls.MSSQL_PASSWORD),
            MSSQL_TRUST_CERT=os.getenv("MSSQL_TRUST_CERT", cls.MSSQL_TRUST_CERT).strip(),
            MSSQL_TRUSTED_CONNECTION=os.getenv(
                "MSSQL_TRUSTED_CONNECTION", cls.MSSQL_TRUSTED_CONNECTION
            ).strip(),
        )

    def build_connection_string(self, database_override: str | None = None) -> str:
        """Build a pyodbc connection string for Microsoft SQL Server."""
        if self.MSSQL_CONNECTION_STRING:
            if database_override:
                return re.sub(
                    r"(?i)(DATABASE|Initial Catalog)\s*=\s*[^;]+",
                    f"DATABASE={database_override}",
                    self.MSSQL_CONNECTION_STRING,
                )
            return self.MSSQL_CONNECTION_STRING

        driver = self.MSSQL_DRIVER
        if not driver.startswith("{"):
            driver = f"{{{driver}}}"

        target_db = database_override or self.MSSQL_DATABASE
        parts = [
            f"DRIVER={driver}",
            f"SERVER={self.MSSQL_SERVER}",
            f"DATABASE={target_db}",
        ]
        if self.MSSQL_TRUSTED_CONNECTION.lower() in {"yes", "true", "1", "sspi"}:
            parts.append("Trusted_Connection=yes")
        else:
            parts.append(f"UID={self.MSSQL_USER}")
            parts.append(f"PWD={self.MSSQL_PASSWORD}")

        if self.MSSQL_TRUST_CERT.lower() in {"yes", "true", "1"}:
            parts.append("TrustServerCertificate=yes")

        return ";".join(parts) + ";"
