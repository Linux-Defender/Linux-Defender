import { _, ngettext } from "./i18n";

export type BaseDatabases = {
  main?: boolean;
  daily?: boolean;
  bytecode?: boolean;
};

export type DatabaseStatus = {
  available: boolean;
  detail?: string | null;
  path?: string | null;
  age_days?: number | null;
  updated_at?: string | null;
  files_detected?: number;
  file_names?: string[];
  base_databases?: BaseDatabases;
  custom_signatures?: number;
};

export type DatabaseSummary = {
  badge: { tone: "success" | "warning"; label: string };
  description: string;
  technicalDetails: string | null;
};

export function databaseFreshnessLabel(database: DatabaseStatus | undefined): string {
  if (!database || !database.available) return _("Unavailable");
  if (typeof database.age_days === "number") {
    return ngettext("{count} day old", "{count} days old", database.age_days, { count: database.age_days });
  }
  if (database.updated_at) return _("last updated {timestamp}", { timestamp: database.updated_at });
  return _("Unknown");
}

/**
 * Keeps the user-facing database state short and readable: a missing or
 * unreadable database is reported first, while raw probe diagnostics (which can
 * include several fallback paths) stay available behind Technical details.
 */
export function describeDatabaseStatus(database: DatabaseStatus | undefined): DatabaseSummary {
  if (!database) {
    return {
      badge: { tone: "warning", label: _("Unavailable") },
      description: _("Database freshness information is unavailable"),
      technicalDetails: null,
    };
  }
  if (!database.available) {
    return {
      badge: { tone: "warning", label: _("Unavailable") },
      description: _("No readable virus database was found"),
      technicalDetails: database.detail?.trim() || null,
    };
  }
  return {
    badge: { tone: "success", label: databaseFreshnessLabel(database) },
    description: database.detail?.trim() || _("Virus database available"),
    technicalDetails: null,
  };
}
