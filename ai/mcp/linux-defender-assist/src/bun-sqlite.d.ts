// Minimal typings for Bun's built-in SQLite module. The MCP server is always
// launched with Bun (`mcp.json`), and only reads the quarantine database
// opened read-only; keeping the declaration local avoids adding an SDK-only
// dependency for one query.
declare module "bun:sqlite" {
  export interface DatabaseOptions {
    readonly?: boolean;
    create?: boolean;
    readwrite?: boolean;
  }

  export interface Statement<Row = unknown> {
    get(...params: unknown[]): Row | null;
    all(...params: unknown[]): Row[];
  }

  export class Database {
    constructor(filename?: string, options?: DatabaseOptions);
    query<Row = unknown>(sql: string): Statement<Row>;
    close(): void;
  }
}
